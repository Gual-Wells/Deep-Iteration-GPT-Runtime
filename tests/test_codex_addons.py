"""Offline end-to-end add-on fixtures. No wallet, SSH or live cloud commands."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from addons.vultr import client, leases, jobs
from runtime.codex_addons import catalog, check, ROOT
from runtime.codex_governance import configure, preview
from runtime.codex_return import return_status
from tools import codex_vultr as cli
import test_codex_autonomy as fixtures


class Cloud:
    def __init__(self):
        self.servers = {}
        self.ncreate = 0
        self.ndelete = 0
        self.lost = False
        self.rate = '.19'

    def headroom(self):
        return Decimal(2)

    def ssh_key(self):
        return 'registered'

    def rows(self, path, key, public=False):
        if path == 'instances':
            return list(self.servers.values())
        assert public and key == 'plans'
        return [dict(id='cpu-8', ram=16384, vcpu_count=8, type='vx1', hourly_cost='.10',
                     location_cost={'sea': {'hourly_cost': self.rate}}),
                dict(id='vcg-test', type='vcg', ram=32768, vcpu_count=4, gpu_vram_gb=16,
                     hourly_cost='1.2', locations=[])]

    def instance(self, uid):
        return self.servers.get(uid)

    def call(self, path, *, method='GET', payload=None, public=False):
        if path == 'regions/sea/availability':
            return {'available_plans':['cpu-8','vcg-test','vcg-unknown']}
        if method == 'POST':
            assert path == 'instances' and not public and payload['sshkey_id'] == ['registered']
            self.ncreate += 1
            item = dict(payload, id='resource', main_ip='8.8.8.8', status='active')
            self.servers['resource'] = item
            if self.lost:
                raise client.ProviderError('interrupted')
            return {'instance':item}
        assert path == 'instances/resource' and method == 'DELETE'
        self.ndelete += 1
        del self.servers['resource']
        return {}


class Addons(unittest.TestCase):
    begin = fixtures.AutonomousPlan.begin
    _append = fixtures.AutonomousPlan._append

    def setUp(self):
        fixtures.AutonomousPlan.setUp(self)
        env = patch.dict(os.environ, CODEX_HOME=str(self.folder))
        env.start()
        self.addCleanup(env.stop)
        (self.folder/'digr-codex').mkdir()
        self.begin('0',False)
        self.info = leases.task_info(self.root)
        self.cloud = Cloud()
        self.offer = client.quote(self.cloud,region='sea',minutes=50)

    def reserve(self, slot='main', cap='1', free='2'):
        return leases.reserve(self.info,slot,self.offer,2284,cap,Decimal(free))

    def test_available_without_keyword_or_paid_action(self):
        check(ROOT)
        self.assertEqual(preview(self.root)['addons'], catalog())
        draft = configure(self.root, fixtures.six.plan(), preview_only=True)
        self.assertEqual(draft['addons'], catalog())
        self.assertEqual(len(draft['addons']), 5)
        self.assertFalse((self.root/leases.MARKER).exists())
        self.assertFalse(list((self.folder/'digr-codex').iterdir()))

    def test_installed_catalog_is_required_for_full_distribution(self):
        with self.assertRaisesRegex(ValueError,'Missing DIGR add-on catalog'):
            check(self.folder)

    def test_regional_rate_gpu_and_missing_price(self):
        self.assertEqual(self.offer['compute_estimate_usd'], '0.19')
        self.assertEqual(client.quote(self.cloud,region='sea',minutes=61)['compute_estimate_usd'],'0.38')
        gpu = client.offers(self.cloud,region='sea',minutes=30,gpu=True)
        self.assertEqual(gpu['priced'][0]['plan'],'vcg-test')
        self.assertEqual(gpu['available_without_price'], ['vcg-unknown'])
        with self.assertRaisesRegex(ValueError,'matching API price'):
            client.quote(self.cloud,region='sea',plan='vcg-unknown',minutes=30)
        self.assertEqual(self.cloud.ncreate,0)

    def test_budget_pending_and_same_slot(self):
        for cap,free in (('0.1','2'),('1','0.18')):
            with self.assertRaises(ValueError):
                self.reserve(cap=cap,free=free)
        self.reserve()
        with self.assertRaisesRegex(ValueError,'Existing lease'):
            self.reserve()
        with self.assertRaisesRegex(ValueError,'cumulative'):
            self.reserve('another','.3')
        with self.assertRaisesRegex(ValueError,'reservations'):
            self.reserve('another','2','.30')

    def test_race_reserves_only_once(self):
        def place(_):
            try:
                return self.reserve()
            except ValueError:
                return None
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(bool(value) for value in pool.map(place, range(2))),1)

    def test_change_of_commission_between_quote_and_post(self):
        ticket=self.reserve()
        self.assertTrue(leases.read(ticket)['input_sha'])
        with patch.object(leases,'task_info',return_value=dict(self.info,input_sha='different')):
            leases.create(self.cloud,ticket)
        self.assertEqual(leases.read(ticket)['phase'],'NOT_SENT')
        self.assertEqual(self.cloud.ncreate,0)

    def test_price_change_or_early_stop_prevents_post(self):
        ticket=self.reserve()
        self.cloud.rate='.32'
        leases.create(self.cloud,ticket)
        self.assertEqual(leases.read(ticket)['phase'],'NOT_SENT')
        ticket=self.reserve()
        leases.release(ticket,wait=0)
        leases.create(self.cloud,ticket)
        self.assertEqual(self.cloud.ncreate,0)

    def test_lost_reply_reconciles_without_repeating_create(self):
        self.cloud.lost=True
        ticket=self.reserve()
        leases.create(self.cloud,ticket)
        self.assertEqual(leases.read(ticket)['phase'],'UNKNOWN')
        leases.create(self.cloud,ticket)
        self.assertEqual(self.cloud.ncreate,1)
        self.assertEqual(leases.reconcile(self.cloud,ticket)['phase'],'RELEASING')
        self.assertEqual(leases.reconcile(self.cloud,ticket)['phase'],'RELEASED')
        self.assertEqual(self.cloud.ndelete,1)

    def test_never_delete_foreign_or_unconfirmed(self):
        ticket=self.reserve()
        leases.update(ticket,phase='UNKNOWN',stop=1)
        self.assertEqual(leases.reconcile(self.cloud,ticket)['phase'],'UNKNOWN')
        leases.update(ticket,uid='resource')
        self.cloud.servers['resource']=dict(id='resource',region='sea',plan='cpu-8',label='another-experiment')
        with self.assertRaisesRegex(ValueError,'identity'):
            leases.reconcile(self.cloud,ticket)
        self.assertFalse(self.cloud.ndelete)

    def test_stop_and_expiry_retire_own_machine_only(self):
        for expiry in (True,False):
            ticket=self.reserve()
            leases.create(self.cloud,ticket)
            self.assertEqual(leases.read(ticket)['phase'],'RUNNING')
            if expiry:
                leases.update(ticket,deadline=time.time()-1)
            else:
                p=self.root/'lifecycle.json'
                p.write_text(json.dumps(dict(json.loads(p.read_bytes()),status='STOPPED')),encoding='utf8')
            with patch.object(leases.time,'sleep',side_effect=[None]*3):
                self.assertEqual(leases.watch(ticket,self.cloud)['phase'],'RELEASED')
        self.assertEqual(self.cloud.ndelete,2)

    def test_cli_workload_returns_artifacts_and_releases(self):
        script=self.root/'run.sh'
        script.write_bytes(b'cat samples > result\n')
        (self.root/'samples').write_bytes(b'input')
        opts=cli.parser().parse_args(['run','--root',str(self.root),'--minutes','50','--max-usd','1',
             '--region','sea','--script','run.sh','--upload','samples','--collect','result'])
        def spawn(ticket):
            leases.create(self.cloud,ticket)
            return SimpleNamespace(poll=lambda:None)
        def remote(cmd,**kw):
            self.assertIn('StrictHostKeyChecking=accept-new',cmd)
            if cmd[-1].endswith('bash -s'):
                self.assertEqual(kw['stdin'].read(),script.read_bytes())
                kw['stdout'].write(b'completed')
            elif cmd[-1].endswith('cat -- result'):
                kw['stdout'].write(b'input')
            return SimpleNamespace(returncode=0)
        def release(ticket):
            self.assertTrue(any('Vultr' in x for x in return_status(self.root)['cannot_close']))
            leases.reconcile(self.cloud,ticket)
            return leases.reconcile(self.cloud,ticket)
        with patch.object(leases,'spawn',side_effect=spawn), patch.object(leases,'release',side_effect=release), \
                patch.object(jobs,'identity',return_value=self.folder/'fake'),patch.object(jobs.subprocess,'run',side_effect=remote):
            result=cli.command(opts,self.cloud)
        self.assertEqual((Path(result['result_directory'])/'outputs/result').read_bytes(), b'input')
        self.assertEqual(result['lease']['phase'],'RELEASED')
        self.assertFalse(any('Vultr' in x for x in return_status(self.root)['cannot_close']))

    def test_no_path_escape_before_launch(self):
        with self.assertRaises(ValueError):
            jobs.inputs(self.root,'../not-in-task',[],[])
        with self.assertRaises(ValueError):
            jobs.inputs(self.root,'REQUEST.txt',[],['../path'])

    def test_untrusted_next_url_does_not_receive_the_binding(self):
        class Pages(client.API):
            def __init__(self):
                self.paths=[]
            def call(self,path,**kw):
                self.paths.append(path)
                if len(self.paths)==1:
                    return dict(instances=[1],meta=dict(links=dict(next='https://other.invalid/?cursor=x')))
                return dict(instances=[2],meta=dict(total=2))
        api=Pages()
        self.assertEqual(api.rows('instances','instances'),[1,2])
        self.assertEqual(api.paths[-1],'instances?per_page=500&cursor=x')
