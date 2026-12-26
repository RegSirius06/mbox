"""Interactive REG.RU setup on the Origin. No password storage or public HTTP setup API."""
import argparse
import contextlib
import http.client
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

HERE=Path(__file__).resolve().parent
MONITOR=Path('/etc/mbox-admin/relay-monitor')
ROLES={'checks':'чтение и проверка сайта','sites':'публикация и откат сайта',
       'monitor':'мониторинг FastCGI','rotation':'управление ротацией'}

def prompt(word, msg):
    return input(msg+' ['+word+' / Enter — пропустить] ').strip()==word

def stop(msg):
    raise SystemExit(msg+'\nПосле исправления запустите sudo mboxctl relay setup ещё раз.')

def public_health(server):
    url=urlsplit(server['public_url'].rstrip('/')+'/health')
    if url.scheme!='https' or not url.hostname or url.username or url.query or url.fragment:
        return 'INVALID_URL'
    conn=http.client.HTTPSConnection(url.hostname,url.port,timeout=8)
    try:
        conn.request('GET',url.path)
        reply=conn.getresponse()
        if reply.status!=200:
            return 'HTTP_'+str(reply.status)
        body=reply.read(128).strip()
        return 'OK' if body in (b'ok',b'ready') else 'UNEXPECTED_BODY'
    except (OSError,http.client.HTTPException) as exc:
        return type(exc).__name__
    finally:
        conn.close()

@contextlib.contextmanager
def login(host):
    # This temporary socket is for the operator only. Test every service key independently.
    with tempfile.TemporaryDirectory(prefix='mbox-ssh-',dir='/run') as tmp:
        sock=tmp+'/master'
        base=['ssh','-S',sock,'-o','ForwardAgent=no','-o','ClearAllForwardings=yes','-o','ConnectTimeout=12']
        print('Для нового SSH-хоста сверьте отпечаток с хостингом. Пароль вводите только в запросе SSH.')
        if subprocess.run(base+['-MNf','-o','StrictHostKeyChecking=ask','-o','ControlPersist=180',host]).returncode:
            stop('Нет входа на REG.RU. Проверьте логин, доступ по SSH и доверенный ключ хоста. При смене отпечатка сначала свяжитесь с хостингом.')
        try:
            yield sock
        finally:
            subprocess.run(base+['-O','exit',host],stdin=subprocess.DEVNULL,capture_output=True,timeout=10)

def operator(host,sock,program):
    p=subprocess.run(['ssh','-T','-S',sock,'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                      '-o','ForwardAgent=no',host,'python3 -I -'],input=program.encode(),capture_output=True,timeout=28)
    if p.returncode:
        label=next((line for line in p.stdout.decode(errors='replace').splitlines()
                    if re.fullmatch('STOP=[A-Za-z0-9_]+',line)), 'REMOTE_CHECK_FAILED')
        stop(label+' · Проверьте доступ Python 3, владельца каталогов и права на REG.RU.')
    return p.stdout.decode(errors='replace').splitlines()

PREPARE="""
import os,stat
from pathlib import Path
web,private=Path(web),Path(private)
if not web.is_dir() or web.resolve()!=web or web.stat().st_uid!=os.geteuid() or web.stat().st_mode & 0o022:
    print('STOP=WEBROOT_OWNER_OR_MODE')
    raise SystemExit(1)
if private.is_symlink() or private.parent.resolve()!=private.parent or not private.parent.is_dir():
    print('STOP=CHECK_PRIVATE_PARENT')
    raise SystemExit(1)
private.mkdir(mode=0o700,exist_ok=True)
if not private.is_dir() or private.stat().st_uid!=os.geteuid() or stat.S_IMODE(private.stat().st_mode)!=0o700:
    print('STOP=PRIVATE_MUST_BE_0700')
    raise SystemExit(1)
print('DIRECTORIES_OK')
"""

def monitor_check(host):
    for path in (MONITOR,MONITOR/'id_ed25519',MONITOR/'config.json',MONITOR/'known_hosts'):
        if not path.exists():return 'MISSING'
        if path.is_symlink() or path.stat().st_uid or path.stat().st_mode & 0o077:
            return 'UNSAFE'
    if json.loads((MONITOR/'config.json').read_text()).get('host')!=host:return 'OTHER_TARGET'
    argv=['ssh','-F','/dev/null','-T','-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes',
          '-o','GlobalKnownHostsFile=/dev/null','-o','UserKnownHostsFile='+str(MONITOR/'known_hosts'),
          '-o','ConnectTimeout=7','-i',str(MONITOR/'id_ed25519'),host,'mbox-monitor']
    p=subprocess.run(argv,input=b'{"duration":0,"interval":10}\n',capture_output=True,timeout=20)
    return 'OK' if p.returncode==0 and {'workers','max_slots'}<=json.loads(p.stdout).keys() else 'FAILED'

def check(ctl,profile,role):
    host,web,private=profile
    try:
        if role=='monitor':
            return monitor_check(host)
        if role=='rotation':
            rot=ctl['rotation_module']()
            if not rot.key_path().is_file():return 'MISSING'
            rot.remote_run(True,rot.configuration()[2])
            return 'OK'
        key=ctl['relay_site_key' if role=='sites' else 'relay_check_key'](*profile)
        if not key.with_suffix('.enabled').is_file():return 'MISSING'
        if role=='sites':
            return ctl['site_key_status'](host,key)
        if key.is_symlink() or not key.is_file() or key.stat().st_uid or key.stat().st_mode & 0o077:return 'UNSAFE'
        p=subprocess.run(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
                          *ctl['relay_check_options'](key),host,'mbox-check status'],input=b'',capture_output=True,timeout=20)
        return 'OK' if p.returncode==0 and re.search(rb'(?m)^REMOTE_SHA256=[a-f0-9]{64}$',p.stdout) else 'FAILED'
    except (Exception,SystemExit) as exc:
        return type(exc).__name__

def missing_roles(ctl,profile):
    missing=[]
    for role,label in ROLES.items():
        state=check(ctl,profile,role)
        print('  '+label+' · '+state,flush=True)
        if state!='OK':missing.append(role)
    return missing

def site_check(ctl,theme):
    return subprocess.run([sys.executable,'-B',str(ctl['__file__']),'site','relay',theme],env=dict(os.environ,MBOX_ADMIN_BATCH='1'),
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=55)

def run(ctl,args):
    ctl['require_root']()
    if not args.check and not sys.stdin.isatty():stop('Откройте терминал VPS или подключитесь через ssh -t.')
    for exe in ('ssh','ssh-keygen','curl'):
        if not shutil.which(exe):stop('Установите '+exe+' (пакеты openssh-client и curl).')
    if not ctl['CONF'].is_file() or not ctl['RUNTIME'].is_file():
        stop('Сначала установите Origin через install.sh. Не сбрасывайте действующую установку.')
    if not ctl['RELAY_TEMPLATE'].is_file():stop('Нужен локальный FastCGI. Выполните sudo bash install.sh --relay-only.')
    cp=ctl['load_conf']()
    ctl['validate_config'](cp)
    server=cp['server']
    mod=ctl['site_module']()
    if not mod.archive.is_file():stop('Нет архива тем. Обновите локальные инструменты через install.sh --relay-only.')
    saved=ctl['RELAY_PROFILE']
    if not os.path.lexists(saved):
        if args.check:stop('Нет профиля подключения к REG.RU.')
        fields=argparse.Namespace(ssh=input('Логин REG.RU (user@host) > ').strip(),
            remote_dir=input('Абсолютный каталог сайта на хостинге > ').strip(),
            remote_private_dir=input('Закрытый каталог вне сайта, например /home/user/.mbox-private > ').strip())
        if not all(vars(fields).values()):stop('Нужны логин и оба каталога.')
        profile=ctl['_relay_profile_paths'](fields)
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.-]*',profile[0]):stop('Нужен явный user@host.')
        print('Профиль',*map(ascii,profile))
        if not prompt('SAVE','Проверить каталоги, создать отсутствующий закрытый каталог и сохранить профиль?'):stop('Отменено.')
        with login(profile[0]) as sock:
            if 'DIRECTORIES_OK' not in operator(profile[0],sock,'web=%r\nprivate=%r\n'%profile[1:]+PREPARE):stop('Каталоги не подтверждены.')
        with ctl['rotation_module']().exclusive():
            if os.path.lexists(saved):stop('Профиль изменился во время настройки.')
            ctl['relay_configure'](fields)
    profile=ctl['_relay_profile_paths'](argparse.Namespace())
    host,web,private=profile
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.-]*',host):
        stop('Для мониторинга укажите явный user@host через mboxctl relay configure.')
    print('REG.RU',ascii(host),'·',ascii(web),'·',ascii(private))
    result=public_health(server)
    print('HTTPS /health · '+result)
    if result!='OK':
        print('Проверьте домен, сертификат, привязку FastCGI, .htaccess и журнал ошибок хостинга.')
        if not args.check and prompt('DEPLOY','Переустановить релей с резервной копией? Возможен перерыв HTTPS.'):
            with login(host) as sock:
                if 'DIRECTORIES_OK' not in operator(host,sock,'web=%r\nprivate=%r\n'%(web,private)+PREPARE):
                    stop('Проверьте каталоги.')
            if subprocess.run([sys.executable,'-B',str(ctl['__file__']),'relay','deploy']).returncode:stop('Проверьте результат развёртывания или отката выше.')
            result=public_health(server)
            print('HTTPS после развёртывания · '+result)
    missing=missing_roles(ctl,profile)
    if not args.check:
        plan=missing if not args.refresh else list(dict.fromkeys(missing+[args.refresh]))
        if plan:
            print('Настраиваю ключи · '+', '.join(ROLES[k] for k in plan),flush=True)
            helper=runpy.run_path(str(HERE/'setup-rotation-key.py'))
            with login(host) as sock:
                if ctl['_relay_profile_paths'](argparse.Namespace())!=profile:stop('Профиль изменился.')
                for role in plan:
                    print('Настройка · '+ROLES[role],flush=True)
                    try:
                        if role=='monitor':
                            if check(ctl,profile,'monitor') in ('UNSAFE','OTHER_TARGET'):
                                stop('Проверьте существующий каталог /etc/mbox-admin/relay-monitor и целевой хост.')
                            monitor_dir=HERE/'mbox-admin' if HERE.name=='tools' else HERE
                            runpy.run_path(str(monitor_dir/'setup-relay-monitor.py'))['main'](sock,profile)
                        else:
                            helper['setup'](checks=role=='checks',sites=role=='sites',control=sock,expected=profile)
                    except (Exception,SystemExit) as exc:
                        print('Не удалось настроить '+role+' · '+(str(exc) if isinstance(exc,SystemExit) else type(exc).__name__))
            missing=missing_roles(ctl,profile)
    if missing:
        print('Недоступно · '+', '.join(missing)+'. Проверьте SSH, права ~/.ssh и authorized_keys, Python 3 и наличие relay.json на хостинге.')
    if 'checks' not in missing:
        preview=site_check(ctl,'takt')
        if preview.returncode and b'refusing custom file' in preview.stderr:
            print('Сайт · есть сторонние или изменённые файлы. Публикация остановлена.')
            if not args.check and prompt('REGISTER','Сохранить копию и принять только старые index.html и 404.html как custom без публикации?'):
                params=dict(web=web,private=private,origin=server['origin_url'],prefix=server['base_path']+'/api/v1/',
                            paths=sorted({n for t in mod.THEMES for n in mod.render(mod.archive,t,urlsplit(server['public_url']).hostname)}))
                with login(host) as sock:
                    lines=operator(host,sock,'P='+repr(params)+'\n'+REGISTER)
                if 'MBOX_CUSTOM_PAIR_REGISTERED' not in lines:stop('Регистрация не подтверждена. Не удаляйте файлы сайта.')
                print(next((l for l in lines if re.fullmatch('PRIVATE_BACKUP=mbox-before-custom-[a-z0-9_-]+',l)),'Резервная копия в закрытом каталоге.'))
                preview=site_check(ctl,'takt')
        if preview.returncode or b'SITE_PREFLIGHT_OK' not in preview.stdout.splitlines():
            stop('Ошибка проверки сайта. Сверьте права и файлы. Выполните mboxctl site relay takt для подробностей.')
        print('Предпросмотр takt · OK, файлы сайта не заменялись.')
    if missing or result!='OK':stop('Настройка завершена частично. Исправные ключи сохранены.')
    print('MBOX_RELAY_SETUP_OK')


# Sent to the selected hosting account only after explicit REGISTER confirmation.
REGISTER=r'''import sys
from pathlib import Path
import fcntl, hashlib, json, os, stat, tempfile

def stop(code):
    print('STOP='+code)
    raise SystemExit(2)

def read(path, html=False):
    if path.is_symlink(): stop('SYMLINK')
    fd=os.open(str(path),os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(fd)
        mode=stat.S_IMODE(info.st_mode)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or
            info.st_nlink!=1 or mode & 0o022 or (html and mode not in (0o600,0o644))):
            stop('UNSAFE_FILE')
        body=stream.read(2000001)
        if not body or len(body)>2000000 or len(body)!=info.st_size: stop('FILE_SIZE')
        return body,mode

def save(path,body):
    with path.open('xb') as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    if read(path)!=(body,0o600): stop('BACKUP_CHECK_FAILED')

def sync_dir(path):
    fd=os.open(str(path),os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def main():
    os.umask(0o077)
    web,private=Path(P['web']),Path(P['private'])
    for d in web,private:
        if (not d.is_absolute() or d==Path('/') or d.resolve()!=d or not d.is_dir()
            or d.stat().st_uid!=os.geteuid() or d.stat().st_mode & 0o022): stop('UNSAFE_DIR')
    if web==private or web in private.parents or private in web.parents: stop('OVERLAP')
    if stat.S_IMODE(private.stat().st_mode)!=0o700: stop('PRIVATE_MODE')
    names=('404.html','index.html')
    state=private/'mbox-site.json'
    backup=private/'mbox-site-previous.json'
    def snapshot():
        cfg=json.loads(read(web/'relay.json')[0])
        if cfg.get('target')!=P['origin'] or cfg.get('allowed_prefixes')!=[P['prefix']]: stop('RELAY_MISMATCH')
        for f in state,backup:
            if os.path.lexists(str(f)): stop('EXISTING_STATE_OR_BACKUP')
        for n in P['paths']:
            if n in names: continue
            f=web/n
            if f.parent.is_symlink() or os.path.lexists(str(f)): stop('ADDITIONAL_THEME_PATH')
        return {n:read(web/n,True) for n in names}
    fd=os.open(str(private),os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        pair=snapshot()
        hashes={n:hashlib.sha256(pair[n][0]).hexdigest() for n in names}
        info={'theme':'custom','files':hashes}
        folder=Path(tempfile.mkdtemp(dir=str(private),prefix='mbox-before-custom-'))
        print('PRIVATE_BACKUP='+folder.name,flush=True)
        for n in names: save(folder/n,pair[n][0])
        meta=dict(info,modes={n:pair[n][1] for n in names})
        save(folder/'inventory.json',json.dumps(meta,sort_keys=True).encode())
        sync_dir(folder)
        os.fsync(fd)
        content=json.dumps(info,sort_keys=True).encode()
        with tempfile.NamedTemporaryFile(dir=str(private),prefix='.mbox-register-',delete=False) as tmp:
            name=tmp.name
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            if snapshot()!=pair: stop('CONCURRENT_CHANGE')
            os.link(name,str(state))
        finally:
            os.unlink(name)
        os.fsync(fd)
        if read(state)!=(content,0o600): stop('MANIFEST_CHECK_FAILED')
        print('MBOX_CUSTOM_PAIR_REGISTERED')
    finally: os.close(fd)

try: main()
except Exception as e: stop(type(e).__name__)
'''
