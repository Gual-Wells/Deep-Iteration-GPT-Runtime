"""Live, commit-pinned transport for the Codex profile.

Acquisition does not classify an invocation or start a DIGR run. The model
reads the pinned startup slice first and selects a subsequent stage. The
existing stable transport remains a different entrypoint.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote
import re
from typing import Any, Callable

from .execution_protocol import verify_execution_bundle
from .protocol_pin import raw_file_url, validate_commit_sha, validate_repo_path
from .repository_transport import (
    FetchRequest, TransportResponse, UrllibDirectFetcher,
    normalize_pinned_file_bytes,
)

REPOSITORY = 'Gual-Wells/Deep-Iteration-GPT-Runtime'
REF = 'codex/codex-host-adaptation'
API = 'https://api.github.com/repos/' + REPOSITORY
REF_URL = API + '/git/ref/heads/' + REF
BRANCH_URL = API + '/branches/' + REF
MANIFEST = 'codex/manifest.json'
VERSION = 'codex/VERSION'


def _profile_path(value: object) -> str:
    path = validate_repo_path(value)
    if not path.startswith('codex/'):
        raise ValueError('Codex profile member must be inside codex/')
    return path


def profile_layout(manifest: dict, version: str) -> dict[str, Any]:
    """Validate declared paths and identity, without enforcing local semantics."""
    if not isinstance(manifest, dict) or manifest.get('version') != version or not version:
        raise ValueError('Codex manifest/VERSION identity mismatch')
    protocol = manifest.get('protocol')
    if not isinstance(protocol, str) or not protocol.startswith('digr-codex-native-v'):
        raise ValueError('not a Codex native profile')
    if manifest.get('version_path') != VERSION:
        raise ValueError('unexpected Codex version path')
    paths = {}
    for key in ('startup_slice', 'core'):
        values = manifest.get(key)
        if not isinstance(values, list) or not values:
            raise ValueError(f'Codex {key} must be a nonempty path list')
        paths[key] = [_profile_path(x) for x in values]
        if len(set(paths[key])) != len(paths[key]):
            raise ValueError(f'duplicate Codex {key} path')
    for key in ('entrypoint', 'help', 'light_instructions', 'experimental_router', 'workbench_guide'):
        paths[key] = _profile_path(manifest.get(key))
    numbers = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', version)
    if numbers and tuple(map(int, numbers.groups())) >= (1, 1, 0):
        constitution = 'codex/CONSTITUTION.md'
        contract = manifest.get('host_contract')
        if not isinstance(contract, dict) or contract.get('constitution') != constitution or constitution not in paths['core']:
            raise ValueError('Stable 1.1+ requires its immutable constitution in the execution core')
    required = {VERSION, *paths['startup_slice'], *paths['core'],
                *(paths[key] for key in ('entrypoint', 'help', 'light_instructions',
                                        'experimental_router', 'workbench_guide'))}
    supporting = manifest.get('supporting_instructions', [])
    if not isinstance(supporting, list):
        raise ValueError('Codex supporting_instructions must be a path list')
    if supporting:
        paths['supporting_instructions'] = [_profile_path(path) for path in supporting]
        if len(set(paths['supporting_instructions'])) != len(supporting):
            raise ValueError('duplicate supporting instruction path')
        required.update(paths['supporting_instructions'])
    bundle = manifest.get('execution_bundle')
    if bundle is not None:
        if not isinstance(bundle, dict) or bundle.get('schema') != 1:
            raise ValueError('unsupported Codex execution bundle')
        path = _profile_path(bundle.get('path'))
        if bundle.get('members') != [paths['entrypoint'], *paths['core']]:
            raise ValueError('Codex execution bundle member declaration drift')
        required.add(path)
        paths['execution_bundle'] = path
    hashes = manifest.get('file_sha256')
    if not isinstance(hashes, dict) or set(hashes) != required:
        raise ValueError('Codex profile hash set does not match declared files')
    for path, digest in hashes.items():
        _profile_path(path)
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError(f'invalid Codex file hash: {path}')
    modules = manifest.get('feature_modules', {})
    if not isinstance(modules, dict):
        raise ValueError('feature_modules must name pinned instruction groups')
    for name, members in modules.items():
        if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9-]*', name):
            raise ValueError('invalid feature module name')
        if not isinstance(members, list) or not members or len(set(members)) != len(members):
            raise ValueError('feature module needs distinct instruction files')
        if any(_profile_path(path) not in hashes for path in members):
            raise ValueError('module instructions must have declared same-pin hashes')
    paths['feature_modules'] = modules
    return paths


@dataclass(frozen=True)
class CodexAcquisition:
    sha: str
    version: str
    stage: str
    manifest: dict[str, Any]
    files: dict[str, bytes]
    observations: tuple[dict[str, Any], ...]
    continuation: bool = False
    loaded_modules: tuple[str, ...] = ()

    def summary(self) -> dict[str, Any]:
        return {'repository': REPOSITORY, 'ref': REF, 'sha': self.sha,
                'version': self.version, 'stage': self.stage,
                'files': list(self.files), 'observations': list(self.observations),
                'file_sha256': {path: sha256(raw).hexdigest() for path, raw in self.files.items()},
                'new_live_ref_resolution': not self.continuation,
                'loaded_modules': list(self.loaded_modules),
                'invocation_classified': False, 'run_started': False,
                'host_permissions_changed': False}

    def export(self, output: Path) -> Path:
        """Write one new acquisition directory, never replace an existing one."""
        output = Path(output).resolve()
        output.mkdir(parents=True, exist_ok=False)
        for rel, raw in self.files.items():
            path = output / _profile_path(rel)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(raw)
        receipt = output / 'acquisition.json'
        receipt.write_text(json.dumps(self.summary(), ensure_ascii=False, indent=2) + '\n',
                           encoding='utf-8', newline='\n')
        return receipt


def load_acquisition(directory: Path) -> CodexAcquisition:
    """Resume stored bytes of this acquisition; never resolve a new invocation.

    This is local continuity/integrity, not independent proof that a saved
    receipt is authentic or a mutable branch is still at this commit.
    """
    directory = Path(directory).resolve()
    record = json.loads((directory / 'acquisition.json').read_text(encoding='utf-8'))
    if record.get('repository') != REPOSITORY or record.get('ref') != REF:
        raise ValueError('stored acquisition belongs to another repository/ref')
    sha = validate_commit_sha(record['sha'])
    paths, hashes = record.get('files'), record.get('file_sha256')
    if not isinstance(paths, list) or not isinstance(hashes, dict) or set(paths) != set(hashes):
        raise ValueError('stored acquisition file declaration mismatch')
    files = {}
    for path in paths:
        rel = _profile_path(path)
        target = (directory / rel).resolve()
        if not target.is_relative_to(directory):
            raise ValueError('stored acquisition path escapes directory')
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != hashes[path]:
            raise ValueError(f'stored acquisition bytes changed: {path}')
        files[path] = raw
    manifest = json.loads(files[MANIFEST])
    version = files[VERSION].decode('utf-8').strip()
    layout = profile_layout(manifest, version)
    if record.get('version') != version or record.get('stage') not in ('startup', 'help', 'execution', 'module'):
        raise ValueError('stored acquisition stage/identity mismatch')
    for path in [VERSION, *layout['startup_slice']]:
        if path not in files or sha256(files[path]).hexdigest() != manifest['file_sha256'][path]:
            raise ValueError(f'stored acquisition missing valid startup file: {path}')
    loaded = record.get('loaded_modules', [])
    if not isinstance(loaded, list) or any(name not in layout['feature_modules'] for name in loaded):
        raise ValueError('stored module selection differs from its pin')
    if record['stage'] == 'module':
        for name in loaded:
            for path in layout['feature_modules'][name]:
                if path not in files or sha256(files[path]).hexdigest() != manifest['file_sha256'][path]:
                    raise ValueError('stored acquisition lacks its declared pinned module')
    return CodexAcquisition(sha, version, record['stage'], manifest, files,
                            tuple(record.get('observations', [])), continuation=True, loaded_modules=tuple(loaded))


class _TemporaryResponse(ValueError):
    """Temporary HTTP failure with a verified response origin."""


class CodexRepositoryTransport:
    """One actual live resolution followed by only immutable file reads."""
    def __init__(self, fetch: Callable[[FetchRequest], TransportResponse] | None = None, *,
                 prefer_contents: bool | None = None):
        # Direct HTTPS already reached api.github.com to resolve the commit.
        # A supplied provider may support pinned raw URLs only.
        self.prefer_contents = fetch is None if prefer_contents is None else prefer_contents
        self.fetch = fetch if fetch is not None else UrllibDirectFetcher()
        self.observations: list[dict[str, Any]] = []

    def _get(self, url: str, purpose: str, *, mutable: bool = False) -> bytes:
        request = FetchRequest(url, purpose, 'application/vnd.github+json' if mutable
                               else 'application/vnd.github.raw+json', mutable)
        observation = {'url': url, 'purpose': purpose,
                       'observed_at': datetime.now(timezone.utc).isoformat()}
        try:
            response = self.fetch(request)
            observation.update(status=response.status, source_kind=response.source_kind,
                               freshness=response.freshness,
                               response_sha256=sha256(response.body).hexdigest())
            if response.request_url != url:
                raise ValueError(f'repository response URL mismatch: {purpose}')
            if not response.direct:
                raise ValueError(f'not a direct repository response: {purpose}')
            allowed = ('live_direct',) if mutable else ('live_direct', 'immutable_sha')
            if response.freshness not in allowed:
                raise ValueError(f'untrusted repository freshness: {purpose}')
            if response.status != 200:
                temporary = response.status in {408, 429, 500, 502, 503, 504} or (
                    response.status == 403 and dict(response.headers).get('x-ratelimit-remaining') == '0')
                error = _TemporaryResponse if temporary else ValueError
                raise error(f'HTTP {response.status}: {purpose}')
            observation['success'] = True
            return response.body
        except Exception as exc:
            observation.update(success=False, failure=str(exc))
            raise
        finally:
            self.observations.append(observation)

    def resolve_ref(self, *, connector: bool = False) -> str:
        """Corroborate both GitHub endpoints in this resolution attempt."""
        if connector:
            # Only a real repository-native connector may take the one-HEAD
            # path. A saved JSON file or a search result is not this response.
            raw = self._get(BRANCH_URL, 'Codex connector branch HEAD', mutable=True)
            if self.observations[-1]['source_kind'] != 'github_connector':
                raise ValueError('connector HEAD requires an actual GitHub connector transport')
            branch = json.loads(raw)
            if branch.get('name') != REF:
                raise ValueError('unexpected Codex branch identity')
            return validate_commit_sha(branch['commit']['sha'])
        ref = json.loads(self._get(REF_URL, 'Codex ref HEAD', mutable=True))
        branch = json.loads(self._get(BRANCH_URL, 'Codex branch HEAD', mutable=True))
        if ref.get('ref') != 'refs/heads/' + REF or ref.get('object', {}).get('type') != 'commit':
            raise ValueError('unexpected Codex ref identity')
        if branch.get('name') != REF:
            raise ValueError('unexpected Codex branch identity')
        left = validate_commit_sha(ref['object']['sha'])
        right = validate_commit_sha(branch['commit']['sha'])
        if left != right:
            raise ValueError('Codex ref/branch HEAD mismatch; acquire again, do not mix pins')
        return left

    def _file(self, commit_sha: str, path: str, *, digest: str | None = None) -> bytes:
        path = _profile_path(path)
        sha = validate_commit_sha(commit_sha)
        raw_url = raw_file_url(*REPOSITORY.split('/'), sha, path)
        if self.prefer_contents:
            url = API + '/contents/' + quote(path, safe='/-._~') + '?ref=' + sha
            try:
                raw = self._get(url, 'Codex Contents ' + path)
            except (_TemporaryResponse, TimeoutError, ConnectionError, URLError, IncompleteRead):
                raw = self._get(raw_url, 'Codex Raw ' + path)
        else:
            raw = self._get(raw_url, 'Codex ' + path)
        data = normalize_pinned_file_bytes(raw, path)
        data.decode('utf-8')
        if digest is not None and sha256(data).hexdigest() != digest:
            raise ValueError(f'Codex pinned file hash mismatch: {path}')
        return data

    def acquire(self, stage: str = 'startup', *, startup: CodexAcquisition | None = None,
                connector: bool = False, module: str | None = None) -> CodexAcquisition:
        if stage not in ('startup', 'help', 'execution', 'module'):
            raise ValueError('stage must be startup, help, execution or module')
        if stage == 'module' and (startup is None or module is None):
            raise ValueError('module acquisition continues the actual execution pin and names a module')
        if stage != 'module' and module is not None:
            raise ValueError('module names apply only to the module acquisition stage')
        if startup is None:
            self.observations = []
            sha = self.resolve_ref(connector=connector)
            manifest_raw = self._file(sha, MANIFEST)
            version_raw = self._file(sha, VERSION)
            version = version_raw.decode('utf-8').strip()
            manifest = json.loads(manifest_raw)
            layout = profile_layout(manifest, version)
            if sha256(version_raw).hexdigest() != manifest['file_sha256'][VERSION]:
                raise ValueError('Codex VERSION hash mismatch')
            files = {MANIFEST: manifest_raw, VERSION: version_raw}
            for path in layout['startup_slice']:
                files[path] = self._file(sha, path, digest=manifest['file_sha256'][path])
        else:
            # Continue the exact already-acquired pin; no mutable-ref re-read.
            sha, version, manifest = startup.sha, startup.version, startup.manifest
            validate_commit_sha(sha)
            layout = profile_layout(manifest, version)
            files = dict(startup.files)
            self.observations = list(startup.observations)
        loaded = startup.loaded_modules if startup else ()
        if stage == 'module':
            members = [layout['entrypoint'], *layout['core']]
            if any(path not in files or sha256(files[path]).hexdigest() != manifest['file_sha256'][path]
                   for path in members):
                raise ValueError('read the verified execution core before an on-demand module')
            selected = layout['feature_modules'].get(module)
            if selected is None:
                raise ValueError('unknown pinned module: ' + module)
            for path in selected:
                if path not in files:
                    files[path] = self._file(sha, path, digest=manifest['file_sha256'][path])
            loaded = tuple(dict.fromkeys((*loaded, module)))
        elif stage == 'help':
            path = layout['help']
            files[path] = self._file(sha, path, digest=manifest['file_sha256'][path])
        elif stage == 'execution':
            members = [layout['entrypoint'], *layout['core']]
            bundle_path = layout.get('execution_bundle')
            if bundle_path:
                data = self._file(sha, bundle_path, digest=manifest['file_sha256'][bundle_path])
                bundle = verify_execution_bundle(data, commit_sha=sha,
                    manifest_bytes=files[MANIFEST], expected_paths=members)
                files[bundle_path] = data
                for path, raw in bundle.files:
                    if sha256(raw).hexdigest() != manifest['file_sha256'][path]:
                        raise ValueError(f'Codex execution member/manifest hash mismatch: {path}')
                    files[path] = raw
            else:
                for path in members:
                    files[path] = self._file(sha, path, digest=manifest['file_sha256'][path])
        return CodexAcquisition(sha, version, stage, manifest, files, tuple(self.observations),
                                continuation=startup is not None, loaded_modules=loaded)
