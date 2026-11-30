from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest

from runtime.codex_profile import refresh_distribution, student_study_catalog, verify_distribution
from runtime.codex_student_study import CATALOG_PATH, POLICY_PATH, read_catalog
from runtime.codex_transport import profile_layout

ROOT = Path(__file__).resolve().parents[1]
ENTRY_ID = 'open-book-exam-study'


class StudentStudyTests(unittest.TestCase):
    def copy_profile(self, target: Path) -> dict:
        path = ROOT / 'codex/manifest.json'
        manifest = json.loads(path.read_text(encoding='utf-8'))
        for name in ('codex/manifest.json', *manifest['file_sha256']):
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        return manifest

    def test_policy_is_pinned_and_skill_is_available_on_demand(self):
        manifest = json.loads((ROOT / 'codex/manifest.json').read_text(encoding='utf-8'))
        self.assertIn(POLICY_PATH, manifest['feature_modules']['student-study'])
        self.assertIn(POLICY_PATH, manifest['supporting_instructions'])
        self.assertNotIn(POLICY_PATH, manifest['execution_bundle']['members'])
        _, assets = read_catalog(ROOT)
        layout = profile_layout(manifest, manifest['version'])
        self.assertTrue(set(assets).issubset(layout['supporting_instructions']))
        self.assertTrue(set(assets).isdisjoint(manifest['execution_bundle']['members']))
        self.assertEqual(student_study_catalog(ROOT)['institution'], 'Student Study')
        detail = student_study_catalog(ROOT, ENTRY_ID)
        self.assertEqual(detail['content'], (ROOT / detail['skill']['entry']).read_text(encoding='utf-8'))
        self.assertTrue(all((ROOT / ref).is_file() for ref in detail['skill']['resources']))
        with self.assertRaisesRegex(ValueError, 'unknown Student Study skill'):
            student_study_catalog(ROOT, 'unregistered-id')

    def test_altered_supporting_asset_fails_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.copy_profile(root)
            entries, _ = read_catalog(root)
            resource = root / entries['skills'][0]['resources'][0]
            resource.write_text('altered during transfer', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'profile file hash mismatch'):
                verify_distribution(root)

    def test_catalog_reference_cannot_escape_its_skill(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.copy_profile(root)
            catalog, _ = read_catalog(root)
            skill = catalog['skills'][0]
            skill['resources'] = [skill['entry'].replace('SKILL.md', '../catalog.json')]
            (root / CATALOG_PATH).write_text(json.dumps(catalog), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'resource escapes its skill'):
                read_catalog(root)

    def test_new_skill_registers_with_refresh_and_missing_resource_leaves_bundle_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = self.copy_profile(root)
            catalog, _ = read_catalog(root)
            path = 'codex/student-study/skills/geometry-notes-test/SKILL.md'
            catalog['skills'].append({'id': 'geometry-notes-test', 'title': 'Geometry', 'use_when': 'Geometry',
                                      'entry': path, 'resources': []})
            (root / CATALOG_PATH).write_text(json.dumps(catalog), encoding='utf-8')
            mf, bundle = root / 'codex/manifest.json', root / manifest['execution_bundle']['path']
            before = (mf.read_bytes(), bundle.read_bytes())
            with self.assertRaises(FileNotFoundError):
                refresh_distribution(root)
            self.assertEqual((mf.read_bytes(), bundle.read_bytes()), before)
            entry = root / path
            entry.parent.mkdir(parents=True)
            entry.write_text('Geometry example', encoding='utf-8')
            refresh_distribution(root)
            self.assertEqual(student_study_catalog(root, 'geometry-notes-test')['content'], 'Geometry example')


if __name__ == '__main__':
    unittest.main()
