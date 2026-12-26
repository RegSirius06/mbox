"""Install routes inside one existing HTTPS virtual host. Never change listeners."""
import configparser
import hashlib
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

BEGIN = '    # BEGIN MBox web\n'
END = '    # END MBox web\n'


def routes(kind, base, listen, site):
    if not re.fullmatch(r'(/[A-Za-z0-9_-]+)+',base) or not re.fullmatch(r'127\.0\.0\.1:[0-9]+',listen):
        raise ValueError('nonstandard upstream or path, integrate manually')
    if kind=='caddy':
        return (f'    @mbox_origin path {base}/health {base}/api/v1/*\n'
                f'    reverse_proxy @mbox_origin {listen}\n'+site)
    result = ''
    for path in ('= '+base+'/health','^~ '+base+'/api/v1/'):
        result += (f'    location {path} {{\n        access_log off;\n        proxy_pass http://{listen};\n'
                   '        proxy_http_version 1.1;\n        proxy_buffering off;\n        proxy_read_timeout 180s;\n    }\n')
    if site:
        for path in site.splitlines()[0].split()[2:]:
            name = '/index.html' if path=='/' else path
            result += f'    location = {path} {{ root /srv/mbox-site; try_files {name} =404; }}\n'
    return result


def merge(text, kind, host, base, listen, site):
    # Accept only simple, explicit host blocks. Treat unknown abstractions as manual.
    if not re.fullmatch('[a-zA-Z0-9.-]+',host):
        raise ValueError('invalid host')
    lines = text.splitlines(True)
    opening = (r'(?:https://)?'+re.escape(host)+r'(?::443)?\s*\{' if kind=='caddy' else r'server\s*\{')
    blocks=[]
    for i,line in enumerate(lines):
        if not re.fullmatch(opening,line.strip()):
            continue
        level=1
        for j in range(i+1,len(lines)):
            val=lines[j].partition('#')[0]
            if any(c in val for c in ('"',"'","\\",'`')):
                raise ValueError('complex quoting')
            level += val.count('{')-val.count('}')
            if level<=0:
                if level or val.strip()!='}':
                    raise ValueError('ambiguous block')
                block=''.join(lines[i+1:j])
                if kind=='caddy' or (re.search(r'(?m)^\s*server_name\s+'+re.escape(host)+r'\s*;\s*$',block)
                                    and re.search(r'(?m)^\s*listen\s+(?:\[::\]:)?443\s+ssl\b',block)):
                    blocks.append((i,j,block))
                break
        else:
            raise ValueError('unbalanced host block')
    if len(blocks)!=1:
        raise ValueError('need one exact TLS virtual host')
    i,j,body=blocks[0]
    if BEGIN in body or END in body:
        if not body.startswith(BEGIN) or body.count(BEGIN)!=1 or body.count(END)!=1:
            raise ValueError('ambiguous managed routes')
        prior, body=body[len(BEGIN):].split(END,1)
        checksum,_,prior=prior.partition('\n')
        if checksum!='    # '+hashlib.sha256(prior.encode()).hexdigest():
            raise ValueError('edited managed routes')
        if not site and ('/srv/mbox-site' in prior):
            raise ValueError('existing managed site, choose replace to update')
    if re.search(r'(?m)^\s*(include|import|route|redir|rewrite|return|handle_errors|location\s+~)\b',body):
        raise ValueError('custom routing, integrate manually')
    if base in body:
        if kind!='caddy' or any(line not in body.splitlines() for line in (
            f'    @mbox_health path {base}/health',f'    reverse_proxy @mbox_health {listen}',
            f'    @mbox path {base}/api/v1/*',f'    reverse_proxy @mbox {listen}')):
            raise ValueError('existing API, check manually')
        added=site
    else:
        if '@mbox_origin' in body:
            raise ValueError('existing matcher')
        added=routes(kind,base,listen,site)
    if site:
        if '@public_static' in body or re.search(r'(?m)^\s*(?:location\s+=|handle(?:_path)?\s+/|@\S+\s+path\s+/\s)',body):
            raise ValueError('existing public routes, use site caddy or merge manually')
    if not added:
        return text
    return ''.join(lines[:i+1])+BEGIN+'    # '+hashlib.sha256(added.encode()).hexdigest()+'\n'+added+END+body+''.join(lines[j:])


def publish(path, kind, old, new):
    if new==old:
        print('WEB_UNCHANGED')
        return
    folder = Path(tempfile.mkdtemp(prefix='mbox-web-',dir='/root'))
    backup=folder/path.name
    shutil.copy2(path,backup)
    print('BACKUP',backup)
    def replace(data):
        if path.is_symlink():
            raise ValueError('symlink')
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
            tmp=Path(out.name)
            try:
                out.write(data.encode())
                out.flush()
                os.fchmod(out.fileno(),stat.S_IMODE(backup.stat().st_mode))
                os.fsync(out.fileno())
                os.replace(tmp,path)
            finally:
                tmp.unlink(missing_ok=True)
    check=['nginx','-t'] if kind=='nginx' else ['caddy','validate','--config',str(path)]
    reload=['systemctl','reload',kind+'.service']
    if path.read_text()!=old:
        raise ValueError('concurrent configuration change')
    replace(new)
    try:
        subprocess.run(check,check=True)
        subprocess.run(reload,check=True)
    except BaseException:
        replace(old)
        subprocess.run(reload)
        raise
    print('WEB_UPDATED')


def main():
    if os.geteuid()!=0:
        raise ValueError('root required')
    cfg=configparser.ConfigParser(interpolation=None)
    cfg.read('/etc/mbox/mbox.conf')
    srv=cfg['server']
    host=urlsplit(srv['origin_url']).hostname
    base,listen=srv['base_path'],srv['listen']
    site=runpy.run_path(str(Path(__file__).parent/'mbox-subscription/caddy_route.py'))['current_site_route']()
    print('Origin',host,'| 80/443 | Caddy, nginx, Xray and other listeners')
    if shutil.which('ss'):
        subprocess.run(['ss','-H','-lntup','( sport = :80 or sport = :443 )'])
    for name in ('caddy','nginx','xray','sing-box'):
        if not subprocess.run(['systemctl','is-active','--quiet',name+'.service']).returncode:
            print(name,'active')
    mode=input('Existing HTTPS host: manual [Enter], keep existing site [k], replace public paths [r, dedicated host], static site only [s, existing Caddy with imports]: ')
    if mode == 's':
        cmd = ['mboxctl','site','caddy','--shared']
        subprocess.run(cmd, check=True)
        if input('Backup, reload Caddy and check public HTTPS? WebSockets may reconnect. Type APPLY: ') == 'APPLY':
            subprocess.run(cmd+['--apply'], check=True)
        return
    kind=input('caddy [Enter] / nginx: ').strip() or 'caddy'
    if kind not in ('caddy','nginx'):
        raise ValueError('unknown frontend')
    if mode not in ('k','r'):
        print('Private routing snippet. Merge inside the HTTPS host manually.')
        print(routes(kind,base,listen,site))
        return
    if mode=='r' and not Path('/srv/mbox-site/index.html').is_file():
        raise ValueError('install a site before enabling routes')
    path=Path('/etc/caddy/Caddyfile' if kind=='caddy' else input('Absolute path of active nginx site file (real file, not symlink): '))
    if (not path.is_absolute() or path.resolve()!=path or not path.is_file() or
        (kind=='nginx' and not path.is_relative_to('/etc/nginx')) or
        path.stat().st_size>262144 or path.stat().st_uid or path.stat().st_mode & 0o022):
        raise ValueError('unsafe config file')
    if subprocess.run(['systemctl','is-active','--quiet',kind+'.service']).returncode:
        raise ValueError('frontend is not running')
    old=path.read_text()
    new=merge(old,kind,host,base,listen,site if mode=='r' else '')
    if input(f'{kind} {path} {host} mode={mode}. Backup, validate and reload? Type APPLY: ')=='APPLY':
        publish(path,kind,old,new)


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as err:
        sys.exit(f'WEB_REVIEW: {err}. Inspect backup if present. For manual integration run mboxctl origin caddy.')
