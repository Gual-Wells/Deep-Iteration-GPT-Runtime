"""6.1 active host paths, using isolated local storage and no paid endpoint."""
import unittest
from unittest.mock import patch

import test_codex_six as six
from runtime import codex_governance as g
from runtime.codex_collaboration import SONNET_5_5, require_claude_permission, require_council_permission
from runtime.codex_lifecycle import load_lifecycle, ingest_message, handle_message
from runtime.codex_court import required
from runtime.codex_session import task_parameters, task_delivery_policy
from runtime.codex_profile import classify_invocation

PIN = six.hosted.PIN
TASK = six.TASK


class AutonomousPlan(unittest.TestCase):
    begin = six.Six.begin
    act = six.Six.act
    _append = six.Six._append
    _worker = six.Six._worker
    work = six.Six.work
    line = six.Six.line
    commission = six.Six.commission
    _candidate = six.Six._candidate
    _drain = six.Six._drain
    _publish = six.Six._publish
    _visible = six.Six._visible

    def setUp(self):
        six.old.GovernedExecutionTests.setUp(self)
        pin = patch.object(six, 'PIN', PIN)
        pin.start()
        self.addCleanup(pin.stop)

    def setup_plan(self, config, head='Default', name='run'):
        self.begin(head,False,name=name)
        return g.configure(self.root, config)

    def test_only_execution_delegates_and_respects_explicit_zero(self):
        for text in ('DIGR/help','DIGR：','普通讨论','DIGR(L=1.4)：task'):
            self.assertFalse(classify_invocation(text,p_run=PIN).get('native_delegation_requested'))
        self.assertTrue(classify_invocation('DIGR：task',p_run=PIN)['native_delegation_requested'])
        self.assertFalse(classify_invocation('DIGR：task',p_run='6.0.1@'+'a'*40).get('native_delegation_requested'))
        p=self.setup_plan(six.plan('research'), '0,D=0,V=0,C=0,U=0,F=0,source=off')['plan']
        self.assertEqual([p['parameters'][k] for k in 'DVCUF'],[0]*5)
        self.assertTrue(p['authorization']['collaboration']['council_disabled'])
        self.assertEqual(p['opening'],'local-counterexample')
        self.assertFalse(p['source_faces'])

    def test_real_regression_pattern_without_host_dispatch_cannot_close(self):
        cfg=six.plan('research',profile='diagnosis',profiles=['discovery'])
        cfg['independence_limit']=dict(source='host',reason='No worker currently available.')
        state=self.setup_plan(cfg,'0')
        p=state['plan']
        self.assertEqual([p['parameters'][k] for k in 'DVCU'],[5,5,1,1])
        self.assertTrue(required(self.root))
        self.assertEqual(task_parameters(self.root)['parameters']['C'],1)
        self.assertEqual(load_lifecycle(self.root)['u0_parameter_source']['value'],1)
        self.assertEqual(p['opening'],'independent')
        self.assertEqual(p['minima'],{'S':{}})
        self.assertTrue({'D','V'} <= set(p['duties']))
        with self.assertRaisesRegex(ValueError,'independent'):
            self.act('decide',finding='One outcome',challenge='My own claim',effect='Retain it')
        issues=g.status(self.root)['closure_issues']
        self.assertTrue(all(any(k+' 0/1' in issue for issue in issues) for k in 'DV'))
        self.assertEqual(g.configure(self.root,cfg)['revision'],1)
        with self.assertRaisesRegex(ValueError,'intent review'):
            self.commission()

    def test_host_reason_cannot_switch_off_both_research_roles(self):
        cfg=six.plan('research',axes={k:dict(priority='off',reason='No explicit request for workers') for k in 'DV'})
        cfg['independence_limit']=dict(source='host',reason='No workers')
        with self.assertRaisesRegex(ValueError,'omission'):
            self.setup_plan(cfg)

    def test_separate_worker_obligations(self):
        p=self.setup_plan(six.plan('research'), '0,N=0,R=0,S(n=0),F=0,C=0,U=0')['plan']
        self.commission()
        self.line()
        self.assertEqual(p['duties'],['D','V'])
        for k in ('D','V'):
            actor='worker'+k
            ref='d'+k
            work='M01:'+k+':test'
            worker=(ref,k,actor,'independent'+k,work)
            self._worker(*worker)
            self.act('dispatch',kind=k,id='test',actor=actor,context=worker[3],
                     formation='independent',dispatch_ref=ref,question='Check '+k)
            result='Observed a different outcome for '+k
            self._worker(*worker,result=result)
            self.act('record',kind=k,id='test',actor=actor,result=result)
            self.act('apply',kind=k,id='test',effect='Use '+k,evidence=self.work(k+'.md'))
            if k=='D':
                self.assertTrue(any('V 0/1' in x for x in g.status(self.root)['closure_issues']))
        self.act('decide',finding='A revised basis',challenge='Account for the two alternatives',effect='Retest')
        self._candidate()
        self.assertEqual(g.status(self.root)['closure_issues'],[])

    def test_clocks_sources_candidates_and_user_precedence(self):
        cfg=six.plan('focused',parameters=dict(N=5,R=2,D=4,V=2,F=4,S=dict(n=2,r=1,b=1),B=1,M=2,L=4),
                     timing=dict(work=180,source=90,reason='Observed cost of the two replays'))
        cfg['routes'].append(dict(actor='other',context='other',work='A second full answer'))
        p=self.setup_plan(cfg)['plan']
        self.assertEqual(p['parameters']['T'],270)
        self.assertEqual(p['parameters']['S'],dict(n=2,r=1,b=1,t=90))
        self.assertEqual(p['parameters']['M'],2)
        self.assertEqual(p['origins']['D'],'Main')
        self.assertFalse(p['explicit'])
        with self.assertRaisesRegex(ValueError,'conflicts'):
            self.setup_plan(cfg,'D=0',name='locked')
        with self.assertRaisesRegex(ValueError,'conflicts'):
            self.setup_plan(cfg,'S(n=3)',name='locked-source')

    def test_plan_selects_content_without_arming_council_or_faking_user_text(self):
        self.begin('0',False)
        self._worker('ed','coordinator','coord','isolated','words')
        cfg=six.plan()
        cfg['collaborations']=[dict(id='words',layer='CONTENT',purpose='editor',model=SONNET_5_5,
             coordinator='coord',context='isolated',dispatch_ref='ed',scope='Improve public prose')]
        g.configure(self.root,cfg)
        actual=load_lifecycle(self.root)
        self.assertEqual(actual['claude_policy']['content_model_ceilings_usd'], {'Claude':1.25})
        with self.assertRaises(ValueError):
            require_council_permission(actual)
        require_claude_permission(PIN,SONNET_5_5,actual,participation_role='consult_guidance')
        self.assertFalse(load_lifecycle(self.root,projected=False)['claude_policy']['content_model_ceilings_usd'])
        self.commission()
        self.line()
        self._candidate('A public draft.')
        six.consult.prepare_request(self.root,input_path=self.root/'candidate-M01.md',
                                    model=SONNET_5_5,guidance=True,exchange_id='words')
        path=self.folder/'amend.txt'
        path.write_text('Update the results.',encoding='utf8')
        ingest_message(self.root,source=path,source_ref='steer')
        handle_message(self.root,message_id=1,action='continue',reason='Apply change')
        self.assertIsNone(g.current(self.root))
        with self.assertRaises(ValueError):
            require_claude_permission(PIN,SONNET_5_5,load_lifecycle(self.root),participation_role='consult_guidance')

    def test_model_zero_and_council_zero_are_distinct_and_binding(self):
        with self.assertRaises(ValueError):
            self.setup_plan(dict(six.plan(),council=True), '0')
        with self.assertRaises(ValueError):
            self.setup_plan(dict(six.plan(),content_model_ceilings_usd={'Claude':0.6}),'Claude=0','denied')
        p=self.setup_plan(dict(six.plan(),content_model_ceilings_usd={'Grok':2.00}),'0','cap')['plan']
        self.assertEqual(p['authorization']['collaboration']['content_model_ceilings_usd']['Grok'],2.0)
        self.assertEqual(p['authorization']['model_origins']['Grok'],'Main')
        p=self.setup_plan(dict(six.plan(),content_model_ceilings_usd={'Gemini':0.3}), '0,Claude=2.41','ok')['plan']
        self.assertEqual(p['authorization']['collaboration']['content_model_ceilings_usd'],{'Claude':2.41,'Gemini':0.3})

    def test_preview_never_commits_or_arms_and_auto_clocks_have_real_effect(self):
        self.begin('B=1,S(b=1)',False)
        cfg=six.plan('research',timing={'work':180,'source':60,'reason':'Timed prior run'})
        cfg['content_model_ceilings_usd']={'Claude':2.40}
        draft=g.configure(self.root,cfg,preview_only=True)
        self.assertFalse(draft['committed'])
        self.assertIsNone(g.current(self.root))
        self.assertNotIn('Claude',load_lifecycle(self.root)['claude_policy']['content_model_ceilings_usd'])
        p=g.configure(self.root,cfg)['plan']
        self.assertEqual(p['parameters']['B'],1)
        self.assertEqual(p['origins']['T'],'Main')
        self.assertEqual(p['origins']['B'],'user')
        self.assertEqual(p['parameters']['S']['t'],60)
        self.assertTrue(any('hard T needs' in x for x in g.status(self.root)['closure_issues']))

    def test_delivery_source_is_current_plan_and_honors_x0(self):
        registry={'targets':{'gmail':dict(channel='gmail',account='owner@example.org',recipient='owner@example.org',
                      transport='native-connector',target_kind='self_mailbox')}}
        with patch('runtime.codex_session.read_delivery_registry',return_value=(registry,{})) as fetch:
            cfg=six.plan(delivery_need='Deliver the final file to the registered owner.')
            state=self.setup_plan(cfg)
            self.assertEqual(state['plan']['origins']['X'],'Main')
            self.assertEqual(task_parameters(self.root)['parameters']['X'],1)
            self.assertEqual(task_delivery_policy(self.root)['target_kind'],'self_mailbox')
            self.assertEqual(load_lifecycle(self.root,projected=False)['delivery_policy']['mode'],'local')
            self.assertEqual(g.configure(self.root,cfg)['revision'],1)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(self.setup_plan(cfg,'X=0','local')['plan']['parameters']['X'],0)
            self.assertEqual(fetch.call_count,1)

    def test_self_mailbox_does_not_change_across_a_local_revision(self):
        registry={'targets':{'gmail':dict(channel='gmail',account='owner@example.org',recipient='owner@example.org',
                      transport='native-connector',target_kind='self_mailbox')}}
        cfg=six.plan(delivery_need='Send the actual files to the registered owner.')
        with patch('runtime.codex_session.read_delivery_registry',return_value=(registry,{})) as fetch:
            self.setup_plan(cfg)
            original=task_delivery_policy(self.root)
            change=dict(revision_reason='A change in requested file handling',revision_evidence=self.work('x.md'))
            g.configure(self.root,dict(six.plan(parameters={'X':0}),**change))
            self.assertEqual(task_delivery_policy(self.root)['mode'],'local')
            g.configure(self.root,dict(cfg,**change))
            self.assertEqual(task_delivery_policy(self.root),original)
            self.assertEqual(fetch.call_count,1)

    def test_plan_may_omit_an_inapplicable_role_and_preview_rejects_a_banned_model(self):
        cfg=six.plan('research',parameters={'C':0},omit={'C':dict(quote=TASK,reason='No contested release decision')})
        p=self.setup_plan(cfg,'0,Claude=0')['plan']
        self.assertEqual(p['origins']['C'],'Main')
        self.assertEqual(p['assessment']['C']['reason'],'No contested release decision')
        self.assertFalse(required(self.root))
        cfg['collaborations']=[dict(layer='CONTENT',model=SONNET_5_5)]
        with self.assertRaisesRegex(ValueError,'disabled model'):
            g.configure(self.root,cfg,preview_only=True)
        self.assertEqual(g.current(self.root)['revision'],1)
