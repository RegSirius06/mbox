#!/usr/bin/python3
"""Root-only, fixed-scope Linux lab routing. No shell expansion or user scripts."""
import ipaddress
import json
import os
import pathlib
import pwd
import subprocess
import sys

ROOT = pathlib.Path('/etc/mbox-desktop')
RUN = pathlib.Path('/run/mbox-desktop')
PRIVATE = RUN / 'private'
STATE = RUN / 'net-state.json'
TUN = 'mboxdev0'
TABLE = '51872'
PREFS = ('10000', '10001')
NFT = 'mbox_desktop_dev'
USER = 'mbox-vpn'


def run(*args, data=None, check=True):
    p = subprocess.run(args, input=data, text=True, capture_output=True, check=False)
    if check and p.returncode:
        raise RuntimeError(f'{args[0]} {args[1]} failed: {p.stderr.strip()}')
    return p


def ip4(value):
    ip = ipaddress.IPv4Address(value)
    if ip.is_loopback or ip.is_unspecified or ip.is_multicast or ip.is_link_local:
        raise ValueError('carrier must be a nonlocal unicast IPv4 address')
    return str(ip)


def load_config(root=ROOT):
    from urllib.parse import urlsplit
    cfg = json.loads((root / 'desktop.json').read_text())
    core = json.loads((root / 'client.json').read_text())
    base = urlsplit(core['transport']['url'])
    if base.scheme != 'https' or not base.hostname or base.username or base.password or base.query or base.fragment:
        raise ValueError('client transport must be HTTPS')
    mode = cfg.get('transport', 'auto')
    if mode not in ('auto', 'quic', 'https') or type(cfg.get('active', True)) is not bool:
        raise ValueError('invalid transport or maintenance mode')
    https = None if mode == 'quic' else (ip4(cfg['https_ip']), base.port or 443)
    quic = None
    if mode != 'https':
        q = urlsplit(cfg['quic_remote'])
        if q.scheme != 'https' or q.username or q.password or q.query or q.fragment or q.path not in ('', '/') or not q.port:
            raise ValueError('QUIC remote must be https://IPv4:port')
        quic = (ip4(q.hostname), q.port)
        name = cfg['quic_server_name']
        if not isinstance(name, str) or not name or len(name) > 253 or not all(c.isascii() and (c.isalnum() or c in '.-') for c in name):
            raise ValueError('invalid QUIC certificate name')
    dns = cfg.get('dns', ['1.1.1.1', '9.9.9.9'])
    if not isinstance(dns, list) or not 1 <= len(dns) <= 4:
        raise ValueError('provide 1–4 numeric DNS resolvers')
    dns = [str(ipaddress.ip_address(x)) for x in dns]
    if any(ipaddress.ip_address(x).is_loopback or ipaddress.ip_address(x).is_unspecified or ipaddress.ip_address(x).is_multicast for x in dns):
        raise ValueError('invalid DNS resolver')
    if not core['transport'].get('enable_udp'):
        raise ValueError('transport.enable_udp must be true for DNS/UDP')
    for key in ('psk_file', 'server_public_key_file'):
        p = pathlib.Path(core['crypto'][key])
        if not p.is_absolute() or p.parent != root or p.is_symlink() or not p.is_file():
            raise ValueError('keys must be regular files directly under /etc/mbox-desktop')
    defaults = ['/api/v1/session', '/api/v1/events/', '/api/v1/sync/', '/api/v1/session/']
    cam = core.get('camouflage', {})
    paths = [base.path + cam.get(k, v) for k, v in zip(('open_path','up_path','down_path','close_path'), defaults)]
    if any(not p.startswith('/') or ',' in p or any(not (c.isascii() and (c.isalnum() or c in '/-._~%')) for c in p) for p in paths):
        raise ValueError('invalid QUIC paths')
    return cfg, https, quic, dns, paths


def firewall(uid, https, quic):
    rules = [f'table inet {NFT} {{', ' chain output { type filter hook output priority 100; policy drop;',
             '  oifname "lo" accept', f'  meta skuid != {uid} oifname "{TUN}" accept']
    for proto, endpoint in (('tcp', https), ('udp', quic)):
        if endpoint:
            addr, port = endpoint
            rules.append(f'  meta skuid {uid} ip daddr {addr} {proto} dport {port} accept')
    # No blanket established/LAN/DNS bypass. DHCP/roaming not validated.
    rules += [' }', '}']
    return '\n'.join(rules) + '\n'


def write(path, content, mode=0o600):
    with open(path, 'x') as f:
        os.fchmod(f.fileno(), mode)
        f.write(content)


def cleanup(st):
    # Keep firewall until all owned routing state has been removed. On error
    # leave the guard and state in place for administrator inspection/retry.
    while st['undo']:
        args = st['undo'][-1]
        p = run(*args, check=False)
        if p.returncode:
            raise RuntimeError(f'cleanup incomplete; firewall retained: {args}: {p.stderr.strip()}')
        st['undo'].pop()
        save(st)
    run('nft', 'delete', 'table', 'inet', NFT)
    STATE.unlink()


def save(st):
    tmp = STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(st))
    os.chmod(tmp, 0o600)
    tmp.replace(STATE)


def up():
    if STATE.exists():
        raise RuntimeError('existing MBox guard state; inspect before restarting')
    cfg, https, quic, dns, paths = load_config()
    user = pwd.getpwnam(USER)
    if run('ip', 'link', 'show', 'dev', TUN, check=False).returncode == 0:
        raise RuntimeError('TUN name already in use')
    if run('nft', 'list', 'table', 'inet', NFT, check=False).returncode == 0:
        raise RuntimeError('firewall table already in use')
    for fam in ('-4', '-6'):
        rules = run('ip', fam, 'rule', 'show').stdout.splitlines()
        if any(line.split(':', 1)[0].strip() in PREFS for line in rules):
            raise RuntimeError('routing rule priority already in use')
        p = run('ip', fam, 'route', 'show', 'table', TABLE, check=False)
        if p.stdout.strip():
            raise RuntimeError('routing table already in use')
    # HEV's upstream routing example disables strict reverse-path filtering.
    # Fail before touching routes if the host uses strict filtering; do not
    # change unrelated sysctls automatically.
    all_rpf = int(pathlib.Path('/proc/sys/net/ipv4/conf/all/rp_filter').read_text())
    for rp in pathlib.Path('/proc/sys/net/ipv4/conf').glob('*/rp_filter'):
        if rp.parent.name not in ('all', 'default', 'lo') and max(all_rpf, int(rp.read_text())) == 1:
            raise RuntimeError('strict rp_filter detected; use loose mode on a dedicated lab VM')
    if not run('systemctl', 'is-active', 'systemd-resolved.service', check=False).stdout.strip() == 'active':
        raise RuntimeError('systemd-resolved must be active in this milestone')
    if pathlib.Path('/etc/resolv.conf').resolve() != pathlib.Path('/run/systemd/resolve/stub-resolv.conf'):
        raise RuntimeError('use systemd-resolved stub /etc/resolv.conf on the lab VM')
    RUN.mkdir(mode=0o755, exist_ok=True)
    if RUN.is_symlink() or RUN.stat().st_uid != 0 or RUN.stat().st_mode & 0o022:
        raise RuntimeError('unsafe runtime root')
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    if PRIVATE.is_symlink() or not PRIVATE.is_dir():
        raise RuntimeError('unsafe private directory')
    os.chown(PRIVATE, user.pw_uid, user.pw_gid)
    os.chmod(PRIVATE, 0o700)
    # Only root writes env/HEV config. Worker can read, not modify them.
    env = RUN / 'core.env'
    hev = RUN / 'hev.yml'
    for p in (env, hev):
        p.unlink(missing_ok=True)
    write(env, '\n'.join([f'MBOX_DESKTOP_SOCKS_UNIX={PRIVATE}/socks', f'MBOX_MBD3_CARRIERS={PRIVATE}/carriers.json', 'MBOX_DESKTOP_DIRECT_HTTPS=1', f'MBOX_CONNECT_IP={https[0] if https else ""}', 'MBOX_UDP_MODE=streams'])+'\n')
    write(hev, f'''tunnel:\n  name: {TUN}\n  mtu: 1400\n  multi-queue: false\n  ipv4: 198.18.0.1\n  ipv6: 'fd71:6d62:6f78::1'\n  icmp: 'off'\nsocks5:\n  address: '{PRIVATE}/socks'\n  port: 0\n  udp: 'tcp'\nmisc:\n  log-level: warn\n''', 0o640)
    os.chown(hev, 0, user.pw_gid)
    # Private directory is owned by a dedicated non-login service user, not
    # a regular desktop account. Root never follows a file in that directory.
    descriptor = dict(generation=1, https_generation=1, quic_generation=1,
                      https='direct' if https else '', quic=str(PRIVATE/'quic') if quic else '',
                      failback=bool(https and quic), active=cfg.get('active', True))
    # Write as the service user, so a compromised worker cannot redirect root.
    run('runuser', '-u', USER, '--', '/usr/bin/python3', '-c',
        'import pathlib,sys; p=pathlib.Path(sys.argv[1]); p.unlink(missing_ok=True); p.write_text(sys.argv[2])',
        str(PRIVATE/'carriers.json'), json.dumps(descriptor))
    qenv = RUN / 'quic.env'
    qenv.unlink(missing_ok=True)
    if quic:
        ca = ROOT / 'quic-ca.pem'
        if ca.exists() and (ca.is_symlink() or not ca.is_file()):
            raise ValueError('invalid QUIC CA file')
        write(qenv, 'QUIC_REMOTE=https://%s:%s\nQUIC_NAME=%s\nQUIC_PATHS=%s\nQUIC_CA=%s\n' % (*quic, cfg['quic_server_name'], ','.join(paths), ca if ca.exists() else ''))
    # Install firewall FIRST; no unprotected interval during route changes.
    run('nft', '-f', '-', data=firewall(user.pw_uid, https, quic))
    st = {'undo': []}
    save(st)
    def step(args, undo):
        run(*args)
        st['undo'].append(undo)
        save(st)
    try:
        step(['ip','tuntap','add','dev',TUN,'mode','tun','user',str(user.pw_uid)], ['ip','tuntap','del','dev',TUN,'mode','tun'])
        run('ip','link','set','dev',TUN,'mtu','1400','up')
        for fam in ('-4','-6'):
            step(['ip',fam,'route','add','default','dev',TUN,'table',TABLE], ['ip',fam,'route','del','default','dev',TUN,'table',TABLE])
            step(['ip',fam,'rule','add','pref',PREFS[0],'uidrange',f'{user.pw_uid}-{user.pw_uid}','lookup','main'], ['ip',fam,'rule','del','pref',PREFS[0],'uidrange',f'{user.pw_uid}-{user.pw_uid}','lookup','main'])
            step(['ip',fam,'rule','add','pref',PREFS[1],'lookup',TABLE], ['ip',fam,'rule','del','pref',PREFS[1],'lookup',TABLE])
        step(['resolvectl','dns',TUN,*dns], ['resolvectl','revert',TUN])
        run('resolvectl','domain',TUN,'~.')
        run('resolvectl','default-route',TUN,'yes')
        run('resolvectl','flush-caches')
    except Exception:
        # Do not silently restore direct connectivity on partial activation.
        print('MBox setup failed after guard activation; run explicit recovery from local console.', file=sys.stderr)
        raise


def main():
    if os.geteuid() != 0:
        raise RuntimeError('root network helper only')
    if len(sys.argv) != 2 or sys.argv[1] not in ('up','down'):
        raise RuntimeError('usage: net.py up|down')
    if sys.argv[1] == 'up':
        up()
    elif STATE.exists():
        cleanup(json.loads(STATE.read_text()))
    elif run('nft','list','table','inet',NFT,check=False).returncode == 0:
        raise RuntimeError('guard exists without state; inspect manually')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'MBox network: {e}', file=sys.stderr)
        sys.exit(1)
