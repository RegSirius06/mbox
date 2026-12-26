import io
from email.message import Message
from types import SimpleNamespace
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
admin = runpy.run_path(str(ROOT/'tools/mbox-admin/mbox_admin.py'))
ctl = runpy.run_path(str(ROOT/'tools/mboxctl/mboxctl.py'))
setup = runpy.run_path(str(ROOT/'tools/setup-rotation-key.py'))


class RelayAccess(unittest.TestCase):
    def test_errors_are_scoped(self):
        error = admin['operation_error']
        for key in ('preview','state','stats','publish'):
            self.assertIn('по ключу',error(key,'Permission denied (publickey,password).'))
            self.assertNotIn('SECRET',error(key,'host key verification failed SECRET'))
        for code,status,hint in [(28,'000','ожидания'),(60,'000','TLS'),(22,'404','404'),(0,'200','формат')]:
            msg = error('cover-test', f'PRIVATE [curl={code} http={status}]')
            self.assertIn(hint,msg)
            self.assertNotIn('PRIVATE',msg)
            self.assertNotIn('SSH',msg)
        self.assertNotIn('SSH',error('vacuum','Permission denied (publickey)'))

    def test_probe(self):
        for rc,out,expect in [(1,'','error'),(0,'','error'),(0,'REMOTE_SHA256='+'c'*64+'\nCANDIDATE_MATCH=False','ok')]:
            proc = subprocess.CompletedProcess([],rc,out,'Permission denied (publickey). SECRET')
            with patch.object(subprocess,'run',return_value=proc) as mock:
                admin['_probe_relay']('/usr/local/bin/mboxctl')
            args = mock.call_args.args[0]
            self.assertEqual(args[-2:], ['relay','status'])
            self.assertIn('--setenv=MBOX_ADMIN_BATCH=1',args)
            self.assertEqual(admin['_check']['state'],expect)
            self.assertNotIn('SECRET',str(admin['_check']))

    def test_endpoint(self):
        h = object.__new__(admin['Handler'])
        h.headers = Message()
        h.headers['Host']='localhost'
        h.headers['Content-Type']='application/json'
        h.path='/api/relay-access'
        h.respond=lambda code, obj: (code,obj)
        def post(**payload):
            data=json.dumps(payload).encode()
            h.rfile=io.BytesIO(data)
            del h.headers['Content-Length']
            h.headers['Content-Length']=str(len(data))
            return h.do_POST()
        self.assertEqual(post(action='check')[0],401)
        h.session=lambda: ('session',{'csrf':'token'})
        self.assertEqual(post(action='check')[0],403)
        h.headers['X-MBox-CSRF']='token'
        self.assertEqual(post(action='check',host='unexpected')[0],400)
        with patch.dict(h.do_POST.__globals__,ADMIN=SimpleNamespace(ctl='/usr/local/bin/mboxctl')):
            self.assertEqual(post(action='status')[0],200)

    def test_readonly_routing(self):
        call=ctl['_relay_ssh_call']
        key=Mock()
        key.is_symlink.return_value=False
        key.stat.return_value=SimpleNamespace(st_uid=0,st_mode=0o600)
        site_key=Mock()
        site_key.is_symlink.return_value=False
        site_key.stat.return_value=SimpleNamespace(st_uid=0,st_mode=0o600)
        with patch.dict(os.environ,MBOX_ADMIN_BATCH='1'), patch.dict(call.__globals__,relay_check_key=lambda *a:key,relay_site_key=lambda *a:site_key), patch.object(subprocess,'run') as proc:
            proc.return_value.stdout=b''
            for apply in (False,True):
                data=json.dumps(dict(apply=apply,rollback=False)).encode()
                call('demo','src\nremote()\n',('/web','/private'),data)
                args=proc.call_args.args[0]
                self.assertIn('StrictHostKeyChecking=yes',args)
                self.assertIn('BatchMode=yes',args)
                if apply:
                    self.assertIn(str(site_key),args)
                    self.assertEqual(args[-1],'mbox-site publish')
                else:
                    self.assertIn('IdentitiesOnly=yes',args)
                    self.assertEqual(args[-1],'mbox-check preview')
                    self.assertEqual(proc.call_args.kwargs['input'],data)

    def test_worker(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            web, private = home/'web',home/'private'
            for d in (web, private):
                d.mkdir(mode=0o700)
            (web/'relay.fcgi').write_bytes(b'binary')
            (web/'relay.json').write_text(json.dumps(dict(target='demo',allowed_prefixes=['/api/'],max_slots=2)))
            src = setup['check_worker'](ctl,str(web),str(private))
            name = 'mbox-check-example.py'
            installer = 'name=%r\npub=%r\nsource=%r\n'%(name,'ssh-ed25519 FAKE',src)+setup['INSTALL']
            for _ in range(2):
                subprocess.run([sys.executable,'-I','-'],input=installer,capture_output=True,text=True,env=dict(os.environ,HOME=temp),check=True)
            auth = (home/'.ssh/authorized_keys').read_text()
            self.assertEqual(auth.count('restrict,command='),1)
            def call(command,data=b''):
                return subprocess.run([sys.executable,'-I',str(home/'.ssh'/name)],input=data,
                                      env=dict(os.environ,SSH_ORIGINAL_COMMAND=command),capture_output=True)
            self.assertIn(b'REMOTE_SHA256=',call('mbox-check status').stdout)
            for cmd in ('sh','mbox-check deploy','mbox-check status; id','mbox-rotation full run',''):
                self.assertIn(b'CHECK_REFUSED',call(cmd).stderr)
            for apply,rollback in ((False,False),(True,False),(False,True),(0,0)):
                data=json.dumps(dict(origin='demo',prefix='/api/',files={'index.html':'','404.html':''},
                                     theme='takt',apply=apply,rollback=rollback)).encode()
                result=call('mbox-check preview',data)
                if apply is False and rollback is False:
                    self.assertIn(b'SITE_PREFLIGHT_OK',result.stdout,result.stderr)
                else:
                    self.assertIn(b'CHECK_REFUSED',result.stderr)
            self.assertFalse((web/'index.html').exists())
            self.assertFalse(list(private.iterdir()))

    def test_panel_parses_cli_output(self):
        fn=ctl['relay_deployment_status']
        out=io.StringIO()
        with patch.dict(os.environ,MBOX_ADMIN_BATCH='1'),patch('sys.stdout',out),patch.dict(
                fn.__globals__,require_root=lambda:None,RELAY_TEMPLATE=Path(__file__),
                _relay_profile_paths=lambda _:('user@host','/web','/private'),
                relay_site_key=lambda *p:Mock(),site_key_status=lambda *p:'OK',
                _relay_ssh_call=lambda *a:'REMOTE_SHA256='+'c'*64):
            fn(None)
        self.assertEqual(admin['site_key_result'](out.getvalue()),'OK')

    def test_site_check_status(self):
        self.assertEqual(admin['site_key_result']('SITE_KEY_STATUS=OK\n'),'OK')
        self.assertEqual(admin['site_key_result']('SITE_KEY_STATUS=UNSET\nSITE_KEY_STATUS=OK'),'UNSET')
        self.assertEqual(admin['site_key_result']('SITE_KEY_STATUS=SECRET'),'UNKNOWN')
        self.assertIn('relay setup',admin['operation_error']('publish','Permission denied (publickey).'))
        self.assertIn('404.html',admin['operation_error']('preview','ValueError: refusing custom file 404.html'))

    def test_site_worker(self):
        from contextlib import redirect_stdout
        from urllib.parse import urlparse
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp).resolve()
            private,web=home/'private',home/'web'
            private.mkdir(mode=0o700)
            web.mkdir(mode=0o755)
            srv=dict(origin_url='https://vps.example',public_url='https://relay.example/edge',base_path='/edge')
            cfg=json.dumps(dict(target=srv['origin_url'],allowed_prefixes=['/edge/api/v1/']))
            (web/'relay.json').write_text(cfg)
            (web/'relay.fcgi').write_bytes(b'relay')
            (web/'.htaccess').write_bytes(b'route')
            (private/'origin-hmac.key').write_bytes(b'key')
            site=ctl['site_module']()
            old={'404.html':b'old 404','index.html':b'original'}
            for name,data in old.items():
                (web/name).write_bytes(data)
                (web/name).chmod(0o644)
            (private/site.STATE).write_text(json.dumps(dict(theme='custom',files={n:site.digest(v) for n,v in old.items()})))
            script=home/'publish.py'
            script.write_text(setup['site_worker'](ctl,str(web),str(private),srv))
            def call(cmd,body=b''):
                return subprocess.run([sys.executable,'-I',str(script)],input=body,capture_output=True,
                                      env=dict(os.environ,SSH_ORIGINAL_COMMAND=cmd))
            self.assertEqual(call('mbox-site status').stdout.strip(),b'MBOX_SITE_ACCESS_OK')
            for cmd in ('sh','mbox-check status','mbox-site publish; id','mbox-site deploy','mbox-rotation full run'):
                self.assertIn(b'SITE_COMMAND_REFUSED',call(cmd).stderr)
            for cmd in ('mbox-site publish','mbox-site rollback'):
                self.assertIn(b'SITE_PACKET_REFUSED',call(cmd,b'{}').stderr)
            def invoke(argv):
                args=ctl['make_parser']().parse_args(['site',*argv])
                args.func(args)
            key=Mock()
            key.stat.return_value=SimpleNamespace(st_mode=0o600,st_uid=0)
            key.is_symlink.return_value=False
            original_run=subprocess.run
            def run(args,**kw):
                if args[0]!='ssh':
                    return original_run(args,**kw)
                self.assertIn(str(key),args)
                self.assertIn('BatchMode=yes',args)
                self.assertIn('StrictHostKeyChecking=yes',args)
                wire=kw['input']
                payload=json.loads(wire)
                if args[-1]=='mbox-site publish':
                    payload['files']['index.html']='YQ=='
                    altered=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
                    self.assertIn(b'SITE_PACKET_REFUSED',call(args[-1],altered).stderr)
                    self.assertIn(b'SITE_PACKET_REFUSED',call('mbox-site rollback',wire).stderr)
                result=call(args[-1],wire)
                self.assertEqual(result.returncode,0,result.stderr)
                return result
            with patch.dict(ctl['site_command'].__globals__,load_conf=lambda:{'server':srv},
                    _relay_profile_paths=lambda _:('user@example',str(web),str(private)),
                    relay_site_key=lambda *a:key,_relay_wait_public_health=lambda:None), patch.dict(
                    os.environ,MBOX_ADMIN_BATCH='1'),patch.object(subprocess,'run',side_effect=run),redirect_stdout(io.StringIO()):
                for theme in ('takt','nebosvod','pulse','pigment','duet'):
                    invoke(['relay',theme,'--apply'])
                    files=site.render(site.archive,theme,urlparse(srv['public_url']).hostname)
                    self.assertEqual(site.state(private)['theme'],theme)
                    self.assertTrue(all((web/n).read_bytes()==v for n,v in files.items()))
                    invoke(['relay-rollback','--apply'])
                    self.assertEqual(site.state(private)['theme'],'custom')
                    self.assertEqual((web/'index.html').read_bytes(),old['index.html'])
            self.assertEqual((web/'relay.json').read_text(),cfg)
            self.assertEqual((web/'relay.fcgi').read_bytes(),b'relay')
            self.assertEqual((web/'.htaccess').read_bytes(),b'route')
            self.assertEqual((private/'origin-hmac.key').read_bytes(),b'key')
            (web/'relay.json').write_text('{}')
            self.assertIn(b'SITE_TARGET_MISMATCH',call('mbox-site status').stderr)

    def test_commands(self):
        command=ctl['relay_check_command']
        self.assertIsNone(command(ctl['_RELAY_SSH_DEPLOY'],b''))
        self.assertIsNone(command(ctl['_RELAY_SSH_ROLLBACK'],None))
        self.assertEqual(command(ctl['_RELAY_SSH_STATS'],None),'mbox-check stats')
        for apply in (True,False):
            data=json.dumps(dict(apply=apply,rollback=False)).encode()
            self.assertEqual(command('src\nremote()\n',data),None if apply else 'mbox-check preview')



class SetupWizard(unittest.TestCase):
    wizard=runpy.run_path(str(ROOT/'tools/mbox-relay-setup.py'))

    def test_public_health(self):
        with patch('http.client.HTTPSConnection') as conn:
            reply=conn.return_value.getresponse.return_value
            for status,body,expected in [(200,b'ok\n','OK'),(200,b'ready\n','OK'),
                                         (200,b'<html>','UNEXPECTED_BODY'),(500,b'ok','HTTP_500')]:
                reply.status=status
                reply.read.return_value=body
                self.assertEqual(self.wizard['public_health']({'public_url':'https://example.org/r'}),expected)
                conn.return_value.request.assert_called_with('GET','/r/health')

    def test_setup(self):
        from contextlib import nullcontext
        run=self.wizard['run']
        profile=('user@host','/www','/private')
        local=dict(ctl,require_root=lambda:None,load_conf=lambda:{'server':{}},validate_config=lambda c:None,
                   _relay_profile_paths=lambda a:profile,**dict.fromkeys(('CONF','RUNTIME','RELAY_TEMPLATE','RELAY_PROFILE'),Path(__file__)))
        args=SimpleNamespace(check=True,refresh=None)
        roles={'sites':'MISSING'}
        repair=Mock(side_effect=lambda **kw:roles.clear())
        preview=SimpleNamespace(returncode=0,stdout=b'SITE_PREFLIGHT_OK\n')
        with patch.dict(run.__globals__,public_health=lambda c:'OK',check=lambda c,p,k:roles.get(k,'OK'),
                        site_check=lambda c,t:preview,login=lambda h:nullcontext('socket')), \
                patch('sys.stdout',new_callable=io.StringIO) as output,patch('shutil.which',return_value=True), \
                patch('builtins.input',side_effect=AssertionError('unexpected setup prompt')) as prompt,patch('runpy.run_path',return_value={'setup':repair}), \
                patch.object(sys.stdin,'isatty',return_value=True),patch.object(subprocess,'run',side_effect=AssertionError):
            with self.assertRaises(SystemExit):
                run(local,args)
            prompt.assert_not_called()
            repair.assert_not_called()
            args.check=False
            run(local,args)
            run(local,args)
            self.assertEqual(output.getvalue().count('MBOX_RELAY_SETUP_OK'),2)
            repair.assert_called_once_with(checks=False,sites=True,control='socket',expected=profile)
            prompt.assert_not_called()
            args.refresh='sites'
            run(local,args)
            self.assertEqual(repair.call_count,2)
            prompt.assert_not_called()

    def test_automatic_setup_multiple_keys(self):
        from contextlib import nullcontext
        run=self.wizard['run']
        profile=('user@host','/www','/private')
        local=dict(ctl,require_root=lambda:None,load_conf=lambda:{'server':{}},validate_config=lambda c:None,
                   _relay_profile_paths=lambda a:profile,**dict.fromkeys(('CONF','RUNTIME','RELAY_TEMPLATE','RELAY_PROFILE'),Path(__file__)))
        args=SimpleNamespace(check=False,refresh=None)
        state={'checks':'MISSING','sites':'FAILED','monitor':'MISSING'}
        def repair(checks,sites,control,expected):
            self.assertEqual((control,expected),('socket',profile))
            self.assertNotEqual(checks,sites)
            state.pop('checks' if checks else 'sites')
        login=Mock(return_value=nullcontext('socket'))
        monitor=Mock(side_effect=lambda sock,profile:state.pop('monitor'))
        def helper(path):
            return {'main':monitor} if path.endswith('setup-relay-monitor.py') else {'setup':repair}
        with patch.dict(run.__globals__,public_health=lambda c:'OK',check=lambda c,p,k:state.get(k,'OK'),
                        site_check=lambda c,t:SimpleNamespace(returncode=0,stdout=b'SITE_PREFLIGHT_OK'),login=login), \
                patch('sys.stdout',new_callable=io.StringIO),patch('shutil.which',return_value=True), \
                patch('builtins.input',side_effect=AssertionError),patch('runpy.run_path',side_effect=helper), \
                patch.object(sys.stdin,'isatty',return_value=True),patch.object(subprocess,'run',side_effect=AssertionError):
            run(local,args)
            run(local,args)
        self.assertFalse(state)
        login.assert_called_once_with(profile[0])
        monitor.assert_called_once_with('socket',profile)

    def test_first_setup_and_safe_registration(self):
        from contextlib import nullcontext
        run=self.wizard['run']
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            web,private,saved=root/'www',root/'secret',root/'profile'
            web.mkdir(mode=0o755)
            server={'public_url':'https://example.org/r','origin_url':'https://origin.example/r','base_path':'/r'}
            (web/'relay.json').write_text(json.dumps(dict(target=server['origin_url'],allowed_prefixes=['/r/api/v1/'])))
            for name in ('index.html','404.html'):
                (web/name).write_bytes(b'original')
                (web/name).chmod(0o644)
            def operator(host,sock,program):
                self.assertEqual(host,'alice@host')
                out=subprocess.run([sys.executable,'-I','-'],input=program,text=True,capture_output=True)
                self.assertEqual(out.returncode,0,out.stdout+out.stderr)
                return out.stdout.splitlines()
            local=dict(ctl,require_root=lambda:None,load_conf=lambda:{'server':server},validate_config=lambda c:None,
                       rotation_module=lambda:SimpleNamespace(exclusive=nullcontext),RELAY_PROFILE=saved,
                       **dict.fromkeys(('CONF','RUNTIME','RELAY_TEMPLATE'),Path(__file__)))
            preview=Mock(side_effect=[SimpleNamespace(returncode=1,stderr=b'refusing custom file index.html'),
                                     SimpleNamespace(returncode=0,stdout=b'SITE_PREFLIGHT_OK\n')])
            with patch.dict(ctl['relay_configure'].__globals__,RELAY_PROFILE=saved,require_root=lambda:None), \
                  patch.dict(run.__globals__,public_health=lambda s:'OK',check=lambda *a:'OK',operator=operator,
                             login=lambda host:nullcontext('sock'),site_check=preview), \
                  patch('sys.stdout',new_callable=io.StringIO),patch('shutil.which',return_value=True), \
                  patch.object(sys.stdin,'isatty',return_value=True), \
                  patch('builtins.input',side_effect=['alice@host',str(web),str(private),'SAVE','REGISTER']):
                run(local,SimpleNamespace(check=False,refresh=None))
            self.assertEqual(saved.stat().st_mode & 0o777,0o600)
            self.assertEqual(private.stat().st_mode & 0o777,0o700)
            self.assertEqual(json.loads(saved.read_text())['ssh'],'alice@host')
            self.assertEqual(json.loads((private/'mbox-site.json').read_text())['theme'],'custom')
            for name in ('index.html','404.html'):
                self.assertEqual((web/name).read_bytes(),b'original')
                self.assertEqual(next(private.glob('mbox-before-custom-*/'+name)).read_bytes(),b'original')

    def test_monitor_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ('config.json','known_hosts','id_ed25519'):
                (root/name).write_text('{"host":"user@host"}')
                (root/name).chmod(0o600)
            test=self.wizard['monitor_check']
            with patch.dict(test.__globals__,MONITOR=root),patch.object(subprocess,'run') as cmd,patch('pathlib.Path.stat',return_value=SimpleNamespace(st_uid=0,st_mode=0o100600)):
                cmd.return_value=SimpleNamespace(returncode=0,stdout=b'{"workers":1,"max_slots":3}')
                self.assertEqual(test('user@host'),'OK')
                self.assertEqual(json.loads(cmd.call_args.kwargs['input'])['duration'],0)


if __name__ == '__main__':
    unittest.main()
