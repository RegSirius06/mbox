import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import net

class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        for k in ('psk', 'pub'):
            (self.root/k).write_text('0'*64)
        self.core = {'transport': {'url': 'https://example.invalid/path', 'enable_udp': True},
                     'crypto': {'psk_file': str(self.root/'psk'), 'server_public_key_file': str(self.root/'pub')}}
        self.cfg = {'https_ip':'192.0.2.1', 'quic_remote':'https://192.0.2.2:7443', 'quic_server_name':'example.invalid'}
    def load(self):
        (self.root/'client.json').write_text(json.dumps(self.core))
        (self.root/'desktop.json').write_text(json.dumps(self.cfg))
        return net.load_config(self.root)
    def test_auto(self):
        cfg, h, q, dns, paths = self.load()
        self.assertEqual(h, ('192.0.2.1',443)); self.assertEqual(q, ('192.0.2.2',7443))
        self.assertTrue(cfg.get('active', True)); self.assertEqual(paths[0], '/path/api/v1/session')
    def test_modes(self):
        self.cfg.update(transport='quic', active=False)
        cfg,h,q,_,_=self.load(); self.assertIsNone(h); self.assertFalse(cfg['active'])
        self.cfg['transport']='https'; _,h,q,_,_=self.load(); self.assertIsNone(q)
    def test_reject_injection(self):
        self.cfg['https_ip']='192.0.2.1; accept'
        with self.assertRaises(ValueError): self.load()
    def test_no_udp(self):
        self.core['transport']['enable_udp']=False
        with self.assertRaises(ValueError): self.load()
    def test_dns(self):
        self.cfg['dns']=['127.0.0.1']
        with self.assertRaises(ValueError): self.load()
    def test_nft(self):
        rules=net.firewall(123,('192.0.2.1',443),('192.0.2.2',7443))
        self.assertIn('policy drop',rules)
        self.assertIn('meta skuid 123 ip daddr 192.0.2.1 tcp dport 443 accept',rules)
        self.assertIn('meta skuid 123 ip daddr 192.0.2.2 udp dport 7443 accept',rules)
        self.assertNotIn('ct state established',rules)
        self.assertNotIn('dport 53',rules)
        self.assertNotIn('tcp dport 443',net.firewall(123,None,('192.0.2.2',7443)))
    def test_cleanup_keeps_guard_on_failure(self):
        st={'undo':[['ip','bad']]}
        with patch.object(net,'run',return_value=type('Result',(),{'returncode':1,'stderr':'failed'})()) as r:
            with self.assertRaises(RuntimeError): net.cleanup(st)
            r.assert_called_once_with('ip','bad',check=False)
            self.assertEqual(st['undo'],[['ip','bad']])

if __name__=='__main__': unittest.main()
