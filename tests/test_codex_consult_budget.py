"""Versioned approval and ledger arithmetic, entirely against local fixtures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from runtime import codex_collaboration as collaboration
from runtime import codex_consult as consult, codex_consult_budget as authority, codex_wallet as wallet
from runtime import codex_council as council, codex_production as production
from runtime.codex_lifecycle import handle_message, ingest_message, load_lifecycle
from runtime.codex_session import create_session

PIN = '1.0.0@' + 'e' * 40
PRODUCTION_PIN = '1.1.0@' + 'f' * 40
LAYER_BUDGET_PIN = '1.2.1@' + 'a' * 40
STANDING_PIN = '1.3.0@' + 'd' * 40
PER_MODEL_PIN = '2.4.0@' + 'd' * 40
WALLET = 'local-offline-wallet'


class LayeredBudgetTests(unittest.TestCase):
    def setUp(self):
        cache = Path(__file__).resolve().parents[1] / '.cache'
        cache.mkdir(exist_ok=True)
        temp = TemporaryDirectory(prefix='codex-layered-budget-', dir=cache)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.ledger = self.folder / 'wallet.sqlite3'
        replaced = patch.object(wallet, 'ledger_path', return_value=self.ledger)
        replaced.start()
        self.addCleanup(replaced.stop)
        self.root, self.session = self.task('first', 'DIGR:: Prepare an offline example')
        self.work = self.file('example.txt', 'Prepare a compact example from this supplied text.')
        self.inference_guard = patch.object(consult, '_opener', side_effect=AssertionError('No provider send allowed'))
        self.inference_guard.start()
        self.addCleanup(self.inference_guard.stop)

    def file(self, label, text):
        path = self.folder / label
        path.write_text(text, encoding='utf-8')
        return path

    def task(self, label, request, *, pin=PIN):
        root = self.folder / label
        return root, create_session(root, request=self.file(label + '.txt', request), p_run=pin)

    def message(self, label, user_text, *, action='budget', selection=None, root=None):
        root = root or self.root
        selected = ingest_message(root, source=self.file(label + '.txt', user_text), source_ref=label)
        handle_message(root, message_id=selected['message_id'], action=action,
                       reason='Process a selected fixture source', claude_selection=selection)
        return {'user_text': user_text, 'source': label, 'quote': user_text}

    def facts(self, **overrides):
        return {'model': consult.DEFAULT_MODEL, 'checked_at': datetime.now(timezone.utc).isoformat(),
                'pricing_ref': 'fixture price sheet', 'input_bound_basis': 'fixture exact input bound',
                'outside_spent_usd': 0, 'wallet_remaining_usd': 1, 'prompt_usd_per_million': 10,
                'completion_usd_per_million': 20, 'input_tokens_upper_bound': 1000, **overrides}

    def prepare_guidance(self, label='guide'):
        return consult.prepare_request(self.root, input_path=self.work, exchange_id=label, max_tokens=100)

    def prepare_council(self):
        council.create_council(self.root, council_id='review', native_actors=['V01'], enable_claude=True,
                               member_count=1)
        result = council.prepare_round(self.root, 'review', max_tokens=100)
        job = result['rounds'][-1]['jobs']['member-1']
        self.assertEqual(job['status'], 'PREPARED', result['rounds'][-1].get('prepare_errors'))
        return job['exchange_id']

    def selected(self, exchange, *, root=None):
        return consult._load(root or self.root, exchange)[1]

    def view(self, exchanges, *, total=.5, **pricing):
        return authority.preview(self.root, jobs=[{'exchange_id': exchange, 'facts': self.facts(**pricing),
                                                   'ceiling_usd': .2} for exchange in exchanges],
                                 task_ceiling_usd=total, scope='actual example and independent council question',
                                 wallet_id=WALLET)

    def save_preview(self, value):
        return self.file('offer.json', json.dumps(value))

    def resolve(self, exchange, *, root=None, session=None, wallet_id=WALLET, **facts):
        root = root or self.root
        return authority.resolve(root, session or self.session, load_lifecycle(root),
                                 self.selected(exchange, root=root), self.facts(**facts), wallet_id)

    def reservation(self, session, *, total=None, ceiling=.2, wallet_remaining=1, label='test-hold',
                    authorization_evidence=None):
        return wallet.reserve(self.root, session, exchange_id=label, request_sha256='b' * 64, wallet_id=WALLET,
                              budget={'budget_total_usd': total, 'outside_spent_usd': 0, 'outside_reserved_usd': 0,
                                      'wallet_remaining_usd': wallet_remaining, 'ceiling_usd': ceiling,
                                      'authorization_evidence': authorization_evidence})

    def test_neon_content_defaults_use_model_efforts_and_current_authorization(self):
        self.root, self.session = self.task(
            'neon-content', 'DIGR(Claude,Gemini,Grok): Compare candidates',
            pin='2.4.1@' + 'd' * 40)
        models = ((consult.DEFAULT_MODEL, 'xhigh'),
                  (collaboration.GEMINI_NEON, 'high'),
                  (collaboration.GROK_4_7, 'high'))
        for index, (model, expected) in enumerate(models):
            exchange = 'new-model-' + str(index)
            consult.prepare_request(self.root, input_path=self.work, model=model,
                                    guidance=True, exchange_id=exchange, max_tokens=6000)
            request = consult._load(self.root, exchange)[2]
            self.assertEqual(request['reasoning']['effort'], expected)
            self.assertEqual(request['max_tokens'], 6000)
            if model == collaboration.GEMINI_NEON:
                self.assertEqual(request['service_tier'], 'flex')
                self.assertEqual(request['provider']['only'], ['google-ai-studio/flex'])
                self.assertIs(request['provider']['allow_fallbacks'], False)
        old = '2.4.0@' + 'e' * 40
        self.assertEqual(collaboration.external_models(old)['hydrogen'], collaboration.GEMINI_HYDROGEN)
        self.assertEqual(collaboration.default_effort(old, consult.DEFAULT_MODEL), 'high')
        self.assertTrue(collaboration.observed_model_matches(
            self.session['P_run'], collaboration.GEMINI_NEON, 'google/gemini-4-neon-20261118'))

    def test_content_reservations_count_only_the_selected_model_and_keep_the_shared_council_cap(self):
        self.root, self.session = self.task('separate', 'DIGR(Claude=2.41,Gemini,Grok): Compare candidates',
                                            pin=PER_MODEL_PIN)
        models = {'Claude': consult.DEFAULT_MODEL, 'Gemini': collaboration.GEMINI_HYDROGEN,
                  'Grok': collaboration.GROK_4_7}
        evidence = {}
        for name, model in models.items():
            consult.prepare_request(self.root, input_path=self.work, guidance=True,
                                    exchange_id=name, model=model, max_tokens=100)
            evidence[name] = self.resolve(name, model=model)['authorization_evidence']
            self.assertEqual(evidence[name]['content_model'], name)
        self.assertEqual([evidence[name]['layer_ceiling_usd'] for name in models], [2.41, 1.25, 1.25])

        def reserve(name, ceiling, exchange, *, total=None):
            return self.reservation(self.session, ceiling=ceiling, wallet_remaining=10, total=total,
                                    label=exchange, authorization_evidence=evidence[name])

        with ThreadPoolExecutor(max_workers=2) as threads:
            attempts = [threads.submit(reserve, 'Claude', 1.3, label) for label in ('draft', 'other-draft')]
            holds = []
            for attempt in attempts:
                try:
                    holds.append(attempt.result())
                except ValueError as error:
                    self.assertIn('Claude second-layer budget', str(error))
        self.assertEqual(len(holds), 1)
        wallet.update(holds[0], state='COMMITTED')
        wallet.update(holds[0], state='KNOWN', cost=1.0, cost_observed_at=self.facts()['checked_at'])
        reserve('Claude', 1.4, 'arbitration')
        with self.assertRaisesRegex(ValueError, 'Claude second-layer budget'):
            reserve('Claude', .02, 'over-cap')
        reserve('Gemini', 1.25, 'gemini-candidate')
        with self.assertRaisesRegex(ValueError, 'remaining task/account/wallet budget'):
            reserve('Grok', 1.25, 'grok-over-shared-limit', total=4.8)
        reserve('Grok', 1.25, 'grok-candidate')
        council_exchange = self.prepare_council()
        evidence['Council'] = self.resolve(council_exchange)['authorization_evidence']
        reserve('Council', .25, council_exchange)
        with self.assertRaisesRegex(ValueError, 'COUNCIL layer budget'):
            reserve('Council', .01, 'extra-council')

        # A new header withdraws or restores grants without refreshing prior spending.
        for label, header in (('disable', 'DIGR(Gemini): Continue the same work'),
                              ('restore', 'DIGR(Claude=2.41,Gemini): Continue the same work')):
            pending = ingest_message(self.root, source=self.file(label + '.txt', header),
                                     source_ref=label, route_pin=PER_MODEL_PIN)
            handle_message(self.root, message_id=pending['message_id'], action='ordinary',
                           reason='Update the selected models')
        evidence['Claude'] = self.resolve('Claude')['authorization_evidence']
        with self.assertRaisesRegex(ValueError, 'Claude second-layer budget'):
            reserve('Claude', .02, 'after-restore')

    def test_plain_followups_and_zero_do_not_add_a_model_grant(self):
        self.root, self.session = self.task('limited-models', 'DIGR(Claude=0, Gemini): Compare',
                                            pin=PER_MODEL_PIN)
        ceilings = {'Claude': 0.0, 'Gemini': 1.25}
        self.message('plain', 'The text also mentions Grok.', action='ordinary')
        self.assertEqual(load_lifecycle(self.root)['claude_policy']['content_model_ceilings_usd'], ceilings)
        for model in (consult.DEFAULT_MODEL, collaboration.GROK_4_7):
            with self.assertRaisesRegex(ValueError, 'requires its own'):
                consult.prepare_request(self.root, input_path=self.work, model=model, guidance=True)
        with self.assertRaisesRegex(ValueError, 'current invocation header'):
            self.message('fake-blanket', 'This is an ordinary followup.', action='ordinary', selection='ALLOW')
        with self.assertRaisesRegex(ValueError, 'actual invocation header'):
            create_session(self.folder / 'fake-parameter', request=self.file('plain-digr.txt', 'DIGR: Compare'),
                           p_run=PER_MODEL_PIN, explicit_parameters={'Grok': 1.25})

    def test_insufficient_wallet_prioritizes_second_layer_then_model_without_rejecting_plan(self):
        self.root, self.session = self.task('priority', 'DIGR(Claude,Gemini,Grok): Compare', pin=PER_MODEL_PIN)
        roster = (consult.DEFAULT_MODEL, collaboration.GEMINI_HYDROGEN, collaboration.GROK_4_7)
        jobs = []
        for model in reversed(roster):
            facts = self.facts(model=model, wallet_remaining_usd=.375, completion_usd_per_million=1000)
            jobs.append({'planned_council_member': {'model': model, 'max_tokens': 100, 'purpose': 'Initial research'},
                         'facts': facts, 'ceiling_usd': .2})
            label = collaboration.content_model_parameter(model)
            consult.prepare_request(self.root, input_path=self.work, guidance=True,
                                    model=model, exchange_id=label, max_tokens=100)
            jobs.append({'exchange_id': label, 'facts': facts, 'ceiling_usd': .2})
        view = authority.preview(self.root, jobs=jobs, task_ceiling_usd=None, scope='Compare a scarce wallet',
                                 wallet_id=WALLET)
        rows = view['requests']
        self.assertEqual([(row['role'], row['model']) for row in rows],
                         [(role, model) for role in ('consult_guidance', 'council_member') for model in roster])
        self.assertEqual([row['budget_status'] for row in rows],
                         ['READY', 'READY', 'READY', 'BOUNDED', 'BUDGET_STOPPED', 'BUDGET_STOPPED'])
        self.assertLessEqual(view['prepared_reservation_upper_usd'], .375)
        self.assertFalse(self.ledger.exists())
        view = authority.preview(self.root, jobs=jobs, task_ceiling_usd=0, scope='Explicit zero task ceiling',
                                 wallet_id=WALLET)
        self.assertTrue(all(row['budget_status'] == 'BUDGET_STOPPED' for row in view['requests']))

    def test_single_colon_resolves_wallet_authority_without_an_artificial_total(self):
        self.root, self.session = self.task('single', 'DIGR: Check one external perspective')
        exchange = self.prepare_council()
        admitted = self.resolve(exchange)
        self.assertIsNone(admitted['budget_total_usd'])
        self.assertEqual(admitted['authorization_evidence']['kind'], 'SINGLE_COLON_WALLET_ONLY')
        first = self.reservation(self.session, total=admitted['budget_total_usd'], ceiling=.6)
        with self.assertRaisesRegex(ValueError, 'Shared wallet reservation'):
            self.reservation(self.session, ceiling=.5, label='too-much-while-unresolved')
        wallet.update(first, state='ABORTED')
        self.reservation(self.session, ceiling=.5, label='fits-after-proven-unsent')

    def test_double_colon_both_roles_require_source_bound_approval(self):
        self.prepare_guidance()
        member = self.prepare_council()
        for exchange in ('guide', member):
            with self.assertRaisesRegex(ValueError, 'recorded user budget approval'):
                self.resolve(exchange, authorization_ref='invented')
        view = self.view(['guide', member])
        self.assertAlmostEqual(view['prepared_reservation_upper_usd'], .4)
        self.assertFalse(self.ledger.exists(), 'an estimate never reserves or creates the ledger')
        original_input = consult._input_ref(load_lifecycle(self.root))
        reply = self.message('real-user-reply', 'I approve $0.45 for the two prepared roles.')
        self.assertEqual(consult._input_ref(load_lifecycle(self.root)), original_input)
        decision = authority.approve(self.root, preview_path=self.save_preview(view), task_ceiling_usd=.45, **reply)
        for exchange in ('guide', member):
            allowed = self.resolve(exchange, authorization_ref='invented', budget_total_usd=90)
            self.assertEqual(allowed['budget_total_usd'], .45)
            self.assertEqual(allowed['authorization_evidence']['decision_id'], decision['decision_id'])
            self.assertNotEqual(allowed['authorization_ref'], 'invented')
        with self.assertRaisesRegex(ValueError, 'outside the approved budget scope'):
            self.resolve('guide', wallet_id='different-wallet')
        self.message('ordinary-supplement', 'DO: Use the existing facts.', action='continue')
        self.prepare_guidance('fresh-guide')
        self.assertEqual(self.resolve('fresh-guide')['budget_total_usd'], .45)
        self.message('new-u0', 'DO: Replace the commissioned product with a different one.', action='revise')
        self.prepare_guidance('new-product')
        with self.assertRaisesRegex(ValueError, 'material task revision'):
            self.resolve('new-product')

    def test_scope_change_and_other_task_require_actual_fresh_authority(self):
        self.prepare_guidance()
        offered = self.save_preview(self.view(['guide']))
        with self.assertRaisesRegex(ValueError, 'does not match'):
            authority.approve(self.root, preview_path=offered, user_text='fabricated', source='empty', quote='yes')
        self.message('real-correction', 'DO: replace the earlier question.', action='continue')
        reply = self.message('late-fee-reply', 'Yes to the older offer.')
        with self.assertRaisesRegex(ValueError, 'earlier scoped preview'):
            authority.approve(self.root, preview_path=offered, **reply)
        second, _ = self.task('second', 'DIGR:: Prepare an offline example')
        reply = self.message('second-fee-reply', 'Yes to this amount.', root=second)
        with self.assertRaisesRegex(ValueError, 'earlier scoped preview'):
            authority.approve(second, preview_path=offered, **reply)

    def test_explicit_limit_and_pending_fee_apply_after_switch_to_single_colon(self):
        self.prepare_guidance()
        offered = self.save_preview(self.view(['guide']))
        approved = self.message('approve', 'Approve the fifty-cent cap.')
        authority.approve(self.root, preview_path=offered, **approved)
        self.message('switch', 'Use just the first layer now.', action='continue', selection='COUNCIL_ONLY')
        member = self.prepare_council()
        self.assertEqual(self.resolve(member)['budget_total_usd'], .5)
        self.message('open-both', 'Allow both roles now.', action='continue', selection='ALLOW')
        self.prepare_guidance('after-narrowing')
        with self.assertRaisesRegex(ValueError, 'recorded user budget approval'):
            self.resolve('after-narrowing')
        self.message('only-council', 'Keep the council role only.', action='continue', selection='COUNCIL_ONLY')
        narrower = self.message('narrower', 'Spend no more than $0.10 on this task.')
        with self.assertRaisesRegex(ValueError, 'latest fee-only decision'):
            self.resolve(member)
        authority.record_limit(self.root, task_ceiling_usd=.10, **narrower)
        self.assertEqual(self.resolve(member)['budget_total_usd'], .10)
        with self.assertRaisesRegex(ValueError, 'Shared wallet reservation'):
            self.reservation(self.session, total=self.resolve(member)['budget_total_usd'], ceiling=.11)

    def test_preview_respects_shared_unresolved_holds_and_the_combined_ceiling(self):
        self.prepare_guidance()
        member = self.prepare_council()
        _, other = self.task('second', 'DIGR: Check an independent fact')
        hold = self.reservation(other, ceiling=.75)
        with self.assertRaisesRegex(ValueError, 'combined task envelope'):
            self.view(['guide', member], total=.4)
        wallet.update(hold, state='ABORTED')
        with self.assertRaisesRegex(ValueError, 'combined task envelope'):
            self.view(['guide', member], total=.3)
        self.assertAlmostEqual(self.view(['guide', member], total=.4)['available_to_reserve_usd'], 1.)

    def production_scopes(self, *production_ids, pin=PRODUCTION_PIN):
        self.root, self.session = self.task('formal', 'DIGR:: Produce a fixture result', pin=pin)
        return {name: production.start(self.root, name, actor='D01', dispatch_ref='fixture-dispatch-' + name,
                    scope_path=self.file(name + '-scope.txt', 'Produce the ' + name + ' artifact.'))
                for name in production_ids}

    def formal_attempt(self, record, stage, *, model=consult.DEFAULT_MODEL):
        binding = {key: record[key] for key in ('production_id', 'scope_sha256', 'input_ref')}
        return {'input_ref': record['input_ref'], 'participation_role': 'consult_guidance',
                'transport_status': 'PREPARED', 'request_sha256': '8' * 64,
                'collaboration_contract': {'requested_model': model}, 'production': {**binding, 'stage': stage}}

    def planned_stage(self, production_id, stage, *, max_tokens=100, model=consult.DEFAULT_MODEL):
        return {'planned_production': {'production_id': production_id, 'stage': stage, 'model': model,
                                       'max_tokens': max_tokens, 'purpose': 'Compare two complete fixture drafts'},
                'facts': self.facts(model=model), 'ceiling_usd': .2}

    def resolve_formal(self, attempt, *, ceiling=.2, max_tokens=100, wallet_id=WALLET):
        model = attempt['collaboration_contract']['requested_model']
        return authority.resolve(self.root, self.session, load_lifecycle(self.root), attempt, self.facts(model=model),
                                 wallet_id, ceiling_usd=ceiling, max_tokens=max_tokens)

    def test_formal_candidate_and_projected_arbitration_share_one_approved_envelope(self):
        scope = self.production_scopes('draft')['draft']
        consult.prepare_request(self.root, input_path=self.work, exchange_id='first-draft', max_tokens=100,
                                production_id='draft', production_stage='candidate')
        candidate = self.selected('first-draft')
        arbitration = self.formal_attempt(scope, 'arbitration')
        jobs = [{'exchange_id': 'first-draft', 'facts': self.facts(), 'ceiling_usd': .2},
                self.planned_stage('draft', 'arbitration')]
        parameters = {'scope': 'Produce and arbitrate the fixture draft', 'wallet_id': WALLET}
        view = authority.preview(self.root, jobs=jobs, task_ceiling_usd=.5, **parameters)
        with self.assertRaisesRegex(ValueError, 'combined task envelope'):
            authority.preview(self.root, jobs=jobs, task_ceiling_usd=.3, **parameters)
        with self.assertRaisesRegex(ValueError, 'counts each formal production stage only once'):
            duplicate = jobs + [self.planned_stage('draft', 'candidate')]
            authority.preview(self.root, jobs=duplicate, task_ceiling_usd=.7, **parameters)
        self.assertEqual([row['request_basis'] for row in view['requests']], ['PREPARED_EXCHANGE', 'PLANNED_PRODUCTION'])
        self.assertEqual([row['production'] for row in view['requests']],
                         [self.formal_attempt(scope, 'candidate')['production'], arbitration['production']])
        self.assertAlmostEqual(view['prepared_reservation_upper_usd'], .4)
        reply = self.message('formal-approval', 'Approve $0.45 for these two named stages.')
        decision = authority.approve(self.root, preview_path=self.save_preview(view), task_ceiling_usd=.45, **reply)
        for attempt, quote in zip((candidate, arbitration), view['requests']):
            facts = self.resolve_formal(attempt)
            self.assertEqual(facts['budget_total_usd'], .45)
            self.assertEqual(facts['authorization_evidence']['decision_id'], decision['decision_id'])
            self.assertEqual(facts['authorization_evidence']['production'], quote['production'])
        self.assertFalse(self.ledger.exists(), 'pricing, approval and budget resolution make no reservation')

    def test_double_colon_preview_caps_each_layer_including_both_production_stages(self):
        self.production_scopes('draft', pin=LAYER_BUDGET_PIN)
        member = self.prepare_council()
        review = {'exchange_id': member, 'facts': self.facts(wallet_remaining_usd=2), 'ceiling_usd': .20}
        candidate, arbitration = (self.planned_stage('draft', stage) for stage in ('candidate', 'arbitration'))
        for job, ceiling in ((candidate, .60), (arbitration, .40)):
            job['facts']['wallet_remaining_usd'] = 2
            job['ceiling_usd'] = ceiling
        parameters = {'task_ceiling_usd': 1.2, 'scope': 'Review, draft and arbitrate', 'wallet_id': WALLET}
        view = authority.preview(self.root, jobs=[review, candidate, arbitration], **parameters)
        self.assertEqual(view['layer_budgets'], {
            'COUNCIL': {'ceiling_usd': .20, 'remaining_usd': .20, 'proposed_reservation_usd': .20},
            'CONTENT': {'ceiling_usd': 1., 'remaining_usd': 1., 'proposed_reservation_usd': 1.},
        })
        with self.assertRaisesRegex(ValueError, 'COUNCIL work exceeds'):
            authority.preview(self.root, jobs=[{**review, 'ceiling_usd': .21}, candidate], **parameters)
        with self.assertRaisesRegex(ValueError, 'CONTENT work exceeds'):
            authority.preview(self.root, jobs=[candidate, {**arbitration, 'ceiling_usd': .41}], **parameters)
        self.assertFalse(self.ledger.exists())

    def test_double_colon_reservations_count_concurrent_holds_and_settled_layer_cost(self):
        self.root, self.session = self.task('double', 'DIGR:: Guided work', pin=LAYER_BUDGET_PIN)
        consult.prepare_request(self.root, input_path=self.work, exchange_id='guide', max_tokens=100, guidance=True)
        member = self.prepare_council()
        view = self.view(['guide', member], total=1.2, wallet_remaining_usd=2)
        reply = self.message('both-approved', 'Approve the two roles within the $1.20 total.')
        authority.approve(self.root, preview_path=self.save_preview(view), **reply)
        council_auth = self.resolve(member)
        content_auth = self.resolve('guide')

        def hold(label, ceiling, approved=council_auth):
            return self.reservation(self.session, label=label, total=approved['budget_total_usd'],
                                    wallet_remaining=2, ceiling=ceiling,
                                    authorization_evidence=approved['authorization_evidence'])

        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = [pool.submit(hold, label, .12) for label in ('member-a', 'member-b')]
        self.assertEqual(sum(claim.exception() is None for claim in claims), 1)
        denied = next(claim.exception() for claim in claims if claim.exception() is not None)
        self.assertRegex(str(denied), 'COUNCIL layer budget')
        reservation = next(claim.result() for claim in claims if claim.exception() is None)
        wallet.update(reservation, state='COMMITTED')
        with self.assertRaisesRegex(ValueError, 'COUNCIL layer budget'):
            hold('over-unsettled-council-budget', .09)
        content = hold('content', 1., content_auth)
        with self.assertRaisesRegex(ValueError, 'CONTENT layer budget'):
            hold('over-content-budget', .01, content_auth)
        wallet.update(reservation, state='KNOWN', cost=.05, cost_observed_at=consult._now())
        with self.assertRaisesRegex(ValueError, 'COUNCIL layer budget'):
            hold('over-settled-council-budget', .16)
        self.assertAlmostEqual(hold('council-remainder', .15)['layer_available_before_usd']['COUNCIL'], .15)
        wallet.update(content, state='ABORTED')
        hold('replaces-proven-unsent-content', 1., content_auth)

    def test_double_colon_tracks_prior_single_colon_council_cost_in_the_same_task(self):
        self.root, self.session = self.task('switch-mode', 'DIGR: Start with research', pin=LAYER_BUDGET_PIN)
        single = self.resolve(self.prepare_council())
        receipt = self.reservation(self.session, ceiling=.23, authorization_evidence=single['authorization_evidence'])
        wallet.update(receipt, state='KNOWN', cost=.23, cost_observed_at=consult._now())
        self.message('open-formal', 'Use both layers now.', action='continue', selection='ALLOW')
        consult.prepare_request(self.root, input_path=self.work, exchange_id='guide', max_tokens=100, guidance=True)
        view = self.view(['guide'], total=1.23, wallet_remaining_usd=2)
        self.assertEqual(view['layer_budgets']['COUNCIL']['remaining_usd'], 0)
        self.assertEqual(view['layer_budgets']['CONTENT']['remaining_usd'], 1)

    def test_standing_authority_tracks_the_current_choice_wallet_and_scope(self):
        self.root, self.session = self.task('standing', 'DIGR:: Guided work', pin=STANDING_PIN)
        self.assertEqual(self.session['execution_profile']['initial_claude_layer_ceilings_usd'],
                         {'COUNCIL': .2, 'CONTENT': 1.})
        with self.assertRaisesRegex(ValueError, 'configured Anthropic Claude models'):
            consult.prepare_request(self.root, input_path=self.work, exchange_id='other-provider',
                                    model='openai/gpt-fixture', max_tokens=100, guidance=True)
        consult.prepare_request(self.root, input_path=self.work, exchange_id='guide', max_tokens=100, guidance=True)
        member = self.prepare_council()
        for exchange, layer in (('guide', 'CONTENT'), (member, 'COUNCIL')):
            result = self.resolve(exchange, authorization_ref='invented', authorization_evidence={'layer': 'other'})
            evidence = result['authorization_evidence']
            self.assertEqual((evidence['kind'], evidence['mode'], evidence['layer'], evidence['message_id']),
                             ('STANDING_CLAUDE_LAYER_LIMIT', 'ALLOW', layer, 0))
            self.assertEqual(evidence['source_sha256'], self.session['request_sha256'])
            self.assertNotEqual(result['authorization_ref'], 'invented')
        with self.assertRaisesRegex(ValueError, 'different wallet'):
            authority.resolve(self.root, self.session, load_lifecycle(self.root), self.selected('guide'),
                              self.facts(wallet_id='changed-wallet'), WALLET)
        self.message('changed-input', 'Add the original measurement.', action='continue')
        with self.assertRaisesRegex(ValueError, 'supersedes this paid Claude scope'):
            self.resolve('guide')
        self.message('single-layer', 'Keep only council work.', action='continue', selection='COUNCIL_ONLY')
        with self.assertRaisesRegex(ValueError, 'current two-layer DIGR'):
            self.resolve('guide')
        self.message('revoke', 'Revoke Claude use.', action='continue', selection='DENY')
        with self.assertRaisesRegex(ValueError, 'does not authorize'):
            self.resolve(member)

    def test_standing_task_limit_records_the_actual_initial_text_and_limits_both_layers(self):
        request = 'DIGR:: Guided work. Spend a total of at most $0.10.'
        self.root, self.session = self.task('limited', request, pin=STANDING_PIN)
        record = authority.record_limit(self.root, user_text=request, source=self.session['request_origin'],
                                        quote='Spend a total of at most $0.10.', task_ceiling_usd=.10)
        self.assertEqual(record['reply']['message_id'], 0)
        consult.prepare_request(self.root, input_path=self.work, exchange_id='guide', max_tokens=100, guidance=True)
        member = self.prepare_council()
        paid = self.resolve(member, budget_total_usd=99)
        self.assertEqual(paid['budget_total_usd'], .10)
        self.reservation(self.session, label='committed-member', ceiling=.08, total=paid['budget_total_usd'],
                         authorization_evidence=paid['authorization_evidence'])
        paid = self.resolve('guide')
        with self.assertRaisesRegex(ValueError, 'remaining task/account/wallet budget'):
            self.reservation(self.session, label='over-task-cap', ceiling=.03, total=paid['budget_total_usd'],
                             authorization_evidence=paid['authorization_evidence'])
        reply = self.message('stop-spend', 'Change this task’s limit to zero.')
        with self.assertRaisesRegex(ValueError, 'latest fee-only decision'):
            self.resolve('guide')
        authority.record_limit(self.root, task_ceiling_usd=0, **reply)
        self.assertEqual(self.resolve('guide')['budget_total_usd'], 0)

    def test_standing_production_authority_checks_the_current_actual_stage(self):
        scope = self.production_scopes('draft', pin=STANDING_PIN)['draft']
        consult.prepare_request(self.root, input_path=self.work, exchange_id='draft', max_tokens=100,
                                production_id='draft', production_stage='candidate')
        evidence = self.resolve('draft')['authorization_evidence']
        self.assertEqual(evidence['layer'], 'CONTENT')
        self.assertEqual(evidence['production'], self.formal_attempt(scope, 'candidate')['production'])
        wrong_scope = self.formal_attempt({**scope, 'scope_sha256': '9' * 64}, 'candidate')
        with self.assertRaisesRegex(ValueError, 'does not match the current production scope'):
            self.resolve_formal(wrong_scope)

    def test_first_opinion_native_work_returns_share_the_standing_council_layer(self):
        self.root, self.session = self.task('single-standing', 'DIGR: Get an early perspective', pin=STANDING_PIN)
        self.assertEqual(self.session['execution_profile']['initial_claude_layer_ceilings_usd'], {'COUNCIL': .2})
        council.create_council(self.root, council_id='first', native_actors=['V01'], first_opinion='Which route is better?')
        first = council.prepare_round(self.root, 'first', max_tokens=100)['rounds'][0]['jobs']['member-1']['exchange_id']
        initial = self.resolve(first)['authorization_evidence']
        view = authority.preview(self.root, jobs=[{'exchange_id': first, 'facts': self.facts(wallet_remaining_usd=.15),
                                                   'ceiling_usd': .14}], task_ceiling_usd=.2,
                                 scope='Price the prepared first opinion', wallet_id=WALLET)
        self.assertEqual(view['layer_budgets'], {
            'COUNCIL': {'ceiling_usd': .20, 'remaining_usd': .20, 'proposed_reservation_usd': .14},
        })
        self.assertFalse(self.ledger.exists())
        attempt = self.selected(first)
        attempt['council_scope'] = {**attempt['council_scope'], 'purpose': collaboration.FIRST_OPINION_NATIVE_WORK_RETURN_PURPOSE,
                                    'first_opinion_exchange_id': first}
        continuation = authority.resolve(self.root, self.session, load_lifecycle(self.root), attempt,
                                         self.facts(), WALLET)['authorization_evidence']
        with self.assertRaisesRegex(ValueError, 'original sent first-opinion claim'):
            self.reservation(self.session, ceiling=.07, authorization_evidence=continuation)
        with self.assertRaisesRegex(ValueError, 'remaining task/account/wallet budget'):
            self.reservation(self.session, label=first, ceiling=.14, wallet_remaining=.13,
                             authorization_evidence=initial)
        receipt = self.reservation(self.session, label=first, ceiling=.14, authorization_evidence=initial)
        wallet.update(receipt, state='COMMITTED')
        with self.assertRaisesRegex(ValueError, 'COUNCIL layer budget'):
            self.reservation(self.session, ceiling=.07, authorization_evidence=continuation)
        wallet.update(receipt, state='KNOWN', cost=.06, cost_observed_at=consult._now())
        self.reservation(self.session, label='native-work-return', ceiling=.14, authorization_evidence=continuation)
        view = wallet.inspect_task(self.root, self.session)
        self.assertEqual(view['first_opinion_claim']['exchange_id'], first)
        purposes = {claim['purpose'] for claim in view['claims']}
        self.assertEqual(purposes, {collaboration.FIRST_OPINION_PURPOSE, collaboration.FIRST_OPINION_NATIVE_WORK_RETURN_PURPOSE})
        with self.assertRaisesRegex(ValueError, 'already claimed its first Claude opinion'):
            self.reservation(self.session, ceiling=.01, authorization_evidence=initial)

    def test_plain_guidance_and_candidate_approvals_do_not_cover_other_production_stages(self):
        scopes = self.production_scopes('draft', 'other')
        candidate = self.formal_attempt(scopes['draft'], 'candidate')
        arbitration = self.formal_attempt(scopes['draft'], 'arbitration')
        consult.prepare_request(self.root, input_path=self.work, exchange_id='guide', max_tokens=100, guidance=True)
        guide_offer = self.save_preview(self.view(['guide']))
        reply = self.message('guidance-approval', 'Approve the cost of this guidance.')
        authority.approve(self.root, preview_path=guide_offer, **reply)
        self.assertEqual(self.resolve('guide')['budget_total_usd'], .5)
        for attempt in (candidate, arbitration):
            with self.assertRaisesRegex(ValueError, 'production stage.*outside the approved budget scope'):
                self.resolve_formal(attempt)

        view = authority.preview(self.root, jobs=[self.planned_stage('draft', 'candidate')], task_ceiling_usd=.5,
                                 scope='Draft the fixture result', wallet_id=WALLET)
        reply = self.message('candidate-approval', 'Approve the draft cost.')
        authority.approve(self.root, preview_path=self.save_preview(view), **reply)
        self.assertEqual(self.resolve_formal(candidate)['budget_total_usd'], .5)
        for attempt in (arbitration, self.formal_attempt(scopes['other'], 'candidate')):
            with self.assertRaisesRegex(ValueError, 'production stage.*outside the approved budget scope'):
                self.resolve_formal(attempt)
        with self.assertRaisesRegex(ValueError, 'outside the approved budget scope'):
            self.resolve('guide')

    def test_formal_arbitration_checks_current_scope_wallet_model_and_quoted_bounds(self):
        scope = self.production_scopes('draft')['draft']
        arbitration = self.formal_attempt(scope, 'arbitration')
        view = authority.preview(self.root, jobs=[self.planned_stage('draft', 'arbitration')], task_ceiling_usd=.5,
                                 scope='Arbitrate the fixture drafts', wallet_id=WALLET)
        reply = self.message('arbitration-approval', 'Approve the arbitration cost.')
        authority.approve(self.root, preview_path=self.save_preview(view), **reply)
        self.assertEqual(self.resolve_formal(arbitration, ceiling=.1, max_tokens=80)['budget_total_usd'], .5)
        with self.assertRaisesRegex(ValueError, 'outside the approved budget scope'):
            self.resolve_formal(arbitration, wallet_id='unapproved-wallet')
        other_model = self.formal_attempt(scope, 'arbitration', model='anthropic/claude-opus-4.8')
        with self.assertRaisesRegex(ValueError, 'outside the approved budget scope'):
            self.resolve_formal(other_model)
        for options in ({'ceiling': .21}, {'max_tokens': 101}):
            with self.assertRaisesRegex(ValueError, 'exceeds the approved formal production stage quote'):
                self.resolve_formal(arbitration, **options)
        changed = self.formal_attempt({**scope, 'scope_sha256': '9' * 64}, 'arbitration')
        with self.assertRaisesRegex(ValueError, 'does not match the current production scope'):
            self.resolve_formal(changed)
        self.message('new-current-input', 'DO: Include the newly requested section.', action='continue')
        with self.assertRaisesRegex(ValueError, 'must use a current production scope'):
            self.resolve_formal(arbitration)
        self.message('revised-u0', 'DO: Replace the artifact with a new one.', action='revise')
        with self.assertRaisesRegex(ValueError, 'material task revision'):
            self.resolve_formal(arbitration)


if __name__ == '__main__':
    unittest.main()
