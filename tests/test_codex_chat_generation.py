"""Real local transitions and exports; constructed fixtures, no Chat model calls."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from runtime.codex_session import create_session, create_line, update_line, _read_json
from runtime.codex_foundation import BRIEF_FIELDS, propose_foundation, adopt_commission
from runtime.codex_lifecycle import ingest_message, handle_message, load_lifecycle
from runtime.codex_return import seal_return, close_return, return_status
from runtime.codex_execution import packet
from runtime.codex_continuity import checkpoint, packet as recovery
from runtime.codex_chat import bind, unbind, feedback, export_kit, opening
from runtime.codex_profile import classify_invocation

REPO = Path(__file__).resolve().parents[1]
PIN = '3.1.0@' + 'e' * 40
OLD = '3.0.0@' + 'd' * 40


class ChatGenerationTests(unittest.TestCase):
    def setUp(self):
        (REPO / '.cache').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=REPO / '.cache', prefix='chat-generation-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.number = 0

    def file(self, name, value):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value, encoding='utf-8')
        return path

    def task(self, pin=PIN, head='L=1.4'):
        self.number += 1
        request = self.file(f'request{self.number}.txt', f'DIGR({head}): Complete this actual task using Chat as Main.')
        root = self.base / f'task{self.number}'
        meta = create_session(root, request=request, p_run=pin, visits_path=self.base / 'visits.jsonl')
        brief = {key: 'Constructed integration fixture: ' + key for key in BRIEF_FIELDS}
        brief['paper_pool_routing'] = {'academic': False, 'reason': 'Nonacademic local integration fixture',
            'baseline': {'environment': ['fixture'], 'routes': ['normal CLI'], 'access': [], 'search': [], 'research': []}}
        proposed = propose_foundation(root, {'brief': brief, 'questions': []}, reason='Actual fixture commission')
        adopt_commission(root, {'revision': proposed['revision'], 'commission_source': meta['request_origin'],
            'commission_sha256': meta['request_sha256'],
            'commission_scope_quote': 'Complete this actual task using Chat as Main.',
            'explicit_execution_commission': True, 'no_new_user_choice': True, 'reason': 'Actual fixture request'})
        create_line(root, 'M01', owner='Main')
        return root

    def pending(self, root, items=('Actual unfinished comparison',)):
        return update_line(root, 'M01', candidate=None, content_status='IN_PROGRESS',
                           responsibility_status='UNVERIFIED', next_action='Read the decisive original source', unhandled=list(items))

    def selected(self):
        self.number += 1
        return self.file(f'return{self.number}.json', {'schema_version': 4,
            'result': 'All requested duties are complete, according to this assistant text.', 'artifacts': []})

    def event(self, turn='turn-1', **extra):
        return {'hook_event_name': 'Stop', 'session_id': 'actual-fixture-host', 'turn_id': turn,
                'stop_hook_active': False, 'last_assistant_message': 'Everything is complete.', **extra}

    def input(self, root, text, action):
        self.number += 1
        message = ingest_message(root, source=self.file(f'message{self.number}.txt', text), source_ref=f'fixture:message{self.number}')
        handle_message(root, message_id=message['message_id'], action=action, reason='Actual fixture input')

    def test_completed_report_cannot_clear_known_line_work(self):
        for mode in ('1.4', '4'):
            root = self.task(head='L=' + mode)
            self.pending(root)
            selected = self.selected()
            self.assertFalse(seal_return(root, selected)['can_close'])
            with self.assertRaisesRegex(ValueError, 'unfinished comparison'):
                close_return(root, reason='The report says complete')
            self.assertEqual(load_lifecycle(root)['status'], 'ACTIVE')
            self.pending(root, ())
            self.assertTrue(seal_return(root, selected)['can_close'])
            self.assertEqual(close_return(root, reason='Actual fixture pending work resolved')['lifecycle_status'], 'CLOSED')

    def test_known_checkpoint_work_is_not_overridden_by_report(self):
        root = self.task()
        checkpoint(root, {'understanding': 'A condition needs investigation', 'pending': ['Check decisive boundary'],
                          'next_action': 'Read its original derivation', 'references': [], 'source_ref': 'fixture:public-work'})
        state = seal_return(root, self.selected())
        self.assertTrue(any('decisive boundary' in x for x in state['cannot_close']))
        self.assertEqual(recovery(root)['execution']['recommended_action'], 'CONTINUE_ACTUAL_WORK')

    def test_changed_input_requires_scoped_checkpoint_reconciliation(self):
        root = self.task()
        checkpoint(root, {'understanding': 'Original scope', 'pending': [], 'references': [], 'source_ref': 'fixture:before'})
        self.input(root, 'DO: Change the remaining comparison within the existing commission.', 'continue')
        self.assertEqual(packet(root)['recommended_action'], 'RECONCILE_CURRENT_WORK')
        self.assertFalse(seal_return(root, self.selected())['can_close'])
        checkpoint(root, {'understanding': 'Reconciled affected scope', 'pending': [], 'references': [], 'source_ref': 'fixture:after'})
        self.assertFalse(packet(root)['closure_issues'])

    def test_absent_or_empty_checkpoint_adds_no_new_formal_gate(self):
        root = self.task()
        work = packet(root)
        self.assertEqual(work['recommended_action'], 'MAIN_JUDGES_RESULT_AND_REQUIREMENTS')
        self.assertFalse(work['semantic_completion'])
        self.assertTrue(seal_return(root, self.selected())['can_close'])

    def test_frozen_3_0_closure_and_mode_semantics_are_unchanged(self):
        root = self.task(pin=OLD)
        self.pending(root)
        self.assertTrue(seal_return(root, self.selected())['can_close'])
        with self.assertRaisesRegex(ValueError, '3.1'):
            packet(root)
        self.assertEqual(feedback(root, self.event()), {})

    def test_unreadable_work_is_unknown_not_empty(self):
        root = self.task()
        target = root / 'continuity/current.json'
        target.parent.mkdir(exist_ok=True)
        target.write_text('{', encoding='utf-8')
        self.assertTrue(any('unreadable current work' in x for x in return_status(root)['cannot_close']))

    def test_feedback_needs_binding_matching_session_and_known_work(self):
        root = self.task()
        self.pending(root)
        self.assertEqual(feedback(root, self.event()), {})
        bind(root, session_id='actual-fixture-host', max_continuations=2)
        self.assertEqual(feedback(root, self.event(session_id='another-chat')), {})
        self.assertEqual(feedback(root, self.event(hook_event_name='Interrupt')), {})
        result = feedback(root, self.event())
        self.assertEqual(result['decision'], 'block')
        self.assertFalse(result['reason'].startswith('DIGR'))
        self.assertEqual(feedback(root, self.event()), {})
        self.assertEqual(_read_json(root / 'continuity/feedback.json')['remaining'], 1)

    def test_no_observed_progress_ends_feedback_instead_of_looping(self):
        root = self.task(); line = self.pending(root)
        bind(root, session_id='actual-fixture-host', max_continuations=3)
        self.assertEqual(feedback(root, self.event())['decision'], 'block')
        result = feedback(root, self.event('turn-2', stop_hook_active=True))
        self.assertNotIn('decision', result)
        Path(line['work']).write_text('Actual changed public fixture work', encoding='utf-8')
        self.assertEqual(feedback(root, self.event('turn-1', stop_hook_active=True))['decision'], 'block')

    def test_feedback_allowance_is_bounded_and_not_a_completion_signal(self):
        root = self.task(); line = self.pending(root)
        bind(root, session_id='actual-fixture-host', max_continuations=1)
        feedback(root, self.event())
        Path(line['work']).write_text('New work but no new continuation budget', encoding='utf-8')
        self.assertNotIn('decision', feedback(root, self.event('turn-2')))
        self.assertTrue(packet(root)['known_pending'])
        self.assertEqual(load_lifecycle(root)['status'], 'ACTIVE')
        self.assertEqual(bind(root, session_id='actual-fixture-host', max_continuations=1)['remaining'], 0)

    def test_pause_pending_input_and_terminal_states_are_respected(self):
        for action, words in (('pause', 'Please pause this task.'), ('stop', 'Please stop this task.'),
                              ('cancel', 'Please cancel this task.')):
            root = self.task(); self.pending(root)
            bind(root, session_id='actual-fixture-host', max_continuations=2)
            self.input(root, words, action)
            self.assertEqual(feedback(root, self.event()), {})
        root = self.task(); self.pending(root)
        bind(root, session_id='actual-fixture-host', max_continuations=2)
        ingest_message(root, source=self.file('pending.txt', 'Change a condition'), source_ref='fixture:pending')
        self.assertEqual(feedback(root, self.event()), {})

    def test_unbind_preserves_task_and_bad_allowance_is_rejected(self):
        root = self.task(); self.pending(root)
        for allowance in (-1, True):
            with self.assertRaises(ValueError):
                bind(root, session_id='actual-fixture-host', max_continuations=allowance)
        bind(root, session_id='actual-fixture-host', max_continuations=2)
        self.assertFalse(unbind(root)['lifecycle_changed'])
        self.assertEqual(feedback(root, self.event()), {})
        self.assertEqual(load_lifecycle(root)['status'], 'ACTIVE')

    def test_kit_is_complete_bounded_read_back_and_not_an_install(self):
        output = self.base / 'kit'
        version = (REPO / 'codex/VERSION').read_text(encoding='utf-8').strip()
        pin = version + '@' + 'e' * 40
        info = export_kit(REPO, output, pin)
        self.assertFalse(info['account_settings_changed'])
        self.assertEqual(info['chat_behavior_validation'], 'NOT_ESTABLISHED')
        self.assertEqual((output / 'DIGR-L1.4-FULL.txt').read_bytes(), (REPO / 'codex/CHAT_DEEP.md').read_bytes())
        for item in info['files']:
            if item['field_limit']:
                self.assertLessEqual(item['utf16_units'], item['field_limit'])
        starter = (output / 'START.txt').read_text(encoding='utf-8').replace('请在这里替换为本次真实任务。', 'Actual fixture task.')
        self.assertEqual(classify_invocation(starter, p_run=pin)['classification'], 'EXECUTING')
        with self.assertRaises(FileExistsError):
            export_kit(REPO, output, pin)
        with self.assertRaises(ValueError):
            export_kit(REPO, self.base / 'wrong-kit', OLD)

    def test_normal_chat_cli_and_hook_json_input(self):
        root = self.task(); self.pending(root)
        bind(root, session_id='actual-fixture-host', max_continuations=1)
        command = [sys.executable, '-B', '-X', 'utf8', str(REPO / 'tools/codex.py'), 'chat', 'packet', '--root', str(root)]
        result = subprocess.run(command, cwd=REPO, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['recommended_action'], 'CONTINUE_ACTUAL_WORK')
        # Build the actual entry explicitly, avoiding a test-only direct path.
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(REPO / 'tools/codex.py'),
            'chat', 'feedback', '--root', str(root), '--event', '-'], cwd=REPO,
            input=json.dumps(self.event()), capture_output=True, text=True, encoding='utf-8',
            env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)['decision'], 'block')

    def test_int_opening_before_u0_is_read_only_and_grants_no_authority(self):
        request = self.file('opening-request.txt', 'DIGR(L=1.4): Compare approaches; the final method is undecided.')
        root = self.base / 'opening-task'
        create_session(root, request=request, p_run=PIN, visits_path=self.base / 'visits.jsonl')
        before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        result = opening(root)
        after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)
        self.assertIsNone(result['existing_u0'])
        self.assertIsNone(result['approach_selected'])
        self.assertFalse(result['foundation_adopted_by_this_packet'])
        self.assertFalse(result['user_approval_requested'])
        self.assertIn('final method is undecided', result['original_request'])

    def test_int_does_not_replace_accepted_u0_or_consume_a_correction(self):
        root = self.task()
        before = (root / 'foundation.json').read_bytes()
        message = ingest_message(root, source=self.file('opening-steer.txt', 'Keep the existing result; change the remaining comparison.'),
                                 source_ref='fixture:opening-steer')
        result = opening(root)
        self.assertEqual(result['existing_u0']['status'], 'CONFIRMED')
        self.assertEqual((root / 'foundation.json').read_bytes(), before)
        life = load_lifecycle(root)
        self.assertEqual(life['message_id'], message['message_id'])
        self.assertNotEqual(life['message_id'], life['handled_message_id'])

    def test_int_packet_respects_frozen_pin_and_terminal_identity(self):
        with self.assertRaisesRegex(ValueError, '3.1'):
            opening(self.task(pin=OLD))
        root = self.task()
        self.input(root, 'Please stop this task.', 'stop')
        result = opening(root)
        self.assertEqual(result['lifecycle'], 'STOPPED')
        self.assertFalse(result['state_changed'])

    def test_hook_read_error_is_neutral_not_exit_two_continuation(self):
        root = self.task(); self.pending(root)
        bind(root, session_id='actual-fixture-host', max_continuations=2)
        (root / 'continuity/feedback.json').write_text('{', encoding='utf-8')
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(REPO / 'tools/codex.py'),
            'chat', 'feedback', '--root', str(root), '--event', '-'], cwd=REPO,
            input=json.dumps(self.event()), capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0)
        self.assertNotIn('decision', json.loads(result.stdout))
        self.assertEqual(load_lifecycle(root)['status'], 'ACTIVE')

    def test_ordinary_state_does_not_read_or_duplicate_source_materials(self):
        root = self.task()
        material = self.file('large-original.txt', 'A decisive original source, not a working-state field.')
        checkpoint(root, {'understanding': 'Actual public understanding', 'pending': [],
                          'references': [str(material)], 'source_ref': 'fixture:original'})
        original = Path.read_bytes
        def read(path):
            if path == material:
                raise AssertionError('ordinary state must not reread original material contents')
            return original(path)
        with patch.object(Path, 'read_bytes', read):
            self.assertIsNone(packet(root)['progress_fingerprint'])
            state = return_status(root)['execution_work']
        self.assertNotIn('checkpoint', state)
        self.assertNotIn('lines', state)
        self.assertNotIn('current_user_source', state)


if __name__ == '__main__':
    unittest.main()
