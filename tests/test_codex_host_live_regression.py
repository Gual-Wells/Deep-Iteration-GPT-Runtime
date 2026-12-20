"""Replay observed host failures without a paid provider or private transcripts."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from runtime import codex_governance as governance, codex_live as live, codex_live_host as host
from runtime import codex_consult as consult
from runtime.codex_collaboration import SONNET_5_5
from runtime.codex_return import close_return, response_body, return_status
import test_codex_governed_generation as governed_fixtures
import test_codex_production_interop as provider_fixtures
from tools.codex_host import select_executor


PIN = '6.1.0@' + 'a' * 40
OLD_PIN = '3.1.0@' + 'b' * 40
ROOT = Path(__file__).resolve().parents[1]
FIRST = '第一段先到达，保持原有标点与换行。\nLead paragraph before the provider finishes.\n\n'
LAST = '第二段是原文。\n尾行保持 ASCII and 中文 exactly。\n'


class HeldProvider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _frame(self, payload):
        self.wfile.write(('data: ' + json.dumps(payload, ensure_ascii=False) + '\n\n').encode())
        self.wfile.flush()

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(request)
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        if getattr(self.server, 'hidden_only', False):
            self._frame({'id': 'test-empty-public', 'model': request['model'], 'choices': [{'index': 0,
                         'delta': {'reasoning': 'PRIVATE_FIXTURE_TEXT'}, 'finish_reason': 'length'}],
                         'usage': {'cost': .002, 'completion_tokens': 100}})
            self.wfile.write(b'data: [DONE]\n\n')
            return
        self._frame({'id': 'test-host-stream', 'model': request['model'], 'choices': [{'index': 0,
                     'delta': {'content': FIRST, 'reasoning': 'PRIVATE_FIXTURE_TEXT'}}]})
        if not self.server.finish_gate.wait(10):
            return
        self._frame({'choices': [{'index': 0, 'delta': {'content': LAST}}]})
        self._frame({'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}],
                     'usage': {'cost': .002, 'prompt_tokens': 20, 'completion_tokens': 30}})
        self.wfile.write(b'data: [DONE]\n\n')


class HostLiveRegressionTests(unittest.TestCase):
    setUp = provider_fixtures.ProductionInteropTests.setUp
    task = provider_fixtures.ProductionInteropTests.task
    file = provider_fixtures.ProductionInteropTests.file
    send = provider_fixtures.ProductionInteropTests.send
    facts = provider_fixtures.ProductionInteropTests.facts
    stop_server = provider_fixtures.ProductionInteropTests.stop_server
    commission = governed_fixtures.GovernedExecutionTests.commission
    work = governed_fixtures.GovernedExecutionTests.work
    record = governed_fixtures.GovernedExecutionTests.record

    def _begin(self, *, with_external=True, features='N=1,F=0', purpose='research'):
        governed_fixtures.GovernedExecutionTests.task(self, '(0,Claude=0.6,' + features + ')', pin=PIN)
        jobs = [{'id': 'author', 'layer': 'CONTENT', 'model': SONNET_5_5,
                 'coordinator': 'coordinator', 'context': 'independent-coordination',
                 'dispatch_ref': 'actual-fixture-dispatch', 'scope': 'Produce the bounded draft'}] if with_external else []
        plan = governed_fixtures.assessment(D=['Test the actual alternative'] if 'D=1' in features else [])
        plan['assessment']['boundary'] = {'quote': 'Resolve the assigned task.', 'result': 'Fixture outcome'}
        sessions = self.folder / 'host-sessions'
        sessions.mkdir()
        self.transcript = sessions / 'rollout-actual.jsonl'
        self._append({'type': 'session_meta', 'payload': {'id': 'fixture-session'}})
        host.bind(self.root, session_id='fixture-session', transcript=self.transcript, sessions=sessions)

        if jobs:
            jobs[0]['purpose'] = purpose
            self._worker('actual-fixture-dispatch', 'coordinator', 'coordinator', 'independent-coordination', 'author')
        governance.configure(self.root, {**plan, 'collaborations': jobs})
        self.commission()
        self.line()

    def _worker(self, ref, role, actor, context, work, result=None):
        meta = json.loads((self.root / 'session.json').read_bytes())
        record = {'type': 'digr_worker_dispatched' if result is None else 'digr_worker_returned',
                  'dispatch_ref': ref, 'task_uuid': meta['task_uuid'], 'P_run': PIN, 'role': role,
                  'actor': actor, 'context': context, 'work': work}
        if result is not None:
            record['result_sha256'] = sha256(result.encode()).hexdigest()
        self._append({'type': 'event_msg', 'payload': record})

    def line(self):
        from runtime.codex_session import create_line
        create_line(self.root, 'M01', owner='Main')

    def _candidate(self, body='The requested result.', line='M01'):
        from runtime.codex_session import update_line
        filename = self.work('candidate-' + line + '.md', body)
        return update_line(self.root, line, candidate=self.root / filename, content_status='FINAL',
                           responsibility_status='COMPLETE', next_action='Submit the actual result',
                           decision_token=governance.status(self.root)['line_tokens'][line])

    def seal(self):
        self._candidate()
        return governed_fixtures.GovernedExecutionTests.seal(self)

    def _append(self, item):
        with self.transcript.open('ab') as stream:
            stream.write((json.dumps(item, ensure_ascii=False) + '\n').encode())

    def _visible(self, message, *, role='assistant', phase='commentary'):
        self._append({'type': 'response_item', 'timestamp': datetime.now(timezone.utc).isoformat(),
                      'payload': {'type': 'message', 'role': role, 'phase': phase,
                                  'content': [{'type': 'output_text', 'text': message}]}})

    def _publish(self, offer):
        self._visible(offer['message'])
        synced = host.sync(self.root)
        self.assertEqual(synced['state'], 'HOST_COMMENTARY_VERIFIED')
        return synced['publication']

    def _drain(self):
        result = []
        while (value := host.next_batch(self.root)).get('offer'):
            offer = value['offer']
            result.append({**offer, 'observed': self._publish(offer)})
        return result

    def _prepare(self):
        consult.prepare_request(self.root, input_path=self.redeliberation, exchange_id='author',
                                model=SONNET_5_5, guidance=True, max_tokens=100)

    def _apply_author(self):
        governance.operate(self.root, 'resolve-collaboration', {'id': 'author', 'actor': 'Main',
            'exchange_id': 'author', 'outcome': 'adopted', 'effect': 'Main adopts the checked draft.'})
        self.record('N', 'actual-work')

    def test_first_public_chunk_arrives_before_terminal_and_recovers_remaining_original(self):
        self._begin()
        self._prepare()
        with self.assertRaisesRegex(ValueError, 'initial live work'):
            consult.call_once(self.root, 'author', facts={**self.facts(), 'model': SONNET_5_5},
                              ceiling_usd=.2, config_path=self.config)
        self.assertEqual(self.server.requests, [])
        initial = self._drain()
        self.assertTrue(any('DIGR INIT OK' in row['message'] for row in initial))
        self.assertTrue(any('当前委托' in row['message'] for row in initial))
        self.server.finish_gate = Event()
        self.server.RequestHandlerClass = HeldProvider
        config = json.loads(self.config.read_text(encoding='utf-8'))
        self.config.write_text(json.dumps({**config, 'timeout_seconds': 12}), encoding='utf-8')
        with ThreadPoolExecutor(max_workers=1) as executor:
            call = executor.submit(self.send, 'author', SONNET_5_5)
            raw_parts = []
            try:
                while not raw_parts:
                    observed = host.next_batch(self.root, wait=3)
                    if call.done():
                        self.fail(f'The provider ended before its first public chunk was verified: {call.result()}')
                    self.assertIn('offer', observed)
                    offer = observed['offer']
                    batch = live._json(self.root / 'live/deliveries' / (offer['delivery_id'] + '.json'))
                    self.assertEqual(host.next_batch(self.root)['offer'], offer)
                    published = self._publish(offer)
                    self.assertFalse(published['after_terminal'])
                    raw_parts.extend(part['text'] for part in batch['segments'] if part['public_original'])
                    self.assertFalse(call.done())
            finally:
                self.server.finish_gate.set()
            self.assertEqual(call.result(timeout=13)['exchange']['public_status'], 'COMPLETE')
        # Keep the acknowledged prefix and the actual persisted public result.
        event_file = self.root / 'consult/exchanges/author/public.events.jsonl'
        events = event_file.read_bytes().splitlines(keepends=True)
        self.assertEqual(json.loads(events[-2])['text'], LAST)
        event_file.write_bytes(b''.join(events[:-2]) + b'{"event":')
        self._apply_author()
        sealed = self.seal()
        self.assertEqual(sealed['current_receipt'], 'READY_UNCLOSED')
        self.assertTrue(sealed['live_delivery']['pending'])
        with self.assertRaisesRegex(ValueError, 'pending live work'):
            response_body(self.root)
        with self.assertRaisesRegex(ValueError, 'pending live work'):
            close_return(self.root, reason='Pending raw tail regression')
        self.assertEqual(sealed['live_delivery']['terminal_missing'], ['author'])
        self.assertEqual(host.recover_exchange(self.root, 'author')['characters'], len(LAST))
        self.assertEqual(host.recover_exchange(self.root, 'author')['state'], 'TERMINAL_ALREADY_PRESENT')
        received = self._drain()
        for offer in received:
            if offer['source'] == 'public-author':
                batch = live._json(self.root / 'live/deliveries' / (offer['delivery_id'] + '.json'))
                raw_parts.extend(part['text'] for part in batch['segments'] if part['public_original'])
                self.assertTrue(offer['observed']['after_terminal'])
        self.assertTrue(any(row['catch_up'] for row in received))
        self.assertEqual(''.join(raw_parts), FIRST + LAST)
        self.assertTrue(all('PRIVATE_FIXTURE_TEXT' not in row['message'] for row in initial + received))
        self.assertIn('The requested result.', response_body(self.root))
        closed = close_return(self.root, reason='The actual host published all batches')
        self.assertEqual((closed['current_receipt'], closed['receipt']), ('CLOSED', sealed['receipt']))
        live.pending(self.root, reader='read-only-audit', exchange_id='author')
        self.assertEqual(return_status(self.root)['current_receipt'], 'CLOSED')
        self.assertEqual(len(self.server.requests), 1)

    def test_isolated_editor_request_and_main_rejection(self):
        from runtime.codex_presentation import compare
        self._begin(purpose='editor', features='F=0')
        self._candidate()
        consult.prepare_request(self.root, input_path=self.root / 'candidate-M01.md',
                                exchange_id='author', model=SONNET_5_5, guidance=True, max_tokens=100)
        self._drain()
        self.server.finish_gate = Event()
        self.server.finish_gate.set()
        self.server.RequestHandlerClass = HeldProvider
        self.assertEqual(self.send('author', SONNET_5_5)['exchange']['public_status'], 'COMPLETE')
        self.assertEqual(self.server.requests[-1]['messages'][1]['content'], 'The requested result.')
        self.assertFalse(compare(self.root,'author')['applied'])
        self.assertEqual(governance.collaboration_status(self.root)['scopes']['author']['next_action'],
                         'MAIN_COMPARES_PUBLIC_WORDING')
        governance.operate(self.root, 'resolve-collaboration', {'id':'author','actor':'Main',
            'exchange_id':'author','outcome':'declined','effect':'Keep the original condition.'})
        sealed = governed_fixtures.GovernedExecutionTests.seal(self)
        self.assertFalse(sealed['can_close'])
        self._drain()
        self.assertIn('The requested result.', response_body(self.root))
        self.assertNotIn(FIRST, response_body(self.root))

    def test_native_start_challenge_return_and_main_decision_survive_interrupted_publication(self):
        self._begin(with_external=False, features='N=1,D=1,F=0')
        governance.operate(self.root, 'start', {'line': 'M01', 'kind': 'N', 'id': 'main-proof',
                                               'actor': 'Main', 'question': 'Deduce the bound from the real case.'})
        self._worker('worker-return-1', 'D', 'challenger', 'separate', 'M01:D:rival')
        governance.operate(self.root, 'dispatch', {'line': 'M01', 'kind': 'D', 'id': 'rival',
            'actor': 'challenger', 'context': 'separate', 'formation': 'independent',
            'dispatch_ref': 'worker-return-1', 'question': 'Find the decisive counterexample.'})
        self._worker('worker-return-1', 'D', 'challenger', 'separate', 'M01:D:rival', 'A measured result for rival')
        self.record('D', 'rival', actor='challenger')
        governance.operate(self.root, 'apply', {'line': 'M01', 'kind': 'D', 'id': 'rival', 'actor': 'Main',
            'evidence': self.work('decision.md'), 'effect': 'Keep the new boundary in the adopted proof.'})
        self.record('N', 'main-proof')
        sealed = self.seal()
        first = host.next_batch(self.root)['offer']
        with self.assertRaisesRegex(ValueError, 'bound host commentary'):
            live.acknowledge(self.root, first['delivery_id'], evidence_ref='arbitrary text')
        self._visible(first['message'], role='user')
        self._visible(first['message'], phase='final_answer')
        self.assertEqual(host.sync(self.root)['state'], 'AWAITING_COMMENTARY')
        self.assertEqual(return_status(self.root)['current_receipt'], 'READY_UNCLOSED')
        self.assertFalse(return_status(self.root)['can_close'])
        # An actual host append can be interrupted mid-event. Resume from the same offer.
        item = {'type': 'response_item', 'timestamp': datetime.now(timezone.utc).isoformat(),
                'payload': {'type': 'message', 'role': 'assistant', 'phase': 'commentary',
                            'content': [{'type': 'output_text', 'text': first['message']}]}}
        encoded = (json.dumps(item, ensure_ascii=False) + '\n').encode()
        with self.transcript.open('ab') as stream:
            stream.write(encoded[:50])
        self.assertEqual(host.sync(self.root)['state'], 'AWAITING_COMMENTARY')
        with self.transcript.open('ab') as stream:
            stream.write(encoded[50:])
        self.assertEqual(host.sync(self.root)['state'], 'HOST_COMMENTARY_VERIFIED')
        self.assertEqual(host.sync(self.root)['state'], 'IDLE')
        published = first['message'] + ''.join(row['message'] for row in self._drain())
        for expected in ('▶ 开始', 'challenger', '↩ 返回', '◆ 主线处理', 'Keep the new boundary', '✓ 完成'):
            self.assertIn(expected, published)
        closed = close_return(self.root, reason='Actual native stages were observed')
        self.assertEqual((closed['current_receipt'], closed['receipt']), ('CLOSED', sealed['receipt']))

    def test_reasoning_only_termination_is_visible_and_cannot_be_adopted(self):
        self._begin()
        self._drain()
        self._prepare()
        self.server.RequestHandlerClass = HeldProvider
        self.server.hidden_only = True
        actual = self.send('author', SONNET_5_5)['exchange']
        self.assertEqual((actual['http_status'], actual['finish_reason'], actual['public_status']),
                         (200, 'length', 'ABSENT'))
        decision = {'id': 'author', 'actor': 'Main', 'exchange_id': 'author',
                    'outcome': 'adopted', 'effect': 'Use the unreturned result'}
        with self.assertRaisesRegex(ValueError, 'incomplete collaborator'):
            governance.operate(self.root, 'resolve-collaboration', decision)
        governance.operate(self.root, 'resolve-collaboration', {**decision, 'outcome': 'blocked',
                           'effect': 'Public response absent. Continue in the original Main scope.'})
        self.record('N', 'actual-work')
        self.seal()
        self.assertFalse(return_status(self.root)['can_close'])
        public = ''.join(row['message'] for row in self._drain())
        self.assertIn('未取得公开正文', public)
        self.assertNotIn('PRIVATE_FIXTURE_TEXT', public)
        self.assertEqual(close_return(self.root, reason='Actual refusal and Main result were presented')['current_receipt'],
                         'CLOSED')

    def test_user_stop_takes_priority_even_without_publishing_pending_work(self):
        self._begin(with_external=False)
        stopped = close_return(self.root, reason='Fixture user stop', outcome='STOPPED')
        self.assertEqual(stopped['lifecycle_status'], 'STOPPED')
        self.assertTrue(stopped['live_delivery']['pending'])

    def test_observer_receives_only_new_public_main_actions_without_advancing_delivery(self):
        self._begin(with_external=False, features='N=1,D=1,F=0')
        first = host.observe_main(self.root, limit=1)
        self.assertEqual(len(first['events']), 1)
        governance.operate(self.root, 'start', {'line': 'M01', 'kind': 'N', 'id': 'analysis',
                                               'actor': 'Main', 'question': 'a' * 1000})
        self._worker('actual-worker', 'D', 'challenger', 'separate', 'M01:D:alternate')
        governance.operate(self.root, 'dispatch', {'line': 'M01', 'kind': 'D', 'id': 'alternate',
                           'actor': 'challenger', 'context': 'separate', 'formation': 'independent',
                           'dispatch_ref': 'actual-worker', 'question': 'Check the proposed boundary.'})
        self._worker('actual-worker', 'D', 'challenger', 'separate', 'M01:D:alternate', 'Independent worker content')
        self.record('D', 'alternate', actor='challenger', result='Independent worker content')
        governance.operate(self.root, 'apply', {'line': 'M01', 'kind': 'D', 'id': 'alternate', 'actor': 'Main',
                             'evidence': self.work('main-applied.md'), 'effect': 'Main retains the verified boundary.'})
        self._visible('PRIVATE_CONVERSATION_OUTSIDE_OBSERVER')
        exchange = self.root / 'consult/exchanges/other'
        exchange.mkdir(parents=True)
        (exchange / 'public.events.jsonl').write_text(json.dumps({'event': 'public_delta', 'exchange_id': 'other',
                      'text': 'EXTERNAL_ORIGINAL_OUTSIDE_OBSERVER'}) + '\n', encoding='utf-8')
        command = [sys.executable, '-B', str(ROOT / 'tools/codex.py'), 'live', 'observe', '--root', str(self.root),
                   '--cursor', json.dumps(first['cursor'])]
        child = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', check=True)
        rest = json.loads(child.stdout)
        self.assertTrue(all(event['actor'] == 'Main' for event in rest['events']))
        self.assertTrue(any('Check the proposed boundary.' in event['public_summary'] for event in rest['events']))
        self.assertEqual(''.join(e['public_summary'] for e in rest['events'] if e['unit'] == 'analysis'), 'a' * 1000)
        self.assertTrue(any(event['stage'] == 'HANDLED' and event['kind'] == 'D' for event in rest['events']))
        self.assertTrue(any(event['stage'] == 'START' and event['summary_truncated'] for event in rest['events']))
        self.assertNotIn(first['events'][0]['operation_id'], [event['operation_id'] for event in rest['events']])
        for withheld in ('Independent worker content', 'EXTERNAL_ORIGINAL_OUTSIDE_OBSERVER',
                         'PRIVATE_CONVERSATION_OUTSIDE_OBSERVER'):
            self.assertNotIn(withheld, child.stdout)
        self.assertEqual(host.observe_main(self.root, cursor=rest['cursor'])['events'], [])
        self.assertFalse((self.root / 'live/deliveries').exists())
        self.assertFalse((self.root / 'live/host/offer.json').exists())
        self.assertFalse((self.root / 'live/cursors').exists())
        with self.assertRaisesRegex(ValueError, 'another task'):
            host.observe_main(self.root, cursor={**rest['cursor'], 'task_uuid': 'different-task'})


class ExactExecutorTests(unittest.TestCase):
    def test_exact_registry_and_bytes_gate_precede_a_legacy_process(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'installed'
            (old / 'tools').mkdir(parents=True)
            (old / 'codex').mkdir()
            cli = old / 'tools/codex.py'
            cli.write_bytes(b'print("LEGACY EXECUTOR STARTED")\n')
            (old / 'codex/VERSION').write_bytes(b'3.1.0\n')
            (old / 'codex/manifest.json').write_bytes(b'{"version":"3.1.0"}\n')
            tree = 'f' * 40
            files = {name: {'sha256': sha256((old / name).read_bytes()).hexdigest()} for name in
                     ('tools/codex.py', 'codex/VERSION', 'codex/manifest.json')}
            inventory = old / 'installed-files.json'
            inventory.write_text(json.dumps({'source_commit': OLD_PIN.split('@')[1], 'source_tree': tree,
                                             'files': files}), encoding='utf-8')
            row = {'version': '3.1.0', 'source_commit': OLD_PIN.split('@')[1], 'source_tree': tree,
                   'root': str(old), 'cli': str(cli), 'file_manifest': str(inventory),
                   'file_manifest_sha256': sha256(inventory.read_bytes()).hexdigest()}
            registry = root / 'toolchain.json'
            registry.write_text(json.dumps(row), encoding='utf-8')
            self.assertEqual(select_executor(registry, OLD_PIN)['P_run'], OLD_PIN)
            command = [sys.executable, '-B', str(ROOT / 'tools/codex.py'), 'host', 'run', '--registry', str(registry)]
            mismatched = subprocess.run([*command, '--pin', PIN, '--', 'consult', 'call'],
                                        capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(mismatched.returncode, 2)
            self.assertIn('No verified exact executor', mismatched.stderr)
            self.assertNotIn('LEGACY EXECUTOR STARTED', mismatched.stdout)
            older = subprocess.run([*command, '--pin', OLD_PIN, '--', 'task', 'create', '--p-run', PIN],
                                  capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(older.returncode, 2)
            self.assertIn('differs', older.stderr)
            live_command = subprocess.run([*command, '--pin', OLD_PIN, '--', 'profile', 'check'],
                                          capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(live_command.returncode, 0, live_command.stderr)
            self.assertIn('LEGACY EXECUTOR STARTED', live_command.stdout)
            # Actual L3 and early L4 installations used an ordered array of file records.
            rows = [{'path': k, **v, 'bytes': (old / k).stat().st_size} for k, v in files.items()]
            def replace_inventory(entries):
                inventory.write_text(json.dumps({'source_commit': OLD_PIN.split('@')[1], 'source_tree': tree,
                                                  'files': entries}), encoding='utf-8')
                row['file_manifest_sha256'] = sha256(inventory.read_bytes()).hexdigest()
                registry.write_text(json.dumps(row), encoding='utf-8')
            replace_inventory(rows)
            self.assertEqual(select_executor(registry, OLD_PIN)['P_run'], OLD_PIN)
            replace_inventory([*rows, rows[0]])
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                select_executor(registry, OLD_PIN)
            replace_inventory([*rows, {**rows[0], 'path': '../elsewhere'}])
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                select_executor(registry, OLD_PIN)
            replace_inventory(rows)
            cli.write_bytes(b'print("different executable")\n')
            with self.assertRaisesRegex(ValueError, 'bytes changed'):
                select_executor(registry, OLD_PIN)
