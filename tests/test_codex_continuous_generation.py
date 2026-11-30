"""Real helper/CLI transitions using constructed inputs, not model A/B results."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from runtime.codex_profile import classify_invocation
from runtime.codex_presets import preset_catalog
from runtime.codex_foundation import BRIEF_FIELDS, propose_foundation, adopt_commission
from runtime.codex_session import create_session, create_line, set_line_parameters, task_parameters
from runtime.codex_lifecycle import ingest_message, handle_message, load_lifecycle
from runtime.codex_return import seal_return, response_body, close_return, return_status
from runtime.codex_response import validate_response
from runtime import codex_review as review, codex_continuity as continuity, codex_main as main

REPO = Path(__file__).resolve().parents[1]
PIN = '3.0.0@' + 'd' * 40
OLD = '2.4.2@' + 'a' * 40


class ContinuousGenerationTests(unittest.TestCase):
    def setUp(self):
        (REPO / '.cache').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='generation3-', dir=REPO / '.cache')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.number = 0

    def file(self, name, value):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value, encoding='utf-8')
        return path

    def task(self, head='', pin=PIN):
        self.number += 1
        request = self.file(f'request{self.number}.txt', f'DIGR({head}): Use Chat as Main and complete the requested result.')
        root = self.base / f'task{self.number}'
        metadata = create_session(root, request=request, p_run=pin, visits_path=self.base / 'visits.jsonl')
        brief = {key: 'Constructed task-specific fixture: ' + key for key in BRIEF_FIELDS}
        if pin == PIN:
            brief['paper_pool_routing'] = {'academic': False, 'reason': 'Nonacademic tool integration fixture',
                'baseline': {'environment': ['fixture'], 'routes': ['normal CLI'], 'access': [], 'search': [], 'research': []}}
        proposal = {'brief': brief, 'questions': []}
        if 'U=1' in head:
            proposal['intent_review'] = {'formation': 'same-context', 'source': self.source(),
                                         'conclusion': 'Reread the actual commission and removed an invented requirement.'}
        proposed = propose_foundation(root, proposal, reason='Actual fixture commission')
        adopt_commission(root, {'revision': proposed['revision'], 'commission_source': metadata['request_origin'],
            'commission_sha256': metadata['request_sha256'],
            'commission_scope_quote': 'Use Chat as Main and complete the requested result.',
            'explicit_execution_commission': True, 'no_new_user_choice': True, 'reason': 'Fixture explicit commission'})
        if pin == PIN:
            create_line(root, 'M01', owner='Main')
        return root

    def source(self, content='Actual public research, reasons, evidence and disposition.'):
        self.number += 1
        return {'path': str(self.file(f'public{self.number}.md', content)), 'source_ref': f'fixture:public{self.number}'}

    def selected(self, text='Completed useful result with its supporting reasoning.'):
        self.number += 1
        return self.file(f'return{self.number}.json', {'schema_version': 4, 'result': text, 'artifacts': []})

    def open_review(self, root, selected):
        return review.operate(root, 'open', {'return_input': str(selected), 'source': self.source(),
            'formation': 'same-context', 'actors': {k: 'Main' for k in ('producer', 'questioner', 'judge')}})

    def op(self, root, action, **supplied):
        return review.operate(root, action, {'actor': 'Main', 'source': self.source(), **supplied})

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(REPO / 'tools/codex.py'), *map(str, args)],
            cwd=REPO, capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})

    def test_current_modes_qualitative_tiers_and_frozen_l3(self):
        for tier in ('Light', 'Less', 'Default', 'More', 'Max'):
            new = classify_invocation(f'DIGR({tier}): task', p_run=PIN)['depth_preferences']
            self.assertEqual(new['preference_baseline']['L'], 4)
            self.assertEqual(new['preference_baseline']['C'], 0)
            self.assertTrue(new['research_intensity'])
        chat = classify_invocation('DIGR(L=1.4,F=10,D=2): task', p_run=PIN)
        self.assertEqual(chat['depth_preferences']['explicit_overrides'], {'L': '1.4', 'F': 10, 'D': 2})
        old = classify_invocation('DIGR(Max): task', p_run=OLD)['depth_preferences']['preference_baseline']
        self.assertEqual((old['L'], old['N'], old['C']), (3, 24, 1))
        for mode in ('3', '2', '1.40', 'fake'):
            self.assertEqual(classify_invocation(f'DIGR(L={mode}): task', p_run=PIN)['classification'], 'INVALID')
        self.assertEqual(classify_invocation('DIGR(L=4): task', p_run=OLD)['classification'], 'INVALID')
        hard = classify_invocation('DIGR(min=60min): task', p_run=PIN)['depth_preferences']['explicit_overrides']
        self.assertEqual(hard, {'T': '60min', 'B': 1})
        self.assertEqual(classify_invocation('DIGR(min=60min,B=0): task', p_run=PIN)['classification'], 'INVALID')
        combined = classify_invocation('DIGR(target=60min,min=30min): task', p_run=PIN)['depth_preferences']
        self.assertEqual(combined['explicit_overrides'], {'T': '30min', 'B': 1})
        self.assertEqual(combined['soft_time_target'], '60min')
        external = classify_invocation('DIGR(L=4,X=1): task', p_run=PIN)
        self.assertEqual(external['delivery_selection']['mode'], 'external')

    def test_plain_task_no_parameter_form_closes_schema4_through_cli(self):
        root = self.task()
        self.assertEqual(task_parameters(root)['parameters']['F'], 0)
        self.assertEqual(task_parameters(root)['parameters']['C'], 0)
        selected = self.selected('A full result. When a < b, use the first construction.')
        self.assertEqual(self.cli('return', 'seal', '--root', root, '--input', selected).returncode, 0)
        body = self.cli('return', 'body', '--root', root)
        self.assertEqual(body.returncode, 0, body.stderr)
        self.assertIn('a < b', body.stdout)
        self.assertNotIn('## 工作过程', body.stdout)
        self.assertEqual(close_return(root, reason='Actual fixture result returned')['lifecycle_status'], 'CLOSED')

    def test_explicit_requirements_and_reasoned_estimate_changes(self):
        root = self.task('N=2,S(n=1),L=1.4')
        line = json.loads((root / 'lines/M01/line.json').read_text(encoding='utf-8'))
        self.assertEqual(line['parameters']['L'], '1.4')
        values = deepcopy(line['parameters']); values['D'] = 3
        set_line_parameters(root, 'M01', parameters=values, reasons={'D': 'Three distinct alternatives appeared'})
        values['D'] = 1
        set_line_parameters(root, 'M01', parameters=values, reasons={'D': 'Two branches collapsed into the same premise'})
        values['N'] = 1
        with self.assertRaisesRegex(ValueError, 'explicit requirements'):
            set_line_parameters(root, 'M01', parameters=values, reasons={'N': 'Assistant wants less'})
        source = self.file('revision.txt', 'DIGR(N=1): Keep the same task and revise the explicit count.')
        msg = ingest_message(root, source=source, source_ref='fixture:revision', route_pin=PIN)
        handle_message(root, message_id=msg['message_id'], action='continue', reason='Actual new numeric user instruction')
        set_line_parameters(root, 'M01', parameters=values, reasons={'N': 'Actual source-bound user change'})

    def test_checkpoint_preserves_understanding_and_marks_changed_materials(self):
        root = self.task()
        artifact = self.file('construction.md', 'A construction and the conditions under which it holds.')
        continuity.checkpoint(root, {'understanding': 'The condition is necessary; alternative B failed at the boundary.',
            'pending': ['Investigate the boundary case'], 'references': [str(artifact)], 'source_ref': 'fixture:research'})
        packet = continuity.packet(root)
        self.assertTrue(packet['checkpoint']['references'][0]['current'])
        artifact.write_text('Changed premise', encoding='utf-8')
        self.assertFalse(continuity.packet(root)['checkpoint']['references'][0]['current'])
        self.assertIn('alternative B failed', packet['checkpoint']['understanding'])

    def test_equivalent_time_units_preserve_real_hard_requirements(self):
        root = self.task('min=1min,S(t=1分钟,b=1)')
        values = json.loads((root / 'lines/M01/line.json').read_text(encoding='utf-8'))['parameters']
        values['T'] = 60; values['S']['t'] = 60
        updated = set_line_parameters(root, 'M01', parameters=values, reasons={'T': 'Equivalent seconds', 'S.t': 'Equivalent seconds'})
        self.assertEqual(updated['parameters']['B'], 1)

    def test_chat_u1_records_actual_same_context_intent_research(self):
        root = self.task('L=1.4,U=1')
        foundation = json.loads((root / 'foundation.json').read_text(encoding='utf-8'))
        self.assertEqual(foundation['intent_review']['formation'], 'same-context')
        self.assertIn('actual commission', foundation['intent_review']['conclusion'])

    def test_formal_external_candidate_does_not_require_duplicate_native_author(self):
        from runtime import codex_production as production, codex_consult as consult
        from tests.test_codex_production import ProductionRecordTests
        root = self.task('Claude')
        scope = self.file('author-scope.md', 'Actual constructed assignment, source and acceptance criteria.')
        started = production.start(root, 'work', scope_path=scope, actor='Main', dispatch_ref='fixture:Main-owned-scope')
        self.assertEqual(started['native_formation'], 'MAIN_CONTINUOUS')
        self.assertIsNone(started['native'])
        consult.prepare_request(root, input_path=scope, exchange_id='author', production_id='work', max_tokens=100)
        self.root = root  # Use the existing explicitly constructed local receipt fixture; no provider request.
        ProductionRecordTests.fixture_return(self, 'author', 'Complete constructed external author candidate.')
        review_request = consult.prepare_request(root, input_path=scope, exchange_id='author-review', production_id='work',
            production_stage='arbitration', candidate_exchange='author', max_tokens=100)
        self.assertNotIn('native_sha256', consult._load(root, 'author-review')[1]['production'])
        ProductionRecordTests.fixture_return(self, 'author-review', 'Checked the complete author candidate against its actual assignment.')
        final = self.file('author-final.md', 'Actual final artifact adopts the author construction.')
        applied = production.record_applied(root, 'work', candidate_exchanges=['author'],
            arbitration_exchange='author-review',
            decision_ref='fixture:Main-compared-original-and-result', output_path=final,
            effect='Adopted the useful author construction without a fabricated second native draft.')
        self.assertTrue(applied['complete'])
        self.assertIsNone(applied['native'])

    def test_council_records_main_actual_formation_without_claiming_isolated_native(self):
        from runtime.codex_council import create_council
        root = self.task()
        create_council(root, council_id='research', native_actors=['Main'], member_count=1)
        state = json.loads((root / 'councils/research/council.json').read_text(encoding='utf-8'))
        self.assertEqual(state['native_formation'], 'same-context')
        self.assertFalse(state['native_responsibility_credit'])

    def test_responsive_issue_ruling_bounded_supplement_and_reopening(self):
        root = self.task('C=1')
        selected = self.selected(); self.open_review(root, selected)
        issue = lambda i: {'id': i, 'basis': 'Actual requirement', 'location': 'Current result',
                           'claim': 'A specific premise is missing', 'impact': 'Changes the conclusion'}
        self.op(root, 'file', issues=[issue('C1'), issue('C2')])
        self.op(root, 'answer', issue_id='C1', response='The source establishes this condition.')
        self.op(root, 'rule', issue_id='C1', outcome='DISMISSED', reason='The actual original condition covers it.')
        self.assertEqual(review.status(root)['status'], 'OPEN')  # C1 can be ruled before C2 is ready.
        self.op(root, 'file', kind='supplement', issues=[])
        with self.assertRaisesRegex(ValueError, 'one routine'):
            self.op(root, 'file', kind='supplement', issues=[])
        self.op(root, 'answer', issue_id='C2', response='Another original condition answers the second issue.')
        self.op(root, 'rule', issue_id='C2', outcome='DISMISSED', reason='This premise is also established.')
        self.op(root, 'rule', outcome='ACQUITTED', reason='The actual investigation supports the result.', obligations='Actual task responsibilities completed.')
        self.assertTrue(review.status(root)['can_close'])
        self.op(root, 'reopen', issue_id='C1')
        self.op(root, 'answer', issue_id='C1', response='Reconsidered the strongest counterargument.')
        self.op(root, 'rule', issue_id='C1', outcome='DISMISSED', reason='Still follows from the same original premise.')
        with self.assertRaisesRegex(ValueError, 'one routine'):
            self.op(root, 'reopen', issue_id='C1')
        self.op(root, 'reopen', issue_id='C1', decisive_basis='A new logical counterexample drawn from unchanged source bytes.')
        self.assertFalse(review.status(root)['can_close'])

    def test_equivalent_rebinding_and_substantive_change(self):
        root = self.task('C=1'); selected = self.selected(); self.open_review(root, selected)
        self.op(root, 'file', issues=[])
        self.op(root, 'rule', outcome='ACQUITTED', reason='Actual no-issue review completed.', obligations='Current responsibilities completed.')
        before = json.loads(selected.read_text(encoding='utf-8'))
        before['result'] = before['result'].replace('useful result', '**useful result**')
        selected.write_text(json.dumps(before), encoding='utf-8')
        self.assertEqual(review.status(root)['status'], 'STALE')
        self.op(root, 'rebind', equivalent=True, affected_issues=[], reason='Only a trailing presentation newline changed.')
        self.assertTrue(review.status(root)['can_close'])
        before['result'] = 'A substantively different claim.'
        selected.write_text(json.dumps(before), encoding='utf-8')
        self.op(root, 'rebind', affected_issues=[], reason='The result changes and requires a new closing judgment.')
        self.assertFalse(review.status(root)['can_close'])

    def test_independent_review_cannot_be_same_actor_role_play(self):
        root = self.task('C=1'); selected = self.selected()
        with self.assertRaisesRegex(ValueError, 'three distinct'):
            review.operate(root, 'open', {'return_input': str(selected), 'source': self.source(), 'formation': 'independent',
                'actors': {k: 'Main' for k in ('producer', 'questioner', 'judge')}})

    def test_c1_reaches_normal_return_and_court_cli(self):
        root = self.task('C=1'); selected = self.selected(); self.open_review(root, selected)
        self.assertFalse(seal_return(root, selected)['can_close'])
        self.op(root, 'file', issues=[])
        self.op(root, 'rule', outcome='ACQUITTED', reason='Read the actual requirements and completed result.',
                obligations='Actual scope and required work are complete in this constructed fixture.')
        self.assertEqual(self.cli('court', 'status', '--root', root).returncode, 0)
        self.assertTrue(seal_return(root, selected)['can_close'])
        self.assertEqual(close_return(root, reason='Actual reviewed result returned')['lifecycle_status'], 'CLOSED')

    def test_same_pin_module_loading_preserves_full_integrity_and_recovery(self):
        from runtime.codex_transport import CodexRepositoryTransport, REF_URL, BRANCH_URL, REF, REPOSITORY, MANIFEST, load_acquisition
        from runtime.repository_transport import TransportResponse
        from runtime.protocol_pin import raw_file_url
        manifest = json.loads((REPO / 'codex/manifest.json').read_text(encoding='utf-8'))
        responses = {REF_URL: json.dumps({'ref': 'refs/heads/' + REF, 'object': {'type': 'commit', 'sha': 'd' * 40}}).encode(),
            BRANCH_URL: json.dumps({'name': REF, 'commit': {'sha': 'd' * 40}}).encode()}
        for name in [MANIFEST, *manifest['file_sha256']]:
            responses[raw_file_url(*REPOSITORY.split('/'), 'd' * 40, name)] = (REPO / name).read_bytes()
        calls = []
        def fetch(request):
            calls.append(request)
            return TransportResponse(request.url, 200, responses[request.url], 'direct_https',
                'live_direct' if request.mutable_ref else 'immutable_sha')
        transport = CodexRepositoryTransport(fetch)
        startup = transport.acquire()
        with self.assertRaisesRegex(ValueError, 'execution core'):
            transport.acquire('module', startup=startup, module='court')
        execution = transport.acquire('execution', startup=startup)
        self.assertNotIn('codex/COURT.md', execution.files)
        boundary = len(calls)
        module = transport.acquire('module', startup=execution, module='court')
        self.assertIn('codex/COURT.md', module.files)
        self.assertTrue(all(not request.mutable_ref for request in calls[boundary:]))
        module.export(self.base / 'acquired-module')
        restored = load_acquisition(self.base / 'acquired-module')
        self.assertEqual(restored.loaded_modules, ('court',))
        (self.base / 'acquired-module/codex/COURT.md').write_text('tampered', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'bytes changed'):
            load_acquisition(self.base / 'acquired-module')

    def test_main_bridge_actual_candidate_stale_context_takeover_and_pause(self):
        root = self.task()
        metadata = json.loads((root / 'session.json').read_text(encoding='utf-8'))
        claim = {'host': 'chat', 'actor': 'ChatMain', 'source_ref': metadata['request_origin'], 'selection_quote': 'Use Chat as Main'}
        current = main.claim(root, claim)
        artifact = self.file('candidate.md', 'Actual candidate from the selected Main.')
        decision = {'actor': 'ChatMain', 'epoch': current['epoch'], 'decision_token': current['decision_token'],
            'operation_id': 'apply-1', 'decision': 'Adopt the actual candidate with its established premise.',
            'candidate': str(artifact), 'candidate_sha256': sha256(artifact.read_bytes()).hexdigest(),
            'line_id': 'M01', 'next_action': 'Perform the necessary use check'}
        applied = main.apply(root, decision)
        self.assertEqual(applied['status'], 'APPLIED')
        self.assertEqual(main.apply(root, decision), applied)  # Actual idempotent replay.
        with self.assertRaisesRegex(ValueError, 'changed'):
            main.apply(root, {**decision, 'operation_id': 'stale-new-operation'})
        main.claim(root, claim)
        with self.assertRaisesRegex(ValueError, 'stale or unassigned'):
            main.apply(root, decision)
        pause = self.file('pause.txt', 'Pause the current task.')
        message = ingest_message(root, source=pause, source_ref='fixture:pause')
        handle_message(root, message_id=message['message_id'], action='pause', reason='Actual fixture pause')
        with self.assertRaises(ValueError):
            main.apply(root, decision)

    def test_uncertain_main_application_survives_takeover_without_resend(self):
        root = self.task()
        metadata = json.loads((root / 'session.json').read_text(encoding='utf-8'))
        claim = {'host': 'chat', 'actor': 'ChatMain', 'source_ref': metadata['request_origin'], 'selection_quote': 'Use Chat as Main'}
        current = main.claim(root, claim)
        artifact = self.file('uncertain.md', 'Actual complete candidate')
        decision = {'actor': 'ChatMain', 'epoch': current['epoch'], 'decision_token': current['decision_token'],
            'operation_id': 'uncertain-1', 'decision': 'Apply the actual candidate.', 'candidate': str(artifact),
            'candidate_sha256': sha256(artifact.read_bytes()).hexdigest(), 'line_id': 'M01', 'next_action': 'Read result'}
        with patch('runtime.codex_main.update_line', side_effect=OSError('constructed disk interruption')):
            with self.assertRaises(OSError):
                main.apply(root, decision)
        takeover = main.claim(root, claim)
        self.assertEqual(takeover['operations']['uncertain-1']['status'], 'RESERVED_UNCERTAIN')
        reconciled = main.reconcile(root, {'actor': 'ChatMain', 'epoch': takeover['epoch'],
            'operation_id': 'uncertain-1', 'reason': 'Read actual candidate and line after interruption'})
        self.assertEqual(reconciled['status'], 'UNRESOLVED_CHANGED_OR_NOT_APPLIED')

    def test_uncertain_main_same_candidate_does_not_prove_line_state_was_applied(self):
        from runtime.codex_session import update_line
        root = self.task()
        metadata = json.loads((root / 'session.json').read_text(encoding='utf-8'))
        claim = {'host': 'chat', 'actor': 'ChatMain', 'source_ref': metadata['request_origin'], 'selection_quote': 'Use Chat as Main'}
        artifact = self.file('existing.md', 'Actual candidate already associated with the line.')
        update_line(root, 'M01', candidate=artifact, content_status='IN_PROGRESS',
                    responsibility_status='UNVERIFIED', next_action='Old unfinished action', owner='OldMain')
        current = main.claim(root, claim)
        decision = {'actor': 'ChatMain', 'epoch': current['epoch'], 'decision_token': current['decision_token'],
            'operation_id': 'same-candidate', 'decision': 'Finish the actual candidate and record its checked status.',
            'candidate': str(artifact), 'candidate_sha256': sha256(artifact.read_bytes()).hexdigest(),
            'line_id': 'M01', 'content_status': 'COMPLETE', 'responsibility_status': 'COMPLETE',
            'next_action': 'Return the checked result'}
        with patch('runtime.codex_main.update_line', side_effect=OSError('constructed pre-write interruption')):
            with self.assertRaises(OSError):
                main.apply(root, decision)
        reconciled = main.reconcile(root, {'actor': 'ChatMain', 'epoch': current['epoch'],
            'operation_id': 'same-candidate', 'reason': 'Candidate matches but the actual states and owner were not applied.'})
        self.assertEqual(reconciled['status'], 'UNRESOLVED_CHANGED_OR_NOT_APPLIED')

    def test_main_recovery_confirms_all_observed_effects_after_write_interruption(self):
        from runtime.codex_session import update_line
        root = self.task()
        metadata = json.loads((root / 'session.json').read_text(encoding='utf-8'))
        claim = {'host': 'chat', 'actor': 'ChatMain', 'source_ref': metadata['request_origin'], 'selection_quote': 'Use Chat as Main'}
        current = main.claim(root, claim)
        artifact = self.file('written.md', 'Actual candidate successfully written before interruption.')
        decision = {'actor': 'ChatMain', 'epoch': current['epoch'], 'decision_token': current['decision_token'],
            'operation_id': 'post-write', 'decision': 'Apply the actual checked result.', 'candidate': str(artifact),
            'candidate_sha256': sha256(artifact.read_bytes()).hexdigest(), 'line_id': 'M01',
            'content_status': 'COMPLETE', 'responsibility_status': 'COMPLETE', 'next_action': 'Return result',
            'unhandled': ['Explain remaining external capability boundary']}
        def write_then_interrupt(*args, **kwargs):
            update_line(*args, **kwargs)
            raise OSError('constructed interruption after atomic line write')
        with patch('runtime.codex_main.update_line', side_effect=write_then_interrupt):
            with self.assertRaises(OSError):
                main.apply(root, decision)
        takeover = main.claim(root, claim)
        reconciled = main.reconcile(root, {'actor': 'ChatMain', 'epoch': takeover['epoch'],
            'operation_id': 'post-write', 'reason': 'Read back all intended states, owner, pending matters and actual candidate bytes.'})
        self.assertEqual(reconciled['status'], 'APPLIED')
        self.assertEqual(reconciled['reconciliation']['observed_line']['owner'], 'ChatMain')


if __name__ == '__main__':
    unittest.main()
