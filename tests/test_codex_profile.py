from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from runtime.codex_profile import (
    ActiveContext, CAPABILITY_NAMES, decide_boundary, capability_report,
    instruction_text, verify_distribution, depth_preferences, classify_invocation,
)

ROOT = Path(__file__).resolve().parents[1]


class CodexBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.active = ActiveContext('turn-1', 'DEEP', 'ACTIVE')

    def test_bare_zero_is_only_a_current_header_switch(self):
        pin = '3.2.0@' + 'a' * 40
        selected = classify_invocation('DIGR（0，N=0，U=1，Claude=0.4）（X=0）：任务', p_run=pin)
        self.assertEqual(selected['classification'], 'EXECUTING')
        self.assertTrue(selected['council_disabled'])
        self.assertEqual(selected['content_model_ceilings_usd'], {'Claude': .4})
        self.assertEqual(selected['depth_preferences']['explicit_overrides'], {'N': 0, 'U': 1, 'X': 0})
        for text in ('DIGR：任务含 0', 'DIGR(N=0,C=0,Claude=0)：任务', 'DIGR(S(0),0=1)：任务'):
            with self.subTest(text=text):
                self.assertFalse(classify_invocation(text, p_run=pin)['council_disabled'])
        self.assertEqual(classify_invocation('DIGR(0,0)：任务', p_run=pin)['classification'], 'INVALID')
        frozen = classify_invocation('DIGR(0)：任务', p_run='3.1.0@' + 'a' * 40)
        self.assertNotIn('council_disabled', frozen)
        self.assertEqual(frozen['depth_preferences']['unparsed_tokens'], ['0'])

    def test_host_new_turn_preserves_unfinished_deep_task(self):
        result = decide_boundary('NEW_TURN', '继续整理文件', active=self.active)
        self.assertEqual((result.mode, result.action), ('DEEP', 'CONTINUE'))
        self.assertTrue(result.preserve_task)
        self.assertEqual(result.continuation_of, 'turn-1')

    def test_closed_context_does_not_revive_and_light_is_not_sticky(self):
        for status in ('CLOSED', 'STOPPED', 'CANCELLED'):
            context = ActiveContext('finished', 'DEEP', status)
            result = decide_boundary('NEW_TURN', '补充一个说明', active=context)
            self.assertEqual((result.mode, result.action), ('LIGHT', 'HANDLE_ORDINARY_TASK'))
            self.assertFalse(result.preserve_task)
            with self.assertRaisesRegex(ValueError, 'unfinished task'):
                decide_boundary('STEER', '补充', active=context, expected_turn_id='finished')
            for event in ('COMPACTION', 'INTERRUPT'):
                control = decide_boundary(event, active=context)
                self.assertEqual(control.action, 'PRESERVE_TERMINAL_STATE')
                self.assertEqual(control.mode, 'LIGHT')
        result = decide_boundary('NEW_TURN', '普通任务', active=ActiveContext('light', 'LIGHT', 'ACTIVE'))
        self.assertEqual(result.mode, 'LIGHT')
        self.assertFalse(result.preserve_task)

    def test_lifecycle_status_cannot_be_inferred_from_a_legacy_turn_id(self):
        with self.assertRaises(TypeError):
            ActiveContext('old-turn', 'DEEP')
        with self.assertRaisesRegex(ValueError, 'actual task lifecycle'):
            ActiveContext('old-turn', 'DEEP', 'UNKNOWN')

    def test_paused_supplement_preserves_task_without_resuming(self):
        context = ActiveContext('paused', 'DEEP', 'PAUSED')
        result = decide_boundary('NEW_TURN', '把说明补全', active=context)
        self.assertEqual(result.action, 'HANDLE_SUPPLEMENT_KEEP_PAUSED')
        self.assertTrue(result.preserve_task)
        routed = decide_boundary('NEW_TURN', 'DIGR/help', active=context)
        self.assertEqual(routed.after_route, 'HANDLE_SUPPLEMENT_KEEP_PAUSED')
        self.assertTrue(routed.route_required)
        for event in ('COMPACTION', 'INTERRUPT'):
            control = decide_boundary(event, active=context)
            self.assertEqual(control.action, 'PRESERVE_PAUSED_STATE')
            self.assertTrue(control.preserve_task)

    def test_read_only_question_is_still_an_explicit_invocation(self):
        text = '  DIGR：研究表现，别急着推，我就问一下。\n'
        result = classify_invocation(text)
        self.assertEqual(result['classification'], 'EXECUTING')
        self.assertEqual(result['task'], '研究表现，别急着推，我就问一下。\n')
        self.assertEqual(result['action_scope'], 'INTERPRET_SEPARATELY')
        self.assertFalse(result['run_started'])

    def test_ordinary_correction_quote_and_widget_state_cannot_invoke(self):
        for text in ['你的汇总没区分轻量与DIGR，上一轮忽视了调用。',
                     '我上一轮没有再度唤起DIGR，只是指出错误。',
                     '“DIGR：研究问题”是之前的请求。', '{"event":"v1-close"}',
                     'digr：任务', 'Digr：任务']:
            with self.subTest(text=text):
                self.assertEqual(classify_invocation(text)['classification'], 'NATIVE')

    def test_surface_help_invalid_discussion_and_parameter_preservation(self):
        for text, expected in [('DIGR/help', 'HELP'), ('DIGR是什么？', 'NATIVE'),
                ('DIGR', 'INVALID'), ('DIGR： ', 'INVALID'), ('DIGR（T=20min：任务', 'INVALID'),
                ('DIGR现在的默认DIGR:模式有问题', 'NATIVE')]:
            with self.subTest(text=text):
                self.assertEqual(classify_invocation(text)['classification'], expected)
        result = classify_invocation('深度迭代（N（12），S（n（3）））：讨论方案')
        self.assertEqual(result['classification'], 'EXECUTING')
        self.assertEqual(result['parameter_text'], '（N（12），S（n（3）））')

    def test_digrp_longest_alias_selects_paper_without_changing_the_thin_route(self):
        from runtime.routing import candidate_route_key
        raw = '\u3000 DIGRP（N（12），S（n（3）））：完整论文：保留原任务\n'
        result = classify_invocation(raw, p_run='1.9.0@' + '1' * 40)
        self.assertEqual(candidate_route_key(raw), 'DIGR')
        self.assertEqual(result['route_key'], 'DIGR')
        self.assertEqual(result['invocation_key'], 'DIGRP')
        self.assertEqual(result['classification'], 'EXECUTING')
        self.assertEqual(result['parameter_text'], '（N（12），S（n（3）））')
        self.assertEqual(result['task'], '完整论文：保留原任务\n')
        self.assertEqual((result['addon_hint'], result['addon_selection']), ('paper', 'paper'))
        self.assertFalse(result['live_acquisition_performed'])
        self.assertFalse(result['run_started'])
        boundary = decide_boundary('NEW_TURN', raw, active=self.active)
        self.assertEqual((boundary.mode, boundary.route_key), ('ROUTE_PENDING', 'DIGR'))
        self.assertTrue(boundary.preserve_task)
        self.assertEqual(boundary.after_route, 'CONTINUE')

    def test_paper_alias_help_invalid_and_discussion_are_hints_not_task_selection(self):
        cases = [('DIGRP/help', 'HELP'), ('DIGRP', 'INVALID'), ('DIGRP： ', 'INVALID'),
                 ('DIGRP（N（12）：任务', 'INVALID'), ('DIGRP是什么？', 'NATIVE'),
                 ('DIGRProblem：这里只是单词讨论', 'NATIVE')]
        for text, expected in cases:
            with self.subTest(text=text):
                result = classify_invocation(text, p_run='1.9.0@' + '1' * 40)
                self.assertEqual(result['classification'], expected)
                self.assertEqual(result['addon_hint'], 'paper')
                self.assertIsNone(result['addon_selection'])
        for text in ('digrp：任务', 'Digrp：任务', '“DIGRP：任务”是引文', '请用DIGRP：任务'):
            with self.subTest(text=text):
                result = classify_invocation(text)
                self.assertEqual(result['classification'], 'NATIVE')
                self.assertIsNone(result['addon_hint'])
                self.assertIsNone(result['addon_selection'])
        ordinary = classify_invocation('DIGR：研究题名包含DIGRP的工具')
        self.assertEqual(ordinary['classification'], 'EXECUTING')
        self.assertIsNone(ordinary['addon_selection'])

    def test_paper_selection_survives_session_creation_and_an_ordinary_followup(self):
        from runtime.codex_session import create_session
        from runtime.codex_lifecycle import ingest_message, load_lifecycle
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            request = base / 'request.txt'
            request.write_text('DIGRP（N（12））：完整处理合成论文\n', encoding='utf-8')
            session = base / 'session'
            metadata = create_session(session, request=request, p_run='0.8.5@' + 'a' * 40,
                visits_path=base / 'visits.jsonl', run_id='synthetic-paper-alias')
            selected = metadata['initial_invocation']
            self.assertEqual((selected['invocation_key'], selected['addon_selection']), ('DIGRP', 'paper'))
            self.assertEqual(load_lifecycle(session)['current_message']['addon_selection'], 'paper')
            followup = base / 'followup.txt'
            followup.write_text('把解释接着写完，仍沿用原来的论文范围。', encoding='utf-8')
            result = ingest_message(session, source=followup, source_ref='synthetic-followup')
            self.assertEqual((result['status'], result['current_message']['surface']), ('ACTIVE', 'NATIVE'))
            saved = json.loads((session / 'session.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['initial_invocation'], selected)
            self.assertEqual(saved['request_sha256'], metadata['request_sha256'])
            help_request = base / 'help.txt'
            help_request.write_text('DIGRP/help', encoding='utf-8')
            help_session = base / 'help-session'
            with self.assertRaisesRegex(ValueError, 'EXECUTING original request'):
                create_session(help_session, request=help_request, p_run='0.8.5@' + 'a' * 40,
                    visits_path=base / 'visits.jsonl', run_id='synthetic-help')
            self.assertFalse(help_session.exists())

    def test_steer_preserves_task_and_mode(self):
        result = decide_boundary(
            'STEER', '不用适配手机，保留原样式', active=self.active,
            expected_turn_id='turn-1',
        )
        self.assertEqual((result.mode, result.action), ('DEEP', 'CONTINUE'))
        self.assertTrue(result.preserve_task)
        self.assertEqual(result.continuation_of, 'turn-1')

    def test_changed_goal_requires_realign_not_silent_mutation(self):
        result = decide_boundary(
            'STEER', '改做另一个任务', active=self.active,
            expected_turn_id='turn-1', goal_changed=True,
        )
        self.assertEqual(result.action, 'REALIGN_GOAL')
        self.assertTrue(result.preserve_task)

    def test_steer_rejects_stale_or_missing_turn(self):
        for active, expected in ((None, 'turn-1'), (self.active, None), (self.active, 'old')):
            with self.subTest(active=active, expected=expected), self.assertRaises(ValueError):
                decide_boundary('STEER', '补充', active=active, expected_turn_id=expected)

    def test_every_candidate_requires_routing_not_premature_execution(self):
        messages = ('\u3000 DIGR/help', 'DIGR是什么？', 'DIGR：任务', '深度迭代：任务')
        for message in messages:
            with self.subTest(message=message):
                result = decide_boundary('NEW_TURN', message)
                self.assertTrue(result.route_required)
                self.assertEqual(result.mode, 'ROUTE_PENDING')
                self.assertEqual(result.action, 'ACQUIRE_LIVE_PIN_FIRST')
        for message in ('digr：任务', 'Digr：任务', '请用DIGR处理'):
            self.assertFalse(decide_boundary('NEW_TURN', message).route_required)

    def test_prefixed_steer_still_routes_without_replacing_current_task(self):
        result = decide_boundary(
            'STEER', 'DIGR：补充一个要求', active=self.active, expected_turn_id='turn-1',
        )
        self.assertTrue(result.route_required)
        self.assertTrue(result.preserve_task)
        self.assertEqual(result.after_route, 'CONTINUE')

    def test_every_prefixed_host_new_turn_routes_without_ending_the_task(self):
        for text in ('DIGR：补充要求', 'DIGR/help', 'DIGR是什么？', 'DIGR： '):
            with self.subTest(text=text):
                result = decide_boundary('NEW_TURN', text, active=self.active)
                self.assertTrue(result.route_required)
                self.assertTrue(result.preserve_task)
                self.assertEqual(result.continuation_of, 'turn-1')
                self.assertEqual(result.after_route, 'CONTINUE')

    def test_control_events_do_not_start_new_runs(self):
        restored = decide_boundary('COMPACTION', active=self.active)
        self.assertEqual(restored.action, 'RESTORE_REAL_STATE')
        self.assertEqual(restored.continuation_of, 'turn-1')
        stopped = decide_boundary('INTERRUPT', active=self.active)
        self.assertEqual(stopped.action, 'SUSPEND_ACTIVITY_PRESERVE_TASK')
        self.assertTrue(stopped.preserve_task)
        for event in ('COMPACTION', 'INTERRUPT'):
            with self.assertRaises(ValueError):
                decide_boundary(event, 'a new user message', active=self.active)

    def test_availability_flags_cannot_mint_canonical_proof(self):
        report = capability_report(dict.fromkeys(CAPABILITY_NAMES, 'AVAILABLE'))
        self.assertEqual(report['execution_mode'], 'MODEL_NATIVE')
        self.assertEqual(report['attestation_level'], 'NONE')
        self.assertEqual(capability_report({})['capabilities']['monotonic_clock'], 'UNKNOWN')
        with self.assertRaises(ValueError):
            capability_report({'shell': True})


class CodexDistributionTests(unittest.TestCase):
    def test_packaged_profile_and_light_export(self):
        report = verify_distribution(ROOT)
        self.assertFalse(report['live_repository_acquisition'])
        self.assertFalse(report['run_started'])
        self.assertFalse(report['global_install_performed'])
        self.assertEqual(
            instruction_text(ROOT, 'light'),
            (ROOT / 'codex/AGENTS.light.md').read_text(encoding='utf-8'),
        )

    def test_default_depth_is_the_implicit_preference_baseline(self):
        preference = depth_preferences(ROOT)
        self.assertEqual(preference['implicit_deep'], {
            'N': 12, 'R': 4, 'D': 3, 'V': 3, 'F': 3, 'S': {'n': 3, 'r': 1, 'b': 0, 't': 0},
            'L': 4, 'M': 1, 'X': 0, 'C': 0, 'U': 0, 'T': 0, 'B': 0,
        })
        self.assertEqual(preference['preset_semantics'], 'QUALITATIVE_RESEARCH_INTENSITIES')
        self.assertEqual(preference['calibration'], 'TASK_DERIVED_ESTIMATES_PRESERVE_EXPLICIT_REQUIREMENTS')
        self.assertEqual(preference['autonomous_downshift_after_init'], 'ESTIMATES_ONLY_WITH_REASON')
        self.assertEqual(preference['unit_semantics'], 'codex/PARAMETERS.md')
        self.assertTrue(preference['complex_tasks_raise_investment'])
        self.assertEqual(preference['isolation_mode'], 'CONTINUOUS_MAIN_L4_OR_SINGLE_CHAT_L1_4')
        self.assertFalse(preference['low_isolation_fallback'])
        self.assertEqual(preference['progress_stream'], 'MATERIAL_USER_COMMENTARY')

    def test_changed_instruction_is_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shutil.copytree(ROOT / 'codex', root / 'codex')
            with (root / 'codex/PROTOCOL.md').open('a', encoding='utf-8') as f:
                f.write('\nchanged\n')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                verify_distribution(root)

    def test_combined_host_export_preserves_layers_and_existing_files(self):
        combined = instruction_text(ROOT, 'codex-agents')
        self.assertTrue(combined.startswith(instruction_text(ROOT, 'experimental-router').rstrip()))
        self.assertTrue(combined.endswith(instruction_text(ROOT, 'light')))
        cli = [sys.executable, '-B', str(ROOT / 'tools/codex.py')]
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / 'new' / 'AGENTS.txt'
            result = subprocess.run([*cli, 'profile', 'export', 'codex-agents', '--out', str(out)],
                                    capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(json.loads(result.stdout)['global_install_performed'])
            self.assertEqual(out.read_text(encoding='utf-8'), combined)
            again = subprocess.run([*cli, 'profile', 'export', 'codex-agents', '--out', str(out)],
                                   capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(again.returncode, 2)
            self.assertEqual(out.read_text(encoding='utf-8'), combined)

    def test_incomplete_hash_set_or_version_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shutil.copytree(ROOT / 'codex', root / 'codex')
            path = root / 'codex/manifest.json'
            manifest = json.loads(path.read_text(encoding='utf-8'))
            manifest['file_sha256'].pop('codex/STARTUP.md')
            path.write_text(json.dumps(manifest), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'hash set'):
                verify_distribution(root)
            (root / 'codex/VERSION').write_text('different', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'identity mismatch'):
                verify_distribution(root)

    def test_cli_check_boundary_and_invalid_input(self):
        cli = [sys.executable, '-B', str(ROOT / 'tools/codex_profile.py')]
        result = subprocess.run(cli + ['check'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)['run_started'])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'event.json'
            path.write_text(json.dumps({'event': 'NEW_TURN', 'message': 'DIGR/help'}), encoding='utf-8')
            result = subprocess.run(cli + ['boundary', '--input', str(path)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)['route_required'])
            path.write_text('[]', encoding='utf-8')
            result = subprocess.run(cli + ['boundary', '--input', str(path)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 2)
            self.assertNotIn('Traceback', result.stderr)

    def test_candidate_does_not_modify_stable_protocol_identity(self):
        manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['version'], '5.0.0-alpha.5')
        self.assertEqual(manifest['entrypoint'], 'entry/DEEP_ITERATION_ENTRY.md')


if __name__ == '__main__':
    unittest.main()
