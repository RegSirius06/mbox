"""Local contract tests: real panel command builder, CLI parser, sqlite and simulated Unix socket.
The fixture models only request/response framing. The Go suite tests enforcement.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(path):
    spec = importlib.util.spec_from_file_location('period_test_target', ROOT/path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ctl = module('tools/mboxctl/mboxctl.py')
panel = module('tools/mbox-admin/mbox_admin.py')


class AccessPeriodAPI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        self.db.execute('create table users(id text,auth_handle blob)')
        self.db.executemany('insert into users values(?,?)', [
            ('alice',b'a'*16),('bob',b'b'*16),('untimed',b'c'*16)])
        self.requests = []
        self.periods = {}
        self.api = 1
        self.fail_handle = None
        case = self

        class Handler(contextlib.AbstractContextManager):
            def __init__(self,*_):
                self.wfile = io.BytesIO()

            def __exit__(self,*_):
                self.wfile.close()

            def connect(self,target):
                case.assertEqual(target,path)

            def settimeout(self,timeout):
                pass

            def makefile(self,mode):
                self.wfile.seek(0)
                return self.wfile

            def sendall(self,raw):
                self.rfile = io.BytesIO(raw)
                msg = json.loads(self.rfile.readline(4096))
                case.requests.append(msg)
                key, change = msg['auth_handle'], msg['change']
                period = case.periods.get(key)
                if 'expected_period' in change:
                    if change['expected_period'] != period or case.fail_handle == key:
                        self.wfile.write(b'error\n')
                        return
                if 'period' in change:
                    period = dict(change['period'],end=2000000000)
                    case.periods[key] = period
                if 'period_days' in change:
                    period['days'] = change['period_days']
                    period['anchor'] = change.get('period_anchor',period['anchor'])
                out = dict(period_api=case.api,period=period,reasons=[],device_limit=0,
                           device_used=0,traffic_limit_bytes=change.get('bytes',0),traffic_used_bytes=0)
                self.wfile.write(json.dumps(out).encode()+b'\n')

        path = tmp.name+'/ctl.sock'
        rpc = patch.object(ctl.socket,'socket',Handler)
        rpc.start()
        self.addCleanup(rpc.stop)
        for key, value in dict(db_connect=lambda:self.db, require_root=lambda:None,
                               load_conf=lambda:{'server':{'credential_reload_socket':path}}).items():
            mock = patch.object(ctl,key,value)
            mock.start()
            self.addCleanup(mock.stop)
        self.ui = panel.AdminConfig.__new__(panel.AdminConfig)
        self.ui.run = self.run_cli

    def run_cli(self,*args):
        p = ctl.make_parser().parse_args(args)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            p.func(p)
        return out.getvalue()

    def edit(self,uid='alice'):
        status = self.ui.execute('limits',dict(id=uid,op='status'))
        request = dict(id=uid,op='schedule',days=30,anchor=0,billing='paid',
                       renewal='auto',periods=3,confirm_id=uid,revision=status['revision'])
        self.ui.execute('limits',request)
        return request

    def test_units_and_backwards_compatibility(self):
        self.api = 0
        reply = json.loads(self.run_cli('user','limits','alice','--gb','1.000000001'))
        self.assertEqual(reply['traffic_limit_bytes'],1000000001)
        self.assertEqual(self.requests[-1]['change'],{'bytes':1000000001})
        for n in ['-1','1e9','1.0000000001','9223372036.854775808']:
            with self.assertRaises(SystemExit):
                self.run_cli('user','limits','alice','--gb',n)
        with self.assertRaises(SystemExit):
            self.run_cli('user','limits','alice','--period-days','0')
        self.assertEqual(self.requests[-1]['change'],{})

    def test_edit_and_stale_form(self):
        request = self.edit()
        self.assertEqual(self.requests[-1]['change'],dict(expected_period=None,
            period=dict(days=30,anchor=0,paid=True,auto=True,periods=3)))
        with self.assertRaises(SystemExit):
            self.ui.execute('limits',request)
        self.assertEqual(self.requests[-1]['change'],{})
        for bad in [dict(confirm_id='bob'),dict(days=True),dict(periods=-1),dict(anchor=-1),
                    dict(billing='invalid'),dict(days=3651),dict(periods=1.1)]:
            with self.assertRaises(ValueError):
                self.ui.execute('limits',request|bad)

    def test_bulk_preview_and_confirmation(self):
        self.edit()
        preview = dict(op='period-preview',days=15,anchor=1000)
        reply = self.ui.execute('limits',preview)
        self.assertEqual(reply['affected'],1)
        self.assertEqual(self.requests[-1]['change'],{})
        update = dict(preview,op='period-apply',token=reply['confirm'],confirm_all='APPLY')
        with self.assertRaises(ValueError):
            self.ui.execute('limits',update|dict(confirm_all='no'))
        self.edit('bob')
        with self.assertRaises(SystemExit):
            self.ui.execute('limits',update)
        update['token'] = self.ui.execute('limits',preview)['confirm']
        self.fail_handle = (b'b'*16).hex()
        with self.assertRaises(SystemExit):
            self.ui.execute('limits',update)
        reply = self.ui.execute('limits',preview)
        self.assertEqual(reply['affected'],1)
        self.fail_handle = None
        self.assertTrue(self.ui.execute('limits',update|dict(token=reply['confirm']))['confirmed'])
        self.assertEqual(self.ui.execute('limits',preview)['affected'],0)
        self.assertEqual(len(self.periods),2)


if __name__ == '__main__':
    unittest.main()
