"""DIGR 5 host-bound regressions. Synthetic journals only, no provider calls."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from threading import Event
import unittest

import test_codex_governed_generation as old
import test_codex_host_live_regression as hosted
import legacy_chat_runtime as chat
from runtime import codex_governance as g, codex_live_host as live, codex_main as main
from runtime.codex_lifecycle import close_session
from runtime.codex_return import close_return, response_body, return_status, seal_return
from runtime.codex_session import create_session, create_line, update_line
import legacy_chat_mcp as mcp


def read(path):
    return json.loads(path.read_bytes())


class GenerationFive(unittest.TestCase):
    def setUp(self):
        old.GovernedExecutionTests.setUp(self)
        # Emulate the frozen install in this fixture only. Host selection is tested separately.
        self.enterContext(old.patch.object(hosted, 'PIN', '5.0.0@' + 'a' * 40))
        self.enterContext(old.patch('runtime.codex_modes._installed_version', return_value='5.0.0'))
    work = old.GovernedExecutionTests.work
    record = old.GovernedExecutionTests.record
    commission = old.GovernedExecutionTests.commission
    line = hosted.HostLiveRegressionTests.line
    seal = hosted.HostLiveRegressionTests.seal
    _append = hosted.HostLiveRegressionTests._append
    _visible = hosted.HostLiveRegressionTests._visible
    _publish = hosted.HostLiveRegressionTests._publish
    _drain = hosted.HostLiveRegressionTests._drain
    _worker = hosted.HostLiveRegressionTests._worker
    _candidate = hosted.HostLiveRegressionTests._candidate

    def begin(self, head='0,N=1,F=0', request='Resolve the assigned task.', plan=None, name='run'):
        self.root = self.folder / name
        path = self.folder / (name + '.txt')
        path.write_text(f'DIGR({head})：{request}', encoding='utf-8')
        create_session(self.root, request=path, p_run=hosted.PIN, visits_path=self.folder / (name + '.jsonl'))
        if plan is False:
            return
        g.configure(self.root, plan or old.assessment())
        self.commission()
        self.line()
        journals = self.folder / 'journals'
        journals.mkdir(exist_ok=True)
        self.transcript = journals / (name + '.jsonl')
        self._append({'type': 'session_meta', 'payload': {'id': name}})
        live.bind(self.root, session_id=name, transcript=self.transcript, sessions=journals)

    def act(self, action, **changes):
        return g.operate(self.root, action, {'line': 'M01', 'kind': 'N', 'id': 'target', 'actor': 'Main', **changes})

    def test_commission_beats_understated_scope_on_both_hosts(self):
        for mode in ('1.4', '4'):
            self.begin('Max,0,L=' + mode, '独立复核三代协议，比较主线与两个强替代，核查来源，研究社区项目与异质领域，完成更新设计。',
                       False, name='task' + mode)
            self.assertEqual(set(g.preview(self.root)['signals']), set('RDVSF'))
            for scope in ('direct', 'focused'):
                with self.assertRaisesRegex(ValueError, 'opportunities'):
                    g.configure(self.root, old.assessment(scope))
            plan = old.assessment(R=['reevaluate'], D=['replace'], V=['other discipline'], F=['project'], S=['origin'])
            chosen = g.configure(self.root, plan)['plan']['parameters']
            self.assertEqual([chosen[k] for k in 'NRDVF'], [24, 8, 6, 6, 6])
            self.assertEqual(chosen['S'], dict(n=6, r=3, t=0, b=0))
            if mode == '1.4':
                self.assertEqual(chosen['T'], 0)

    def test_hard_overrides_and_limited_edit(self):
        self.begin('Max,0,L=1.4,N=1,R=0,D=0,V=0,F=0,S(n=0,r=0)', '研究社区项目与异质领域，核查来源和强替代。', False)
        chosen = g.configure(self.root, old.assessment())['plan']['parameters']
        self.assertEqual([chosen[k] for k in 'NRDVFT'], [1, 0, 0, 0, 0, 0])
        self.begin('Max,0', '只改“研究社区项目与异质领域”这句话的标点。', False, name='edit')
        self.assertEqual(g.preview(self.root)['scope'], 'direct')

    def test_host_provenance_and_old_decision_cannot_replace_current(self):
        self.begin('0,N=1,D=1,F=0', plan=old.assessment(D=['Test A']))
        meta = read(self.root / 'session.json')
        args = dict(kind='D', actor='challenger', context='/root/challenger', formation='independent',
                    dispatch_ref='worker', question='Is A valid?')
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.act('dispatch', **args)
        header = dict(role='D', work='M01:D:target', task_uuid=meta['task_uuid'], P_run=hosted.PIN, dispatch_ref='worker')
        payload = dict(type='function_call', namespace='collaboration', name='spawn_agent', call_id='fixture',
                       arguments=json.dumps(dict(task_name='challenger', fork_turns='none', message='DIGR-WORK ' +
                                                 json.dumps(header) + '\nTest the alternative.')))
        self._append(dict(type='response_item', payload=payload))
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.act('dispatch', **args)
        self._append(dict(type='response_item', payload=dict(type='function_call_output', call_id='fixture',
                          output=json.dumps({'task_name': '/root/challenger'}))))
        self.act('dispatch', **args)
        before = main.claim(self.root, dict(host='codex', actor='Main', source_ref=meta['request_origin'],
                                            selection_quote='Resolve the assigned task.'))
        result = 'A violates the observed bound. Adopt B.'
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.record('D', 'target', 'challenger', result=result)
        self._append(dict(type='response_item', payload=dict(type='agent_message', author='/root/challenger',
                     recipient='/root', content=[{'type': 'input_text', 'text': result}])))
        self.record('D', 'target', 'challenger', result=result)
        self.act('apply', kind='D', evidence=self.work('e.md'), effect='Use B.')
        self.record('N', 'change', effect='A retired, B selected.')
        now = main.packet(self.root)
        self.assertNotEqual(before['decision_token'], now['decision_token'])
        old_path = self.work('old.md', 'Adopt A.')
        op = {k: before[k] for k in ('actor', 'epoch', 'decision_token')}
        op.update(operation_id='late', decision='Use A.', line_id='M01', candidate=old_path,
                  candidate_sha256=sha256(b'Adopt A.').hexdigest(), next_action='Submit.')
        with self.assertRaisesRegex(ValueError, 'fresh packet'):
            main.apply(self.root, op)
        with self.assertRaisesRegex(ValueError, 'decision_token'):
            update_line(self.root, 'M01', candidate=self.root / old_path, content_status='FINAL',
                        responsibility_status='COMPLETE', next_action='Submit.', decision_token=before['line_tokens']['M01'])
        self._drain()
        self.assertEqual(now['decision_token'], main.packet(self.root)['decision_token'])
        op.update(candidate=self.work('new.md', 'Adopt B.'), decision='Use B.',
                  candidate_sha256=sha256(b'Adopt B.').hexdigest(), decision_token=now['decision_token'])
        self.assertEqual(main.apply(self.root, op)['status'], 'APPLIED')
        with self.assertRaisesRegex(ValueError, 'approve'):
            seal_return(self.root, self.root / self.work('old.json', json.dumps(dict(schema_version=4, result='Adopt A.'))))
        seal_return(self.root, self.root / self.work('new.json', json.dumps(dict(schema_version=4, result='Adopt B.'))))
        self.assertTrue(return_status(self.root)['can_close'])

    def test_presentation_approved_by_main_freezes_exact_text_and_attachments(self):
        self.begin()
        self.record('N', 'decide')
        self._candidate('B only.')
        f = self.work('reply.json', json.dumps(dict(schema_version=4, result='The decision is B.',
                      artifacts=[dict(path=self.work('proof.txt', 'Proof B.'), label='Proof')])))
        path = self.root / f
        prior = g.status(self.root)['line_tokens']['M01']
        self.act('approve', effect='Accept clearer phrasing of B.', return_input=f,
                 sha256=sha256(path.read_bytes()).hexdigest(), decision_token=g.status(self.root)['line_tokens']['M01'])
        self.assertNotEqual(prior, g.status(self.root)['line_tokens']['M01'])
        with self.assertRaisesRegex(ValueError, 'approve'):
            seal_return(self.root, self.root / self.work('omit.json', json.dumps(dict(schema_version=4, result='B only.'))))
        seal_return(self.root, path)
        self.work('proof.txt', 'Modified proof.')
        self.assertEqual(return_status(self.root)['current_receipt'], 'STALE')
        with self.assertRaisesRegex(ValueError, 'approve'):
            seal_return(self.root, path)
        self.work('proof.txt', 'Proof B.')
        self.work(f, json.dumps(dict(schema_version=4, result='A instead.')))
        with self.assertRaisesRegex(ValueError, 'approve'):
            seal_return(self.root, path)

    def test_independent_routes_keep_their_own_decision_tickets(self):
        plan = old.assessment()
        plan['routes'].append(dict(actor='Alternate', context='second', work='Other complete route'))
        self.begin('M=2,N=1,F=0,0', plan=plan)
        create_line(self.root, 'M02', owner='Alternate')
        before = g.status(self.root)['line_tokens']
        self.record('N', 'advance')
        after = g.status(self.root)['line_tokens']
        self.assertNotEqual(before['M01'], after['M01'])
        self.assertEqual(before['M02'], after['M02'])

    def test_partial_batch_rollback_and_start_obligation(self):
        self.begin()
        start = dict(action='start', line='M01', kind='N', id='target', actor='Main', question='Open question')
        with self.assertRaises(ValueError):
            g.operate(self.root, 'batch', {'actions': [start, {**start, 'actor': 'unknown'}]})
        self.assertFalse(g.status(self.root)['open_units'])
        g.operate(self.root, 'batch', {'actions': [start, {**start, 'id': 'related'}]})
        self.record('N', 'related')
        self.seal()
        self._drain()
        self.assertFalse(return_status(self.root)['can_close'])
        self.assertEqual(g.status(self.root)['open_units'][0]['id'], 'target')
        self.act('abandon', effect='Out of scope', evidence=self.work('limit.txt'))
        self.assertIn('decision changed', ' '.join(g.status(self.root)['closure_issues']))
        self.seal()
        self._drain()
        self.assertTrue(return_status(self.root)['can_close'])

    def test_sources_are_per_face_and_retired_sources_lose_credit(self):
        self.begin('0,N=1,F=0,S(n=2,r=1)', plan=old.assessment(S=['Price', 'Output']))
        self.record('N', 'research')
        with self.assertRaisesRegex(ValueError, 'source faces'):
            self.record('S.n', 'unassigned')
        self.record('S.n', 'p1', face='Price')
        self.record('S.n', 'o1', face='Output')
        self.record('S.r', 'pr', source_id='p1')
        self._candidate()
        self.assertIn('Output S.r 0/1', ' '.join(g.status(self.root)['closure_issues']))
        self.record('S.n', 'p2', face='Price')
        self.record('S.n', 'o2', face='Output')
        self.record('S.r', 'or', source_id='o1')
        self._candidate()
        self.assertFalse(g.status(self.root)['closure_issues'])
        self.act('abandon', kind='S.n', id='p1', effect='Source withdrawn', evidence=self.work('withdrawn.md'))
        self.assertEqual(g.status(self.root)['source_faces']['M01']['Price']['S.r'], 0)
        with self.assertRaisesRegex(ValueError, 'live source'):
            self.record('S.r', 'duplicate', source_id='p1')

    def test_project_aliases_and_popularity(self):
        self.begin('0,N=1,F=2', plan=old.assessment(F=['Study adoption']))
        fields = dict(mechanism='Durable queue', adoption='Vendor A runs this queue in production',
                      adoption_evidence=self.work('adoption.txt'))
        with self.assertRaisesRegex(ValueError, 'Popularity'):
            self.record('F', 'stars', project='org/repo', **{**fields, 'adoption': '125 stars'})
        self.record('F', 'p1', project='https://github.com/Org/Repo', **fields)
        for alias in ('Org/Repo.git', 'https://github.com/org/repo/tree/main', 'git@github.com:org/repo.git',
                      'https://api.github.com/repos/Org/Repo/issues', 'github.com/org/repo?ref=main'):
            with self.assertRaisesRegex(ValueError, 'distinct public'):
                self.record('F', 'p2', project=alias, **fields)

    def test_chat_gate_has_one_audience_and_host_work_does_not_spend_research(self):
        self.begin('0,L=1.4,N=1,F=0')
        with self.assertRaisesRegex(ValueError, 'same bound'):
            chat.bind(self.root, session_id='other', max_continuations=2)
        chat.bind(self.root, session_id='run', max_continuations=2)
        event = dict(hook_event_name='Stop', turn_id='one', session_id='run')
        self.assertEqual(chat.feedback(self.root, event)['decision'], 'block')
        self.record('N', 'real')
        sealed = self.seal()
        gate = lambda action: chat.control(self.root, session_id='run', action=action)
        self.assertEqual(gate('finalize')['decision'], 'PUBLISH')
        self.assertIn('PUBLISH', chat.feedback(self.root, {**event, 'turn_id': 'two'})['systemMessage'])
        payload = dict(jsonrpc='2.0', id=1, method='tools/call', params={'name': 'digr_next'})
        message = mcp.reply(payload, gate)['result']['structuredContent']['offer']['message']
        self._visible(message)
        self.assertEqual(gate('sync')['state'], 'HOST_COMMENTARY_VERIFIED')
        self._drain()
        self.assertIn('READY', chat.feedback(self.root, {**event, 'turn_id': 'three'})['systemMessage'])
        self.assertEqual(read(self.root / 'continuity/feedback.json')['remaining'], 1)
        self.assertEqual(gate('status')['decision'], 'READY')
        for fn in (lambda: response_body(self.root), lambda: close_return(self.root, reason='bypass'),
                   lambda: close_session(self.root, reason='bypass', result=sealed['receipt'])):
            with self.assertRaisesRegex(ValueError, 'gate'):
                fn()
        final = gate('finalize')
        self.assertEqual(final['decision'], 'FINAL')
        self.assertEqual(final, gate('finalize'))
        self.assertEqual(final['receipt'], sealed['receipt'])

    def test_single_chat_never_claims_an_independent_worker(self):
        self.begin('0,L=1.4,N=1,F=0,D=1', plan=old.assessment(D=['rival']))
        self.act('dispatch', kind='D', formation='same-context', dispatch_ref='local',
                 context='main-thread', question='Can A fail?')
        self.record('D', 'target')
        self.assertIn('same-context', g.status(self.root)['plan']['roles']['D'])
        chat.bind(self.root, session_id='run', max_continuations=0)
        self.assertEqual(chat.control(self.root, session_id='run')['decision'], 'MAIN_DISPOSITION')
        close_return(self.root, reason='user cancelled', outcome='CANCELLED')
        self.assertEqual(chat.control(self.root, session_id='run')['decision'], 'STOP')
        self.assertEqual(live.next_batch(self.root)['state'], 'STOP')

    def test_observer_resumes_across_slices_and_caption_freezes_before_publish(self):
        self.begin()
        self._drain()
        view = live.observe_main(self.root)
        self.record('N', 'analysis', effect='The current route is B.', result='z' * 1601)
        parts = []
        for _ in range(3):
            view = live.observe_main(self.root, cursor=view['cursor'], limit=1)
            parts.extend(view['events'])
        self.assertEqual(''.join(e['public_summary'] for e in parts), 'The current route is B.\n\n' + 'z' * 1601)
        self.assertEqual([e['offset'] for e in parts], [0, 800, 1600])
        caps = {parts[0]['operation_id']: '主线取得结果'}
        offer = live.next_batch(self.root, captions=caps)['offer']
        self.assertIn('主线取得结果', offer['message'])
        self.assertEqual(live.next_batch(self.root)['offer'], offer)
        self._visible('Wrong text' + offer['message'])
        self.assertEqual(live.sync(self.root)['state'], 'AWAITING_COMMENTARY')
        self._publish(offer)

    def public(self, kind, **extra):
        folder = self.root / 'consult/exchanges/mock'
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / 'public.events.jsonl').open('ab') as stream:
            stream.write((json.dumps(dict(event=kind, at=datetime.now(timezone.utc).isoformat(),
                                          exchange_id='mock', **extra)) + '\n').encode())

    def test_late_offer_keeps_one_cursor_and_accepts_already_sent_original(self):
        self.begin()
        self._drain()
        self.public('public_delta', text='Late body.')
        early = live.next_batch(self.root)['offer']
        self.public('finished', transport_status='RESPONDED', public_status='COMPLETE')
        late = live.next_batch(self.root)['offer']
        self.assertTrue(late['catch_up'])
        self.assertIn('补转', late['message'])
        self.assertEqual(early['delivery_id'], late['delivery_id'])
        observed = self._publish(early)
        self.assertTrue(observed['after_terminal'])
        self.assertEqual(observed['label'], 'ORIGINAL')
        self.assertNotIn('Late body.', ''.join(o['message'] for o in self._drain()))

    def test_dedicated_host_publishes_during_other_work(self):
        self.begin()
        self._drain()
        seen = Event()
        def publish(session_id, delivery_id, message):
            self.assertEqual(session_id, 'run')
            self._visible(message)
            if 'first public bytes' in message:
                seen.set()
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(live.pump, self.root, publish, seconds=6)
            self.public('public_delta', text='first public bytes')
            self.assertTrue(seen.wait(4))
            self.public('finished', transport_status='RESPONDED', public_status='COMPLETE')
            close_return(self.root, reason='fixture complete', outcome='STOPPED')
            self.assertGreaterEqual(job.result(timeout=8)['requested'], 1)

    def test_concurrent_submissions_compare_and_commit_only_once(self):
        self.begin()
        self.record('N', 'advance')
        before = g.status(self.root)['line_tokens']['M01']
        paths = [self.root / self.work('draft' + str(i) + '.txt') for i in range(2)]
        def submit(path):
            try:
                update_line(self.root, 'M01', candidate=path, content_status='FINAL', responsibility_status='COMPLETE',
                            next_action='Submit.', decision_token=before)
                return 'APPLIED'
            except ValueError as error:
                if 'decision_token' not in str(error):
                    raise
                return 'STALE'
        with ThreadPoolExecutor(2) as workers:
            self.assertCountEqual(workers.map(submit, paths), ['APPLIED', 'STALE'])

    def test_sealed_receipt_survives_new_display_only_stage_and_detects_truncation(self):
        from runtime.codex_live import emit_work
        self.begin()
        self.record('N', 'actual')
        self.seal()
        self._drain()
        prefix = self.transcript.read_bytes()
        emit_work(self.root, actor='Main', kind='N', unit='review', stage='START', operation_id='display-1',
                  text='Display the already completed step.')
        after = return_status(self.root)
        self.assertEqual(after['current_receipt'], 'READY_UNCLOSED')
        self.assertFalse(after['can_close'])
        self._drain()
        self.assertTrue(return_status(self.root)['can_close'])
        self.transcript.write_bytes(prefix)
        self.assertFalse(return_status(self.root)['can_close'])

    def test_verified_v_needs_two_different_actual_returns(self):
        self.begin('0,N=1,V=1,F=0', plan=old.assessment(V=['Queueing']))
        facts = ('stream', 'V', 'worker', 'other', 'M01:V:target')
        self._worker(*facts)
        self.act('dispatch', kind='V', actor='worker', context='other', formation='independent',
                 dispatch_ref='stream', question='When can a queue drain?')
        self._worker(*facts, result='Arrival rate')
        self.record('V', 'target', 'worker', result='Arrival rate')
        with self.assertRaisesRegex(ValueError, 'second observation'):
            self.act('apply', kind='V', effect='Adopt', evidence=self.work('apply.txt'))
        with self.assertRaisesRegex(ValueError, 'receipt'):
            self.record('V', 'target', 'worker', result='Service bottleneck', evidence=self.work('next.txt'))
        self._worker(*facts, result='Service bottleneck')
        self.record('V', 'target', 'worker', result='Service bottleneck', evidence=self.work('next.txt'))
        self.act('apply', kind='V', effect='Change the flush policy', evidence='apply.txt')
        self.assertEqual(g.status(self.root)['unit_count']['M01']['V'], 1)
