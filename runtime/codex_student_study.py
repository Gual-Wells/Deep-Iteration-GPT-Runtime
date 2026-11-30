"""Read declared Student Study assets without selecting tasks or altering state."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import re

POLICY_PATH = 'codex/STUDENT_STUDY.md'
LIBRARY_PREFIX = 'codex/student-study/'
CATALOG_PATH = LIBRARY_PREFIX + 'catalog.json'
_SKILL_ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')


def read_catalog(root: Path) -> tuple[dict, tuple[str, ...]]:
    """Read the release catalog and return its complete owned file set."""
    catalog = json.loads((root / CATALOG_PATH).read_text(encoding='utf-8'))
    if (not isinstance(catalog, dict) or type(catalog.get('schema_version')) is not int
            or catalog['schema_version'] != 1
            or catalog.get('institution') != 'Student Study'
            or not isinstance(catalog.get('skills'), list)):
        raise ValueError('unsupported Student Study catalog')

    paths = [CATALOG_PATH]
    skill_ids = set()
    for skill in catalog['skills']:
        if not isinstance(skill, dict):
            raise ValueError('Student Study skill must be an object')
        skill_id = skill.get('id')
        if (not isinstance(skill_id, str) or len(skill_id) > 64
                or not _SKILL_ID.fullmatch(skill_id) or skill_id in skill_ids):
            raise ValueError('invalid or duplicate Student Study skill id')
        skill_ids.add(skill_id)
        for key in ('title', 'use_when'):
            if not isinstance(skill.get(key), str) or not skill[key].strip():
                raise ValueError(f'Student Study skill {skill_id} needs {key}')

        prefix = f'{LIBRARY_PREFIX}skills/{skill_id}/'
        if skill.get('entry') != prefix + 'SKILL.md':
            raise ValueError(f'unexpected Student Study skill entry: {skill_id}')
        resources = skill.get('resources')
        if not isinstance(resources, list):
            raise ValueError(f'Student Study skill {skill_id} needs a resource list')
        for resource in resources:
            if (not isinstance(resource, str) or not resource.startswith(prefix)
                    or not resource.removeprefix(prefix) or '\\' in resource or ':' in resource
                    or any(part in ('', '.', '..') for part in resource.split('/'))
                    or PurePosixPath(resource).as_posix() != resource):
                raise ValueError(f'Student Study resource escapes its skill: {skill_id}')

        paths.extend([skill['entry'], *resources])
    if len(paths) != len(set(paths)):
        raise ValueError('duplicate Student Study asset')
    return catalog, tuple(paths)
