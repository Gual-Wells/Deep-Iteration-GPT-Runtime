"""Vultr v2. Public catalog, account summaries and a private host binding."""
from __future__ import annotations

from decimal import Decimal
import json
import os
from pathlib import Path
import re
import stat
import urllib.error
import urllib.parse
import urllib.request


def literal(path: Path) -> Path:
    # Reject unexpected volumes before any inspection on the Windows host.
    if not path.is_absolute() or '..' in path.parts or (
        os.name == 'nt' and (path.drive.upper() != 'D:' or ':' in str(path)[2:])
    ):
        raise ValueError('Use a direct internal storage path')
    for parent in reversed((path, *path.parents)):
        try:
            attrs = parent.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(attrs.st_mode) or getattr(attrs, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Do not follow a redirected path')
    return path


def directory() -> Path:
    home = os.environ.get('CODEX_HOME')
    if not home:
        raise ValueError('Select the host CODEX_HOME for account operations')
    return literal(Path(home) / 'digr-codex')


def binding() -> dict:
    config = literal(directory() / 'vultr.json')
    if not config.is_file():
        raise ValueError('No Vultr account binding on this host. Public pricing still works.')
    return json.loads(config.read_text(encoding='utf-8-sig'))


def identity() -> Path:
    return literal(Path(binding()['ssh_identity']))


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,119}', value):
        raise ValueError('Expected a single provider identifier')
    return value


def money(raw, *, positive=False) -> Decimal:
    n = Decimal(str(raw))
    if not n.is_finite() or (positive and n <= 0):
        raise ValueError('Expected a finite USD amount within the specified bounds')
    return n


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class ProviderError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__('Vultr API ' + str(code))


class API:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def call(self, endpoint, *, method='GET', payload=None, public=False):
        if not re.fullmatch(r'[a-z0-9][a-zA-Z0-9._/?&=%-]*', endpoint) or '..' in endpoint:
            raise ValueError('Invalid Vultr endpoint')
        req = urllib.request.Request('https://api.vultr.com/v2/' + endpoint, method=method,
                    data=json.dumps(payload).encode() if payload is not None else None,
                    headers={'User-Agent': 'DIGR-Vultr/1.0', 'Content-Type': 'application/json'})
        if not public:
            key = literal(Path(binding()['api_key_file'])).read_text(encoding='utf-8-sig').strip()
            if not key or not key.isascii() or not key.isprintable():
                raise ValueError('Invalid Vultr host binding')
            req.add_header('Authorization', 'Bearer ' + key)
        try:
            with self.opener.open(req, timeout=25) as response:
                body = response.read()
                return json.loads(body, parse_float=Decimal) if body else {}
        except urllib.error.HTTPError as exc:
            raise ProviderError(exc.code) from None
        except (OSError, ValueError) as exc:
            raise ProviderError(type(exc).__name__) from None

    def rows(self, endpoint, key, *, public=False):
        # Take only the cursor from pagination. Never forward credentials to a returned URL.
        cursor, seen, rows = '', set(), []
        while True:
            args = {'per_page': 500}
            if cursor:
                args['cursor'] = cursor
            data = self.call(endpoint + '?' + urllib.parse.urlencode(args), public=public)
            rows.extend(data[key])
            meta = data.get('meta', {})
            nxt = meta.get('links', {}).get('next')
            if not nxt:
                if int(meta.get('total', len(rows))) > len(rows):
                    raise ProviderError('incomplete inventory')
                return rows
            cursor = urllib.parse.parse_qs(urllib.parse.urlsplit(nxt).query).get('cursor', [''])[0]
            if not cursor or cursor in seen:
                raise ProviderError('incomplete cursor')
            seen.add(cursor)

    def instance(self, uid):
        try:
            return self.call('instances/' + identifier(uid))['instance']
        except ProviderError as exc:
            if exc.code == 404:
                return None
            raise

    def headroom(self):
        account = self.call('account')['account']
        return max(Decimal(0), -money(account['balance']) - money(account['pending_charges']))

    def ssh_key(self):
        path = identity()
        if not path.is_file():
            raise ValueError('Local SSH identity unavailable')
        pub = literal(Path(str(path) + '.pub')).read_text(encoding='utf8').split()[:2]
        if len(pub) == 2:
            for item in self.rows('ssh-keys', 'ssh_keys'):
                if item['ssh_key'].split()[:2] == pub:
                    return identifier(item['id'])
        raise ValueError('Registered SSH public key does not match the selected binding')

    def status(self):
        free = self.headroom()
        result = dict(authenticated=True, prepaid_after_pending_usd=str(free))
        try:
            result['instance_count'] = len(self.rows('instances', 'instances'))
        except ProviderError as exc:
            result['inventory_issue'] = str(exc)
        try:
            result['registered_ssh'] = bool(self.ssh_key())
        except (ValueError, KeyError, OSError, ProviderError):
            result['registered_ssh'] = False
        return result


def offers(api, *, region, minutes, plan=None, gpu=False, cpu=1, ram=1, vram=0, account=False):
    """List only live, on-demand offers with an hourly price. Return pricing gaps separately."""
    if min(minutes, cpu, ram) <= 0 or vram < 0:
        raise ValueError('Use positive minutes, vCPU and RAM and nonnegative GPU memory')
    plans = api.rows('plans', 'plans', public=True)
    inventory = set(api.call('regions/' + identifier(region) + '/availability', public=not account)['available_plans'])
    unknown = inventory.difference(p['id'] for p in plans)
    candidates = []
    hours = (minutes + 59) // 60
    for p in plans:
        name = p['id']
        if name not in inventory or (plan and plan != name) or not p.get('deploy_ondemand', True):
            continue
        has_gpu = bool(p.get('gpu_count')) or p['type'] == 'vcg'
        if (gpu or vram) and not has_gpu or not (gpu or vram or plan) and has_gpu:
            continue
        if p['vcpu_count'] < cpu or p['ram'] < ram or (p.get('gpu_vram_gb') or 0) < vram:
            continue
        local = (p.get('location_cost') or {}).get(region, {})
        rate = money(local.get('hourly_cost', p.get('hourly_cost')) or 0)
        if rate <= 0:
            unknown.add(name)
            continue
        candidates.append(dict(plan=name, region=region, vcpu=p['vcpu_count'], ram_mib=p['ram'],
                disk_gb=p.get('disk'), gpu=p.get('gpu_type'), gpu_count=p.get('gpu_count', 0),
                gpu_vram_gb=p.get('gpu_vram_gb', 0), hourly_usd=str(rate), minutes=minutes,
                billed_hours_estimate=hours, compute_estimate_usd=str(rate * hours)))
    gaps = sorted(n for n in unknown if n == plan or not plan and (
                  n.startswith('vcg-') if gpu or vram else n.startswith(('vc2-', 'vx1-', 'voc-', 'vhf-', 'vhp-'))))
    return dict(region=region, priced=sorted(candidates, key=lambda v: (money(v['hourly_usd']), v['plan'])),
                available_without_price=gaps, created=False)


def quote(api, **spec):
    listing = offers(api, **spec)
    if not listing['priced']:
        if listing['available_without_price']:
            raise ValueError('Capacity listed without a matching API price. Try a priced plan or another region.')
        raise ValueError('No matching priced on-demand plan in this region')
    return listing['priced'][0]
