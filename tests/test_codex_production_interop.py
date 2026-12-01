"""Exercise actual Consult send, budget and return transitions through localhost."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_codex_council as fixture
from runtime import codex_collaboration as collaboration, codex_wallet as wallet
from runtime import codex_consult as consult, codex_consult_budget as budget, codex_production as production
from runtime.codex_lifecycle import handle_message, ingest_message
from runtime.codex_return import return_status
from runtime.codex_session import create_session


class ProductionInteropTests(unittest.TestCase):
    setUp = fixture.CouncilRuntimeTests.setUp
    stop_server = fixture.CouncilRuntimeTests.stop_server
    file = fixture.CouncilRuntimeTests.file
    facts = fixture.CouncilRuntimeTests.facts

    def task(self, name, *, allow):
        request = self.file(name + '-user.txt', 'DIGR:: Prepare the same synthetic product.')
        root = self.folder / name
        create_session(root, request=request, p_run='1.1.0@' + 'f' * 40)
        return root

    def send(self, exchange, model=consult.DEFAULT_MODEL, **facts):
        decision = self.file(exchange + '-split-decision.json', json.dumps({
            'decision': 'Use actual sources and leave engineering with the native fixture.',
            'local_work': [{'task': 'Compose the request', 'result': 'Complete local fixture content.'}],
            'claude_value': 'Read and answer the bound content request.',
            'context_decision': 'Keep the shared assignment and the required candidate texts.',
        }))
        bound = self.folder / (exchange + '-split-plan.json')
        consult.bind_split_decision(self.root, exchange, input_path=decision, output=bound)
        return consult.call_once(self.root, exchange, facts={**self.facts(), 'model': model, **facts}, ceiling_usd=.2,
                                 split_path=bound, config_path=self.config)

    def test_second_layer_preview_and_send_for_gemini_and_grok_without_claude(self):
        pin = '2.4.0@' + 'a' * 40
        self.root = self.folder / 'two-models'
        request = self.file('two-models.txt', 'DIGR(Gemini,Grok=2.41): Draft two complete candidates.')
        session = create_session(self.root, request=request, p_run=pin)
        scope = self.file('same-scope.md', 'Produce an answer to the same synthetic assignment.')
        production.start(self.root, 'work', scope_path=scope, actor='native-actual',
                         dispatch_ref='synthetic-host-dispatch')
        models = {'Gemini': collaboration.GEMINI_HYDROGEN, 'Grok': collaboration.GROK_4_7}
        jobs = []
        for name, model in models.items():
            consult.prepare_request(self.root, input_path=self.redeliberation, model=model, production_id='work',
                                    max_tokens=100, exchange_id=name)
            facts = {**self.facts(), 'model': model}
            jobs += [{'exchange_id': name, 'facts': facts, 'ceiling_usd': .2},
                     {'planned_production': {'production_id': 'work', 'stage': 'arbitration', 'model': model,
                                             'max_tokens': 100, 'purpose': 'Compare the two complete candidates.'},
                      'facts': facts, 'ceiling_usd': .2}]
        view = budget.preview(self.root, jobs=jobs, task_ceiling_usd=4, scope='Price two peers',
                              wallet_id='synthetic-one-account')
        self.assertEqual(view['content_model_budgets'], {
            'Gemini': {'ceiling_usd': 1.25, 'remaining_usd': 1.25, 'proposed_reservation_usd': .042},
            'Grok': {'ceiling_usd': 2.41, 'remaining_usd': 2.41, 'proposed_reservation_usd': .042},
        })
        for name, model in models.items():
            sent = self.send(name, model)
            self.assertEqual(sent['exchange']['public_status'], 'COMPLETE')
        self.assertEqual([item['model'] for item in self.server.requests], list(models.values()))
        self.assertEqual({row['content_model']: row['known_cost_usd']
                          for row in wallet.inspect_task(self.root, session)['claims']},
                         {'Gemini': .002, 'Grok': .002})

        consult.prepare_request(self.root, input_path=self.redeliberation, guidance=True,
                                model=models['Gemini'], max_tokens=100, exchange_id='still-unsent')
        pending = ingest_message(self.root, source=self.file('grok-only.txt', 'DIGR(Grok=2.41): Continue.'),
                                 source_ref='grok-only', route_pin=pin)
        handle_message(self.root, message_id=pending['message_id'], action='ordinary',
                       reason='Withdraw Gemini authorization')
        with self.assertRaisesRegex(ValueError, 'requires its own'):
            self.send('still-unsent', models['Gemini'])
        self.assertEqual(len(self.server.requests), 2)

    def test_bare_zero_leaves_explicit_second_layer_available(self):
        self.root = self.folder / 'content-with-first-layer-off'
        request = self.file('content-with-first-layer-off.txt', 'DIGR(0,Claude=0.4): Draft the selected content.')
        session = create_session(self.root, request=request, p_run='3.2.0@' + 'a' * 40)
        self.assertEqual(session['execution_profile']['initial_claude_layer_ceilings_usd'], {})
        model = collaboration.SONNET_5_5
        consult.prepare_request(self.root, input_path=self.redeliberation, model=model, guidance=True,
                                max_tokens=100, exchange_id='content-only')
        view = budget.preview(self.root, jobs=[{'exchange_id': 'content-only',
            'facts': {**self.facts(), 'model': model}, 'ceiling_usd': .2}], task_ceiling_usd=None,
            scope='Price the selected content only', wallet_id='synthetic-one-account')
        self.assertEqual(view['layer_budgets'], {})
        self.assertEqual(view['content_model_budgets']['Claude']['ceiling_usd'], .4)
        sent = self.send('content-only', model)
        self.assertEqual(sent['exchange']['public_status'], 'COMPLETE')
        self.assertEqual([item['model'] for item in self.server.requests], [model])

    def test_governed_collaborator_support_is_completed_on_the_original_scope(self):
        from runtime import codex_governance as governance
        from test_codex_council_work import request_work
        from test_codex_governed_generation import PIN, assessment

        self.root = self.folder / 'governed-content'
        request = self.file('governed-content.txt', 'DIGR(0,Claude=0.6): Compose a source-grounded technical result.')
        create_session(self.root, request=request, p_run=PIN)
        model = collaboration.SONNET_5_5
        with self.assertRaisesRegex(ValueError, 'Calibrate'):
            consult.prepare_request(self.root, input_path=self.redeliberation, exchange_id='first', model=model, guidance=True)
        job = {'id': 'first', 'layer': 'CONTENT', 'model': model, 'coordinator': 'worker',
               'context': 'dedicated-scope', 'dispatch_ref': 'actual-test-window', 'scope': 'Resolve the assigned proof'}
        governance.configure(self.root, {**assessment(), 'collaborations': [job]})
        self.server.reply_body = lambda index, payload: (request_work('Check the source equation') if index == 1
                                                         else 'The full argument from the returned source.')
        consult.prepare_request(self.root, input_path=self.redeliberation, exchange_id='first',
                                model=model, guidance=True, max_tokens=100)
        self.send('first', model)
        control = governance.collaboration_status(self.root)['scopes']['first']
        self.assertEqual(control['next_action'], 'RETURN_ACTUAL_HOST_WORK')
        decision = {'id': 'first', 'actor': 'Main', 'exchange_id': 'first',
                    'outcome': 'adopted', 'effect': 'Apply the completed argument to the current result'}
        with self.assertRaisesRegex(ValueError, 'awaiting actual requested host work'):
            governance.operate(self.root, 'resolve-collaboration', decision)
        support_id, = control['pending_support']
        result = self.file('checked-equation.md', 'Verified the equation upon reading the actual source.')
        return_jobs = self.file('support-return.json', json.dumps({support_id: {
            'outcome': 'COMPLETE', 'output': result.name, 'sources': []}}))
        consult.prepare_request(self.root, input_path=self.redeliberation, exchange_id='continued',
                                model=model, guidance=True, max_tokens=100,
                                continue_from='first', work_return_path=return_jobs)
        self.send('continued', model)
        self.assertEqual(governance.collaboration_status(self.root)['scopes']['first']['next_action'],
                         'MAIN_REVIEWS_PUBLIC_RETURN')
        state = governance.operate(self.root, 'resolve-collaboration', {**decision, 'exchange_id': 'continued'})
        self.assertEqual(state['collaborations']['first']['disposition']['exchange_id'], 'continued')
        self.assertEqual([call['model'] for call in self.server.requests], [model, model])

    def test_wallet_shortage_trims_output_then_closes_production_with_native_candidate(self):
        pin = '2.4.0@' + 'a' * 40
        self.root = self.folder / 'wallet-short'
        request = self.file('short-user.txt', 'DIGR(Claude): Produce a complete native and external candidate.')
        session = create_session(self.root, request=request, p_run=pin)
        scope = self.file('short-scope.md', 'Produce a complete result for the shared assignment.')
        production.start(self.root, 'work', scope_path=scope, actor='native-actual',
                         dispatch_ref='synthetic-host-dispatch')
        production.submit_native(self.root, 'work', actor='native-actual', output_path=self.native,
                                 return_ref='synthetic-host-native-return')
        consult.prepare_request(self.root, input_path=self.redeliberation, guidance=True,
                                max_tokens=1000, exchange_id='first-with-remainder')
        first = self.send('first-with-remainder', wallet_remaining_usd=.022)
        self.assertEqual(first['exchange']['budget_disposition']['status'], 'BOUNDED')
        self.assertEqual(self.server.requests[0]['max_tokens'], 200)
        self.assertIn(self.redeliberation.read_text().strip(), self.server.requests[0]['messages'][-1]['content'])
        consult.prepare_request(self.root, input_path=self.redeliberation, production_id='work',
                                max_tokens=1000, exchange_id='candidate')
        stopped = self.send('candidate', wallet_remaining_usd=.022)
        self.assertEqual(stopped['exchange']['budget_disposition']['status'], 'BUDGET_STOPPED')
        self.assertEqual(stopped['exchange']['billing_status'], 'NOT_ATTEMPTED')
        self.assertEqual(len(self.server.requests), 1)
        self.assertEqual(len(wallet.inspect_task(self.root, session)['claims']), 1)
        applied = production.record_applied(self.root, 'work', decision_ref='actual-main-native-selection',
            output_path=self.native, effect='Apply the complete native candidate after the budget was exhausted.',
            budget_stops=['candidate'])
        self.assertTrue(applied['complete'])
        self.assertEqual(applied['applied']['budget_stops'][0]['exchange_id'], 'candidate')
        self.assertTrue(return_status(self.root)['production_completion']['complete'])

    def test_paid_flow_needs_two_actual_candidates_and_applied_output(self):
        with self.assertRaisesRegex(ValueError, 'register real native'):
            consult.prepare_request(self.root, input_path=self.redeliberation)
        consult.prepare_request(self.root, input_path=self.redeliberation, guidance=True, exchange_id='guidance')
        scope = self.file('shared.md', 'Produce one usable result for the shared requirements.')
        production.start(self.root, 'work', scope_path=scope, actor='native-actual',
                         dispatch_ref='synthetic-host-dispatch')
        consult.prepare_request(self.root, input_path=self.redeliberation, production_id='work',
                                max_tokens=100, exchange_id='candidate')
        self.assertFalse(return_status(self.root)['production_completion']['complete'])

        costs = [
            {'exchange_id': 'candidate', 'facts': self.facts(), 'ceiling_usd': .2},
            {'planned_production': {'production_id': 'work', 'stage': 'arbitration',
                                    'model': consult.DEFAULT_MODEL, 'max_tokens': 100,
                                    'purpose': 'Compare the two exact candidates.'},
             'facts': self.facts(), 'ceiling_usd': .2},
        ]
        offer = budget.preview(self.root, jobs=costs, task_ceiling_usd=.5,
                               scope='One paired production and arbitration', wallet_id='synthetic-one-account')
        quote = 'I approve both quoted stages up to $0.50.'
        reply = self.file('approval.txt', quote)
        current = ingest_message(self.root, source=reply, source_ref='actual-fixture-approval')
        handle_message(self.root, message_id=current['message_id'], action='budget', reason='Approve these two stages')
        budget.approve(self.root, preview_path=self.file('offer.json', json.dumps(offer)),
                       user_text=quote, source='actual-fixture-approval', quote=quote)

        candidate = self.send('candidate')
        self.assertEqual(candidate['exchange']['public_status'], 'COMPLETE')
        self.assertNotIn(self.native.read_text().strip(), json.dumps(self.server.requests[0], ensure_ascii=False))
        with self.assertRaisesRegex(ValueError, 'actual assigned native candidate'):
            consult.prepare_request(self.root, input_path=self.redeliberation, production_id='work',
                                    production_stage='arbitration', candidate_exchange='candidate')
        self.assertEqual(len(self.server.requests), 1)

        production.submit_native(self.root, 'work', actor='native-actual', output_path=self.native,
                                 return_ref='synthetic-host-native-return')
        consult.prepare_request(self.root, input_path=self.redeliberation, production_id='work',
                                production_stage='arbitration', candidate_exchange='candidate',
                                max_tokens=100, exchange_id='verdict')
        verdict = self.send('verdict')
        sent = self.server.requests[1]['messages']
        self.assertEqual(sent[-2]['content'], Path(candidate['public_path']).read_bytes().decode('utf-8'))
        self.assertIn(self.native.read_bytes().decode('utf-8'), sent[-1]['content'])
        self.assertEqual(verdict['exchange']['budget_facts']['authorization_evidence']['production']['stage'],
                         'arbitration')
        self.assertFalse(return_status(self.root)['production_completion']['complete'])

        final = self.file('selected.md', 'The chosen result incorporates the actual arbitration.')
        production.record_applied(self.root, 'work', arbitration_exchange='verdict', output_path=final,
                                  effect='Apply the selected synthetic content.')
        self.assertTrue(return_status(self.root)['production_completion']['complete'])
        with self.assertRaisesRegex(ValueError, 'already started'):
            consult.call_once(self.root, 'verdict', facts=self.facts(), ceiling_usd=.2)
        self.assertEqual(len(self.server.requests), 2)

    def test_budget_fit_still_honors_a_revocation_after_the_hold(self):
        pin = '2.4.0@' + 'a' * 40
        self.root = self.folder / 'budget-then-revoke'
        session = create_session(self.root, request=self.file('before-hold.txt', 'DIGR(Claude): Guide the draft.'),
                                 p_run=pin)
        consult.prepare_request(self.root, input_path=self.redeliberation, max_tokens=1000,
                                guidance=True, exchange_id='fitted')
        revoke = self.file('after-hold.txt', 'DIGR: Withdraw second-layer permission.')
        reserve = wallet.reserve

        def revoke_after_reservation(*args, **options):
            claimed = reserve(*args, **options)
            pending = ingest_message(self.root, source=revoke, source_ref='after-hold', route_pin=pin)
            handle_message(self.root, message_id=pending['message_id'], action='ordinary',
                           reason='Revoke second-layer permission')
            return claimed

        with patch.object(wallet, 'reserve', side_effect=revoke_after_reservation):
            with self.assertRaisesRegex(ValueError, 'requires its own'):
                self.send('fitted', wallet_remaining_usd=.022)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(consult.inspect_exchange(self.root, 'fitted')['exchange']['billing_status'], 'NOT_ATTEMPTED')
        claim, = wallet.inspect_task(self.root, session)['claims']
        self.assertEqual(claim['state'], 'ABORTED')
