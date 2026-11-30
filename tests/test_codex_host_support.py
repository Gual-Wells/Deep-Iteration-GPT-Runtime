"""Two-layer Codex delegation with actual source-bound continuations; no paid calls."""
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch

import test_codex_consult_budget as budget_fixture
import test_codex_council_work as council_fixture
import test_codex_council as council_base
import test_codex_production as production_fixture
from runtime import codex_collaboration as collaboration, codex_consult as consult
from runtime import codex_council as council, codex_council_work as work
from runtime import codex_host_support as support, codex_production as production
from runtime.codex_session import create_session
from tools.codex_consult import main as cli

PIN = '2.4.2@' + 'a' * 40


class HostSupportTests(unittest.TestCase):
    file = budget_fixture.LayeredBudgetTests.file
    task = budget_fixture.LayeredBudgetTests.task
    fixture_return = production_fixture.ProductionRecordTests.fixture_return

    def setUp(self):
        budget_fixture.LayeredBudgetTests.setUp(self)
        self.root, self.session = self.task('support', 'DIGR(Claude,Gemini,Grok): Produce a result', pin=PIN)

    def prepare(self, identity, model, **kwargs):
        return consult.prepare_request(self.root, input_path=self.work, exchange_id=identity,
                                       model=model, guidance=True, max_tokens=100, **kwargs)

    def test_role_prompts_and_frozen_history(self):
        for model in collaboration.external_models(PIN).values():
            one = consult._model_system(PIN, model, 'council_member')
            two = consult._model_system(PIN, model)
            paper = consult._paper_system('0.5.4', model, p_run=PIN)
            u0 = consult._model_system(PIN, model, 'council_member',
                council_scope={'purpose': collaboration.FOUNDATION_INTENT_PURPOSE})
            for prompt in (one, two, paper, u0):
                self.assertIn('GPT-6.2 Sol Max', prompt)
                self.assertIn('proactively', prompt)
                self.assertIn('[[CODEX NATIVE WORK]]', prompt)
                self.assertIn('not a guarantee of unlimited', prompt)
            self.assertIn('lead consultation', one)
            self.assertIn('lead the assigned core complex work', two)
            self.assertNotIn('issue engineering work orders', paper)
            self.assertNotIn('Do not request delegated work', u0)
        old = '2.4.1@' + 'b' * 40
        self.assertNotIn('GPT-6.2 Sol Max', consult._model_system(old, consult.DEFAULT_MODEL))
        self.assertIn('issue engineering work orders', consult._paper_system('0.5.4', p_run=old))

    def test_each_model_gets_its_own_requests_and_exact_actual_returns(self):
        for index, model in enumerate(collaboration.external_models(PIN).values()):
            identity = f'parent-{index}'
            self.prepare(identity, model)
            body = council_fixture.request_work('Implement and check the alternative ' + model)
            self.fixture_return(identity, body)
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(cli(['work', '--root', str(self.root), '--exchange-id', identity]), 0)
            found = json.loads(stream.getvalue())
            work_id, = found['jobs']
            output = self.file(f'result-{index}.txt', 'Actual implementation result.\nR=2\n')
            source = self.file(f'source-{index}.txt', 'Actual source equation R=2.\n')
            returned = self.file(f'return-{index}.json', json.dumps({work_id: {
                'outcome': 'COMPLETE', 'output': output.name, 'sources': [source.name]}}))
            follow = f'follow-{index}'
            self.prepare(follow, model, continue_from=identity, work_return_path=returned)
            _, attempt, request = consult._load(self.root, follow)
            self.assertEqual(request['messages'][-2], {'role': 'assistant', 'content': body})
            self.assertIn(source.read_bytes().decode('utf-8'), request['messages'][-1]['content'])
            self.assertIn(output.read_bytes().decode('utf-8'), request['messages'][-1]['content'])
            support.verify_return(self.root, attempt, request)
            output.write_bytes(b'Changed after snapshot')
            support.verify_return(self.root, attempt, request)
            request['messages'][-1]['content'] += 'tampered'
            with self.assertRaisesRegex(ValueError, 'snapshot'):
                support.verify_return(self.root, attempt, request)
            request['messages'][-1]['content'] = request['messages'][-1]['content'][:-8]
            self.fixture_return(identity, 'Changed original public request')
            with self.assertRaisesRegex(ValueError, 'originating'):
                support.verify_return(self.root, attempt, request)

    def test_mismatched_identity_partial_and_forged_ids_do_not_create_work(self):
        model = collaboration.GEMINI_NEON
        self.prepare('parent', model)
        body = council_fixture.request_work('Search originals')
        for status, observed in [('PARTIAL', model), ('COMPLETE', collaboration.GROK_4_7)]:
            self.fixture_return('parent', body, public_status=status, model=observed)
            self.assertEqual(support.discover(self.root, 'parent')['jobs'], {})
        self.fixture_return('parent', body, model=collaboration.OPENROUTER_SNAPSHOTS[model])
        identity, = support.discover(self.root, 'parent')['jobs']
        result = self.file('unavailable.md', 'Search blocked by missing source access.')
        manifest = self.file('result.json', json.dumps({identity: {
            'outcome': 'UNAVAILABLE', 'output': str(result), 'sources': []}}))
        with self.assertRaisesRegex(ValueError, 'same requesting model'):
            self.prepare('wrong-model', collaboration.GROK_4_7, continue_from='parent', work_return_path=manifest)
        self.prepare('unavailable', model, continue_from='parent', work_return_path=manifest)
        manifest.write_text(json.dumps({'invented': {'outcome': 'COMPLETE', 'output': str(result), 'sources': []}}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'actual public work IDs'):
            self.prepare('forged', model, continue_from='parent', work_return_path=manifest)

    def test_support_only_return_cannot_be_adopted_as_finished_production(self):
        scope = self.file('scope.md', 'Produce the assigned result')
        production.start(self.root, 'p', scope_path=scope, actor='native', dispatch_ref='actual-dispatch')
        consult.prepare_request(self.root, input_path=self.work, exchange_id='candidate',
                                production_id='p', max_tokens=100)
        self.fixture_return('candidate', council_fixture.request_work('Implement the result'))
        native = self.file('native.md', 'Native complete candidate')
        production.submit_native(self.root, 'p', actor='native', output_path=native, return_ref='actual-return')
        with self.assertRaisesRegex(ValueError, 'still requests Codex support'):
            consult.prepare_request(self.root, input_path=self.work, exchange_id='review', production_id='p',
                production_stage='arbitration', candidate_exchange='candidate', max_tokens=100)
        identity, = support.discover(self.root, 'candidate')['jobs']
        result = self.file('implemented.md', 'Actual implemented result with checks')
        manifest = self.file('implemented.json', json.dumps({identity: {
            'outcome': 'COMPLETE', 'output': str(result), 'sources': []}}))
        consult.prepare_request(self.root, input_path=self.work, exchange_id='complete-candidate',
            production_id='p', continue_from='candidate', work_return_path=manifest, max_tokens=100)
        self.fixture_return('complete-candidate', 'Complete candidate based on the actual support work.')
        consult.prepare_request(self.root, input_path=self.work, exchange_id='complete-review',
            production_id='p', production_stage='arbitration', candidate_exchange='complete-candidate', max_tokens=100)

    def test_partial_work_returns_keep_unreturned_jobs_in_the_continuing_history(self):
        model = collaboration.GEMINI_NEON
        self.prepare('original', model)
        body = ('Two useful investigations.\n[[CODEX NATIVE WORK]]\n' + json.dumps([
            {'work': 'Search originals', 'informs': 'Evidence'},
            {'work': 'Implement comparison', 'informs': 'Feasibility'}]) + '\n[[END CODEX NATIVE WORK]]')
        self.fixture_return('original', body)
        first, second = support.discover(self.root, 'original')['jobs']
        result = self.file('actual.md', 'Actual returned result')
        manifest = self.file('first-return.json', json.dumps({first: {
            'outcome': 'COMPLETE', 'output': str(result), 'sources': []}}))
        self.prepare('continued', model, continue_from='original', work_return_path=manifest)
        self.fixture_return('continued', 'Continue the second investigation; the first result improves my route.')
        self.assertEqual(set(support.discover(self.root, 'continued')['jobs']), {second})
        manifest.write_text(json.dumps({second: {'outcome': 'COMPLETE', 'output': str(result), 'sources': []}}), encoding='utf-8')
        self.prepare('final', model, continue_from='continued', work_return_path=manifest)
        _, attempt, request = consult._load(self.root, 'final')
        support.verify_return(self.root, attempt, request)
        self.fixture_return('final', 'Complete integrated result.')
        self.assertEqual(support.discover(self.root, 'final')['jobs'], {})


class CouncilHostSupportTests(unittest.TestCase):
    stop_server = council_base.CouncilRuntimeTests.stop_server
    file = council_base.CouncilRuntimeTests.file
    facts = council_base.CouncilRuntimeTests.facts
    jobs = council_base.CouncilRuntimeTests.jobs
    task = council_fixture.CouncilNativeWorkTests.task
    run_prepared = council_fixture.CouncilNativeWorkTests.run_prepared
    dispatch = council_fixture.CouncilNativeWorkTests.dispatch
    foundation_intent_task = council_base.CouncilRuntimeTests.foundation_intent_task

    def setUp(self):
        council_base.CouncilRuntimeTests.setUp(self)
        self.root = self.task('new-support', allow=False, pin=PIN)
        self.server.RequestHandlerClass = council_fixture.WorkHandler
        self.server.answer = lambda request: ('A complete revised public opinion.' if
            'ROUND: NATIVE_WORK_RETURN' in request['messages'][-1]['content'] else
            council_fixture.request_work('Retrieve evidence for ' + request['model']))
        self.server.cost = .001

    def test_three_first_layer_models_request_and_receive_work(self):
        council.create_council(self.root, council_id='one', native_actors=['native-1'],
                               first_opinion='Which direction should Codex take?')
        first = council.prepare_round(self.root, 'one', max_tokens=100)
        self.run_prepared(first)
        jobs = council.read_native_work(self.root, 'one', actor='Main')['jobs']
        self.assertEqual(len(jobs), 3)
        for identity, job in jobs.items():
            output = self.file(identity + '.txt', 'Actual source evidence ' + identity)
            council.submit_native_work(self.root, 'one', actor='Main', work_id=identity, output_path=output)
        returned = council.prepare_round(self.root, 'one', kind=work.ROUND_KIND, max_tokens=100)
        final = self.run_prepared(returned)
        self.assertEqual(len(self.server.requests), 6)
        self.assertEqual(final['phase'], 'INITIAL')  # Independent native initial work is still pending.
        for request in self.server.requests[3:]:
            self.assertIn('Actual source evidence', request['messages'][-1]['content'])
            self.assertIn(request['model'], request['messages'][-2]['content'])

    def test_u0_can_receive_its_requested_factual_support(self):
        self.foundation_intent_task('u0-support', '(U=1):', version='2.4.2')
        council.create_council(self.root, council_id='u0-0', native_actors=['native-1'], foundation_intent=True)
        first = council.prepare_round(self.root, 'u0-0', max_tokens=100)
        council.run_round(self.root, 'u0-0', round_id=1, jobs=self.jobs(first))
        jobs = council.read_native_work(self.root, 'u0-0', actor='Main')['jobs']
        self.assertEqual(len(jobs), 3)
        for identity in jobs:
            council.submit_native_work(self.root, 'u0-0', actor='Main', work_id=identity,
                output_path=self.file(identity + '.txt', 'Actual factual clarification'))
        returned = council.prepare_round(self.root, 'u0-0', kind=work.ROUND_KIND, max_tokens=100)
        planned = self.jobs(returned)
        with patch('runtime.codex_consult_budget.claude_council_quote', return_value={}) as quote:
            origin, _ = council.automatic_round_plan(self.root, 'u0-0', round_id=2,
                split_paths={key: value['split_path'] for key, value in planned.items()}, config_path=self.config)
        self.assertEqual(origin, 'foundation_intent_quote')
        self.assertEqual(quote.call_count, 3)
        council.run_round(self.root, 'u0-0', round_id=2, jobs=planned)
        self.assertEqual(len(self.server.requests), 6)
        self.assertEqual(council.read_native_work(self.root, 'u0-0', actor='Main')['jobs'], {})


if __name__ == '__main__':
    unittest.main()
