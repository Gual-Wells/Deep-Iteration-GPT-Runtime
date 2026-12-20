"""Real CLI/kernel transitions on disposable L4 tasks. No external service."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest

from runtime import codex_governance as g, codex_live_host as live, codex_consult as consult
from runtime.codex_profile import classify_invocation
from runtime.codex_return import close_return, return_status, response_body
from runtime.codex_session import create_session
from runtime.codex_lifecycle import ingest_message, handle_message
from runtime.codex_collaboration import SONNET_5_5
import test_codex_governed_generation as old
import test_codex_host_live_regression as hosted

PIN = '6.0.1@' + 'a' * 40
TASK = 'Resolve the assigned task.'


def plan(scope='direct', **kwargs):
    data = old.assessment()
    data['assessment'] = dict(scope=scope, reason='The selected text and target are known.',
                              boundary={'quote': TASK, 'result': 'Corrected text.'},
                              question='Why did A replace B?', alternative='Was stale input accepted?',
                              discriminator='Replay the late result against the current draft.')
    data['assessment'].update(kwargs)
    return data


class Six(unittest.TestCase):
    def setUp(self):
        old.GovernedExecutionTests.setUp(self)
        from unittest.mock import patch
        for change in (patch.object(hosted,'PIN',PIN), patch('runtime.codex_modes._installed_version',return_value=PIN.split('@')[0])):
            change.start()
            self.addCleanup(change.stop)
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

    def begin(self, head='0,N=1,F=0', config=None, body=TASK, name='run'):
        self.root = self.folder / name
        path = self.folder / (name + '.txt')
        path.write_text(f'DIGR({head})：{body}', encoding='utf8')
        create_session(self.root, request=path, p_run=PIN, visits_path=self.folder / (name + '.jsonl'))
        sessions = self.folder / 'journals'
        sessions.mkdir(exist_ok=True)
        self.transcript = sessions / (name + '.jsonl')
        self._append({'type': 'session_meta', 'payload': {'id': name}})
        live.bind(self.root, session_id=name, transcript=self.transcript, sessions=sessions)
        if config is False:
            return
        state = g.configure(self.root, config or plan())
        self.commission()
        self.line()
        return state

    def act(self, action, **fields):
        return g.operate(self.root, action, {'line':'M01','actor':'Main', **fields})

    def test_retired_entry_and_no_invented_clock(self):
        for head in ('L=1.4','L=1.4,L=4','B=1','target=40min,B=1','S(b=1)'):
            self.assertEqual(classify_invocation(f'DIGR({head}): test', p_run=PIN)['classification'], 'INVALID')
        self.assertEqual(classify_invocation('DIGR(L=1.4): x', p_run='5.0.0@'+'b'*40)['classification'], 'EXECUTING')
        for args in (('chat','export'),('profile','instructions','chat-deep')):
            self.assertNotEqual(subprocess.run([sys.executable, '-B','tools/codex.py', *args], capture_output=True).returncode, 0)
        self.assertEqual(self.begin('Max,0')['plan']['parameters']['T'], 0)
        with self.assertRaises(ValueError):
            self.begin('L=1.4', name='retired')

    def test_quotes_are_data_and_an_understated_plan_is_not_silently_accepted(self):
        for i, body in enumerate(('把“研究生”改成“硕士生”。','把“大学生”改成“硕士生”。',
                                  '只需要你比较开源社区项目、强替代和跨领域方法。',
                                  '把三代协议逐条对齐，查清外部回包反复失败的原因，给出下一代设计并落地。')):
            self.begin('Max,0', False, body, 'run'+str(i))
            with self.assertRaisesRegex(ValueError,'boundary'):
                g.configure(self.root, old.assessment())
            if i < 2:
                spec = plan(boundary={'quote':body, 'result':'硕士生'})
            else:
                spec = plan('research', profile='diagnosis')
            chosen = g.configure(self.root, spec)['plan']
            self.assertEqual(chosen['parameters']['N'], 1 if i<2 else 24)
            self.assertEqual(chosen['challenge'], i>=2)
            if i>=2:
                self.assertGreater(chosen['parameters']['D'],chosen['parameters']['V'])
                self.assertEqual(chosen['opening'],'independent')

    def test_current_inputs_and_preset_survive_followup(self):
        self.begin('Default,0', False)
        for i, msg in enumerate(('保留原件。','DIGR(Max,0)：重新考虑。','只改标题。'), 1):
            path = self.folder / f'input{i}'
            path.write_text(msg, encoding='utf8')
            ingest_message(self.root,source=path,source_ref='user'+str(i), route_pin=PIN if i==2 else None)
            handle_message(self.root,message_id=i,action='continue',reason='Receive new instruction')
        preview = g.preview(self.root)
        self.assertEqual(preview['preset'], 'Max')
        self.assertEqual([m['id'] for m in preview['inputs']], [0,1,2,3])
        spec=plan(boundary={'quote':'只改标题。','result':'New title'})
        self.assertEqual(g.configure(self.root,spec)['plan']['parameters']['N'], 1)

    def test_revise_source_selection_and_keep_both_time_intentions(self):
        self.assertEqual(classify_invocation('DIGR(source=off,S(n=1)): x', p_run=PIN)['classification'], 'INVALID')
        self.begin('0,S(n=2),target=45min,min=30min', False)
        for i, msg in enumerate(('DIGR(0,source=off)：看现有内容。','补一段。','DIGR(0,source=auto)：重新核查。'), 1):
            path = self.folder / f'change{i}'
            path.write_text(msg, encoding='utf8')
            ingest_message(self.root,source=path,source_ref='steer'+str(i), route_pin=PIN if i!=2 else None)
            handle_message(self.root,message_id=i,action='continue',reason='Receive correction')
            from runtime.codex_session import _current_requirements, _session
            self.assertEqual(_current_requirements(self.root, _session(self.root)[1])['S']['n'], 2 if i==3 else 0)
        spec=plan(boundary={'quote':'重新核查。','result':'Checked text'})
        setup=g.configure(self.root,spec)['plan']
        self.assertEqual(setup['soft_target'], '45min')
        self.assertEqual((setup['parameters']['B'],setup['parameters']['T']), (1,'30min'))
        self.assertEqual(setup['parameters']['S']['n'],2)

    def test_open_research_demands_real_challenge_and_an_applied_decision(self):
        spec=plan('research', profile='diagnosis', axes={'S':{'work':['trace','source'],
                       'priorities':{'trace':'lead','source':'scout'}}})
        state=self.begin('Max,0', spec)
        targets=state['plan']['source_targets']
        self.assertGreater(targets['trace']['n'], targets['source']['n'])
        self._candidate()
        choice=dict(finding='Old request arrived after the edit', challenge='No clock change',
                    effect='Bind submission to the selected revision')
        with self.assertRaisesRegex(ValueError,'independent'):
            self.act('decide', **choice)
        ticket=g.status(self.root)['line_tokens']
        header = g.brief(self.root, dict(line='M01', id='rival', dispatch_ref='ref',
                            kind='D', actor='worker', question='Can the old write arrive later?'))
        self.assertNotIn('Was stale input accepted?', header['message'])
        self.assertFalse(header['dispatched'])
        worker=('ref','D','worker','separate','M01:D:rival')
        self._worker(*worker)
        self.act('dispatch',kind='D',id='rival',actor='worker',context='separate',
                 formation='independent', dispatch_ref='ref',question='Test another schedule.')
        self.assertEqual(ticket,g.status(self.root)['line_tokens'])
        self._worker(*worker,result='Late write survives transport retries.')
        self.act('record',kind='D',id='rival',actor='worker',result='Late write survives transport retries.')
        self.assertEqual(ticket,g.status(self.root)['line_tokens'])
        self.act('apply',kind='D',id='rival',evidence=self.work('proof.md'),effect='Apply the schedule.')
        self.act('decide', **choice)
        self.assertNotEqual(g.status(self.root)['line_tokens'],ticket)
        self.assertTrue(any('decision changed' in x for x in g.status(self.root)['closure_issues']))
        sealed=self.seal()
        self.assertFalse(sealed['can_close'])
        self._drain()
        self.assertEqual(g.status(self.root)['closure_issues'],[])
        self.assertEqual(close_return(self.root, reason='Deliver current draft')['receipt'],sealed['receipt'])

    def test_tentative_observation_does_not_invalidate_a_candidate(self):
        self.begin('0')
        self._candidate()
        ticket=g.status(self.root)['line_tokens']
        self.act('start',kind='N',id='font',question='Read the appendix font')
        self.assertEqual(ticket,g.status(self.root)['line_tokens'])
        self.assertFalse(g.status(self.root)['closure_issues'])
        self.act('start',kind='N',id='proof',question='Check the actual proof',required=True)
        self.assertTrue(g.status(self.root)['closure_issues'])

    def test_draft_receipt_survives_public_exploration_but_needs_actual_publication(self):
        self.begin('0')
        sealed = self.seal()
        self._drain()
        self.act('start',kind='N',id='angle',question='Check a peripheral possibility')
        status=return_status(self.root)
        self.assertEqual(status['current_receipt'], 'READY_UNCLOSED')
        self.assertFalse(status['can_close'])
        self._drain()
        self.assertEqual(close_return(self.root,reason='Delivered')['receipt'],sealed['receipt'])

    def test_explicit_counts_and_failed_project(self):
        self.begin('0,F=1,N=1,S(n=1,r=0)', plan(axes={'S':{'work':['repository']}}))
        self._candidate()
        self.assertGreaterEqual(len(g.status(self.root)['closure_issues']),3)
        self.record('F','abandoned',project='team/prototype',mechanism='Bounded queue',case='failure',
                    outcome='Producer can starve',case_evidence=self.work('withdrawal.md'))
        self.record('S.n','analysis',face='repository')
        self.record('N','changed')
        self.seal()
        self._drain()
        self.assertTrue(return_status(self.root)['can_close'])

    def test_observer_can_explain_only_with_the_public_event(self):
        self.begin('0')
        self._drain()
        self.act('start',kind='N',id='proof',question='核对两份回执的写入时间。')
        e = live.observe_main(self.root)['events'][-1]
        key = e['operation_id']
        caption={'basis':e['basis'],'quote':'两份回执','summary':'正在查清旧稿为何会覆盖新决定。'}
        offer=live.next_batch(self.root,captions={key:caption})['offer']
        self.assertIn(caption['summary'], offer['message'])
        self.assertIn(caption['quote'], offer['message'])
        self.assertEqual(live.next_batch(self.root)['offer'],offer)
        self._publish(offer)
        self.act('start',kind='N',id='other',question='核对两份回执的签名。')
        key=live.observe_main(self.root)['events'][-1]['operation_id']
        self.assertNotIn(caption['summary'],live.next_batch(self.root,captions={key:caption})['offer']['message'])

    def test_editor_receives_only_selected_text(self):
        self.begin('0,Claude',False)
        self._worker('ed','coordinator','coord','isolated','words')
        data=plan()
        data['collaborations']=[dict(id='words',layer='CONTENT',purpose='editor',model=SONNET_5_5,
            coordinator='coord',context='isolated',dispatch_ref='ed',scope='Improve expression')]
        g.configure(self.root,data)
        self.commission()
        self.line()
        draft='Only this public text, no extra history.'
        self._candidate(draft)
        file=self.root/'candidate-M01.md'
        args=dict(input_path=file, model=SONNET_5_5, guidance=True, exchange_id='words')
        with self.assertRaisesRegex(ValueError,'standalone'):
            consult.prepare_request(self.root, **args, materials=[self.root/'REQUEST.txt'])
        consult.prepare_request(self.root, **args)
        _, attempt, request=consult._load(self.root,'words')
        self.assertEqual(request['messages'][1],dict(role='user',content=draft))
        self.assertNotIn(TASK, str(request))
        self.assertNotIn('6.2',str(request))
        self.assertEqual(attempt['editor_draft']['sha256'],sha256(draft.encode()).hexdigest())
        from runtime.codex_presentation import check
        self._candidate('Changed conclusion')
        with self.assertRaisesRegex(ValueError,'superseded'):
            check(self.root,g.current(self.root),{'purpose':'editor'},attempt)
