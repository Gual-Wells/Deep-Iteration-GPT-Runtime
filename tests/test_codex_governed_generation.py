from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import legacy_chat_runtime as codex_chat
from runtime import codex_council, codex_governance as governance, codex_plan, codex_review
from runtime.codex_lifecycle import handle_message, ingest_message
from runtime.codex_foundation import BRIEF_FIELDS, adopt_commission, propose_foundation
from runtime.codex_profile import classify_invocation
from runtime.codex_return import response_body, return_status, seal_return
from runtime.codex_session import create_line, create_session, task_parameters, update_line
from runtime.codex_visits import append_visit


PIN = '4.0.0@' + 'f' * 40


def assessment(scope='direct', **work):
    return {'assessment': {'scope': scope, 'reason': 'Use the actual scope and outcomes of the fixture task.',
                           'axes': {key: {'reason': 'Assess transfer for ' + key,
                                         'work': work.get(key, ['Deliver the result'] if key == 'N' else [])}
                                    for key in codex_plan.AXES}},
            'routes': [{'actor': 'Main', 'context': 'main-thread', 'work': 'Complete the actual result'}],
            'collaboration_reason': 'Native sources answer this fixture unless a scope is assigned.'}


class GovernedExecutionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def task(self, head='', *, pin=PIN):
        self.root = self.folder / 'run'
        request = self.folder / 'input.txt'
        request.write_text(f'DIGR{head}：Resolve the assigned task.', encoding='utf-8')
        create_session(self.root, request=request, p_run=pin, visits_path=self.folder / 'visits.jsonl')
        return self.root

    def work(self, filename, body=None):
        path = self.root / filename
        path.write_text(body or ('Actual work: ' + filename), encoding='utf-8')
        return filename

    def line(self):
        create_line(self.root, 'M01', owner='Main')
        path = self.work('candidate.md')
        update_line(self.root, 'M01', candidate=self.root / path, content_status='CURRENT',
                    responsibility_status='WORKING', next_action='Conclude from the actual record')

    def commission(self):
        meta = json.loads((self.root / 'session.json').read_text(encoding='utf-8'))
        brief = {key: 'Fixture assignment ' + key for key in BRIEF_FIELDS}
        brief['paper_pool_routing'] = {'academic': False, 'reason': 'Nonacademic host-gate fixture',
            'baseline': {'environment': ['fixture'], 'routes': ['normal CLI'], 'access': [], 'search': [], 'research': []}}
        proposal = propose_foundation(self.root, {'brief': brief}, reason='Use the actual fixture commission')
        adopt_commission(self.root, {'revision': proposal['revision'], 'commission_source': meta['request_origin'],
            'commission_sha256': meta['request_sha256'], 'commission_scope_quote': 'Resolve the assigned task.',
            'explicit_execution_commission': True, 'no_new_user_choice': True, 'reason': 'The assignment is ready'})

    def record(self, kind, identity, actor='Main', **extras):
        data = {'line': 'M01', 'kind': kind, 'id': identity, 'actor': actor,
                'evidence': self.work(identity + '.md'), 'result': 'A measured result for ' + identity,
                'effect': 'Adopt the resulting scope for ' + identity}
        return governance.operate(self.root, 'record', {**data, **extras})

    def seal(self):
        name = self.work('reply.json', json.dumps({'schema_version': 4, 'result': 'The requested result.', 'artifacts': []}))
        return seal_return(self.root, self.root / name)

    def test_versioned_references_and_soft_chat_time(self):
        profiles = [classify_invocation('DIGR(Default)：研究', p_run=version + '@' + 'a' * 40)
                    for version in ('2.4.2', '3.2.0', '4.0.0')]
        refs = [p['depth_preferences']['preference_baseline'] for p in profiles]
        self.assertEqual([p['D'] for p in refs], [3, 0, 3])
        self.assertEqual([p['F'] for p in refs], [3, 0, 3])
        for header in ('target=30min', 'T=30min', 'S(t=15min,b=0)', 'min=10min,target=40min'):
            with self.subTest(header=header):
                self.assertEqual(classify_invocation(f'DIGR(L=1.4,{header})：任务', p_run=PIN)['classification'], 'INVALID')
        hard = classify_invocation('DIGR(L=1.4,min=30min,S(t=10min,b=1))：任务', p_run=PIN)
        self.assertEqual(hard['classification'], 'EXECUTING')
        self.assertEqual(hard['depth_preferences']['time_default'], 'HARD_MINIMA_ONLY')

    def test_research_plan_is_required_and_scales_beyond_one(self):
        self.task('(N=8,F=5)')
        with self.assertRaisesRegex(ValueError, 'Calibrate'):
            create_line(self.root, 'M01', owner='Main')
        with self.assertRaisesRegex(ValueError, 'research needs substantive D'):
            governance.configure(self.root, assessment('research', F=['Applicable public systems']))
        proposed = assessment('research', R=['A rival explanation changes the conclusion'],
                              D=['Competing allocation policy'], V=['Study closed-loop control'],
                              S=['Trace runtime guarantees'], F=['Compare deployed open systems'])
        state = governance.configure(self.root, proposed)
        targets = state['plan']['parameters']
        self.assertEqual((targets['N'], targets['F'], targets['D'], targets['V'], targets['S']['n']), (8, 5, 3, 3, 3))
        self.assertEqual(create_line(self.root, 'M01')['parameters']['D'], 3)
        self.assertEqual(task_parameters(self.root)['parameters']['F'], 5)
        self.assertEqual(governance.configure(self.root, proposed)['revision'], 1)

    def test_workers_need_actual_distinct_returns_and_main_use(self):
        self.task('(N=0,R=0,D=1,V=1,F=0)')
        governance.configure(self.root, assessment(D=['Replace the original route'], V=['Explore remote execution']))
        self.line()
        dispatch = {'line': 'M01', 'kind': 'D', 'id': 'alternative', 'actor': 'challenger',
                    'context': 'challenge-thread', 'formation': 'independent', 'dispatch_ref': 'host-dispatch-01',
                    'question': 'Can the replacement preserve the work?' }
        with self.assertRaisesRegex(ValueError, 'independent context'):
            governance.operate(self.root, 'dispatch', {**dispatch, 'context': 'main-thread'})
        governance.operate(self.root, 'dispatch', dispatch)
        governance.operate(self.root, 'dispatch', {**dispatch, 'kind': 'V', 'id': 'remote',
                           'actor': 'field', 'context': 'isolated-field', 'dispatch_ref': 'host-dispatch-02'})
        self.record('D', 'alternative', actor='challenger')
        self.record('V', 'remote', actor='field')
        self.assertEqual(governance.status(self.root)['unit_count']['M01']['D'], 0)
        use = {'line': 'M01', 'kind': 'V', 'id': 'remote', 'actor': 'Main',
               'evidence': self.work('adoption.md'), 'effect': 'Use the state recovery mechanism'}
        with self.assertRaisesRegex(ValueError, 'second observation'):
            governance.operate(self.root, 'apply', use)
        self.record('V', 'remote', actor='field', evidence=self.work('new-domain-result.md'),
                    result='Reentered the field after the new candidate became available')
        governance.operate(self.root, 'apply', use)
        governance.operate(self.root, 'apply', {**use, 'kind': 'D', 'id': 'alternative'})
        counted = governance.status(self.root)['unit_count']['M01']
        self.assertEqual((counted['D'], counted['V']), (1, 1))

    def test_formal_chat_body_waits_for_work_and_connected_host(self):
        self.task('(L=1.4,N=1,F=0)')
        governance.configure(self.root, assessment())
        self.commission()
        self.line()
        self.seal()
        with self.assertRaisesRegex(ValueError, 'N 0/1'):
            response_body(self.root)
        with self.assertRaisesRegex(ValueError, 'Bind'):
            codex_chat.control(self.root, session_id='actual-chat')
        codex_chat.bind(self.root, session_id='actual-chat', max_continuations=2)
        held = codex_chat.control(self.root, session_id='actual-chat', action='finalize')
        self.assertEqual(held['decision'], 'CONTINUE')
        self.assertNotIn('body', held)
        feedback = codex_chat.feedback(self.root, {'hook_event_name': 'Stop', 'session_id': 'actual-chat', 'turn_id': 'turn-1'})
        self.assertEqual(feedback['decision'], 'block')
        self.record('N', 'task-advance')
        sealed = self.work('final.json', json.dumps({'schema_version': 4, 'result': 'The current result.', 'artifacts': []}))
        seal_return(self.root, self.root / sealed)
        close = return_status(self.root)
        self.assertTrue(close['can_close'], close['cannot_close'])
        command = [sys.executable, '-B', 'tests/legacy_chat_cli.py', 'mcp', '--root', str(self.root),
                   '--session-id', 'actual-chat']
        requests = [dict(jsonrpc='2.0', id=1, method='initialize', params={'protocolVersion': '2025-11-25'}),
                    dict(jsonrpc='2.0', method='notifications/initialized'),
                    dict(jsonrpc='2.0', id=2, method='tools/call', params={'name': 'digr_finalize'})]
        child = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], check=True, timeout=15,
                               text=True, encoding='utf-8', capture_output=True,
                               input='\n'.join(map(json.dumps, requests)) + '\n')
        initialized, returned = map(json.loads, child.stdout.splitlines())
        self.assertEqual(initialized['result']['protocolVersion'], '2025-11-25')
        result = returned['result']['structuredContent']
        self.assertEqual(result['decision'], 'FINAL')
        self.assertIn('The current result.', result['body'])
        self.assertEqual(codex_chat.control(self.root, session_id='actual-chat', action='finalize'), result)

    def test_frozen_32_body_exposes_old_seal_before_known_work_closes(self):
        self.task(pin='3.2.0@' + 'f' * 40)
        create_line(self.root, 'M01', owner='Main')
        update_line(self.root, 'M01', candidate=self.root / self.work('baseline.md'),
                    content_status='IN_PROGRESS', responsibility_status='WORKING',
                    next_action='Compare the other explanation', unhandled=['Missing comparison'])
        row = self.seal()
        self.assertFalse(row['can_close'])
        self.assertIn('The requested result.', response_body(self.root))

    def test_f_counts_distinct_projects_and_source_rework_can_continue(self):
        self.task('(F=2,S(n=1,r=2))')
        governance.configure(self.root, assessment(F=['Compare durable state in two projects'], S=['What survives a restart?']))
        self.record('F', 'first', project='org/example', mechanism='Observed replay identity', adoption='Used in the integration')
        with self.assertRaisesRegex(ValueError, 'distinct public projects'):
            self.record('F', 'alias', project='https://github.com/ORG/Example.git/',
                        mechanism='Observed replay identity', adoption='Used in the integration')
        with self.assertRaisesRegex(ValueError, 'earlier source'):
            self.record('S.r', 'too-early', source_id='source')
        self.record('S.n', 'source')
        self.record('S.r', 'rework1', source_id='source')
        self.record('S.r', 'rework2', source_id='source')
        self.assertEqual(governance.status(self.root)['unit_count']['M01']['S.r'], 2)

    def test_new_user_input_keeps_old_records_and_requires_current_plan(self):
        self.task('(F=1)')
        governance.configure(self.root, assessment(F=['Survey real upstream use']))
        self.record('N', 'initial')
        revision = self.work('revision.txt', 'DIGR(F=4)：Use the revised requirements.')
        pending = ingest_message(self.root, source=self.root / revision, source_ref='new-actual-source', route_pin=PIN)
        handle_message(self.root, message_id=pending['message_id'], action='continue', reason='New actual F requirement')
        self.assertIsNone(governance.current(self.root))
        plan = {**assessment(F=['Trace four distinct maintainers\' implementations']),
                'revision_reason': 'User increased the source work', 'revision_evidence': revision}
        new = governance.configure(self.root, plan)
        self.assertEqual(new['plan']['parameters']['F'], 4)
        self.assertEqual(new['units'], {})
        self.assertTrue((self.root / 'governance/revision-1.json').is_file())

    def test_no_council_scope_or_opt_out_blocks_before_preparation(self):
        self.task('(0,Claude)')
        job = {'id': 'opening', 'layer': 'COUNCIL', 'coordinator': 'worker', 'context': 'second-thread',
               'dispatch_ref': 'actual-dispatch', 'scope': 'Challenge the initial idea'}
        with self.assertRaisesRegex(ValueError, 'External council members are disabled'):
            governance.configure(self.root, {**assessment(), 'collaborations': [job]})
        governance.configure(self.root, assessment())
        with self.assertRaisesRegex(ValueError, 'External council members are disabled'):
            codex_council.create_council(self.root, council_id='opening', native_actors=['native'], enable_claude=True)

    def test_l4_court_rejects_same_context_even_with_source_bound_c1(self):
        self.task('(C=1)')
        governance.configure(self.root, assessment())
        candidate = self.work('planned-return.json', json.dumps({'schema_version': 4, 'result': 'Study outcome', 'artifacts': []}))
        with self.assertRaisesRegex(ValueError, 'separate questioner and judge'):
            codex_review.operate(self.root, 'open', {'return_input': candidate,
                'formation': 'same-context', 'actors': {'producer': 'Main', 'questioner': 'Main', 'judge': 'Main'}})

    def test_hard_chat_clock_requires_closed_work_intervals(self):
        self.task('(L=1.4,T=5s,B=1,F=0)')
        metadata = json.loads((self.root / 'session.json').read_text(encoding='utf-8'))
        governance.configure(self.root, assessment())
        self.assertTrue(any('hard T' in issue and 'observed 0s' in issue
                            for issue in governance.status(self.root)['closure_issues']))
        clock = metadata['visit_clock']
        path = Path(clock['path'])
        with patch('runtime.codex_visits.time.time_ns', side_effect=[1_000_000_000, 10_000_000_000,
                                                                    11_000_000_000, 17_000_000_000]):
            for category in ('META', 'WORK'):
                for event in ('BEGIN', 'END'):
                    append_visit(path, run_id=clock['run_id'], actor_id='actual-clock-fixture', event=event,
                                 category=category, work='Constructed independent clock evidence')
                    if category == 'META' and event == 'END':
                        self.assertTrue(any('observed 0s' in issue
                                            for issue in governance.status(self.root)['closure_issues']))
        self.assertFalse(any('hard T' in issue for issue in governance.status(self.root)['closure_issues']))

    @contextmanager
    def mcp_http(self):
        token = 's' * 32
        token_file = self.root / self.work('local-token.txt', token)
        command = [sys.executable, '-B', 'tests/legacy_chat_cli.py', 'mcp', '--root', str(self.root),
                   '--session-id', 'actual-chat', '--port', '0', '--token-file', str(token_file)]
        with subprocess.Popen(command, cwd=Path(__file__).resolve().parents[1], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding='utf-8') as child:
            try:
                announced = child.stderr.readline().strip()
                self.assertTrue(announced.startswith('DIGR Chat gate http://127.0.0.1:'), announced)
                yield announced.removeprefix('DIGR Chat gate '), token
            finally:
                child.terminate()
                child.wait(timeout=5)

    def test_mcp_http_is_task_bound_and_does_not_publish_a_partial_result(self):
        self.task('(L=1.4,F=0)')
        governance.configure(self.root, assessment())
        codex_chat.bind(self.root, session_id='actual-chat', max_continuations=2)
        payload = json.dumps({'jsonrpc': '2.0', 'id': 7, 'method': 'tools/call',
                              'params': {'name': 'digr_finalize'}}).encode()
        with self.mcp_http() as (url, token):
            headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
            with self.assertRaises(HTTPError) as missing:
                urlopen(Request(url, data=payload, headers=headers), timeout=5)
            self.assertEqual(missing.exception.code, 401)
            missing.exception.close()
            signed = {**headers, 'Authorization': 'Bearer ' + token}
            with urlopen(Request(url, data=payload, headers=signed), timeout=5) as response:
                decision = json.load(response)['result']['structuredContent']
            self.assertEqual(decision['decision'], 'CONTINUE')
            self.assertNotIn('body', decision)
