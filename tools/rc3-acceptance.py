#!/usr/bin/env python3
"""Offline RC3 checks for private lab evidence. Never print raw packets or user rows."""
import argparse
from collections import Counter
import configparser
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

EVENT = re.compile(r'^\S+Z mono_ms=(\d+) seq=(\d+) source=(?:USER|CORE|ANDROID|APP) event=([A-Z0-9_:-]{1,96})(?: dropped=(\d+))?$')
OBSERVE = re.compile(
    r'(?:APP_PROCESS_STARTED|SCREEN_(?:OFF|ON)|ANDROID_(?:DOZE_(?:ENTER|EXIT)|(?:LOST|AVAILABLE)_(?:WIFI|MOBILE|OTHER))'
    r'|NETWORK_(?:LOST|CHANGED)|USER_(?:CONNECT|DISCONNECT|RECONNECT)|CORE_(?:STARTED_MBD3|EXIT(?:_NETWORK_CHANGE)?)'
    r'|RECOVERY_(?:DEFERRED_SLEEP|RESUMED_WAKE|WAKE_SIGNAL)|MBD3_(?:APTCP_BOUND|CARRIER_(?:LOST|RESUMED)'
    r'|(?:MANUAL|AUTO)_RECONNECT|PASSIVE_(?:WAIT|RESUME)|PLANNED_SWITCH|RECOVERY_(?:WAKE_RETRY|MS_\d+)'
    r'|(?:OPEN|RESUME|PREFLIGHT)_(?:OK|FAILED)_(?:QUIC|HTTPS)|SWITCH_(?:QUIC_TO_HTTPS|HTTPS_TO_QUIC)'
    r'|PATH_VERIFIED_(?:QUIC|HTTPS)_GEN_\d+))')


def sleep_trace(lines):
    last = off = previous = None
    trace, intervals = [], []
    gaps = drops = seen = 0
    for line in lines:
        match = EVENT.fullmatch(line.strip())
        if not match:
            continue
        ms, seq, name, lost = match.groups()
        ms, seq = int(ms), int(seq)
        if previous is not None and (seq <= previous or ms < last):
            off = None
            trace.append([ms,'PROCESS_OR_CLOCK_RESET'])
        elif previous is not None:
            gaps += seq - previous - 1
        previous, last = seq, ms
        drops += int(lost or 0)
        seen += 1
        if not OBSERVE.fullmatch(name):
            continue
        trace.append([ms,name])
        if name == 'SCREEN_OFF':
            off = ms
        if name == 'SCREEN_ON' and off is not None:
            intervals.append(ms - off)
            off = None
    if not seen:
        raise ValueError('no RC3 records')
    return dict(records=seen, sleep_ms=intervals, sequence_gaps=gaps, reported_drops=drops,
                trace=trace, incomplete_window=off is not None)


def capture(lines, allowed):
    # Pre-filter on the sending station, before firewall/NAT. No DNS names, MAC
    # or destination IPs leave this function. Unclassified traffic needs review.
    stats = Counter()
    for line in lines:
        ip4, ip6, tcp, udp = line.rstrip('\r\n').split('\t')
        if not ip4 and not ip6:
            continue
        if (ip4 and ip6) or (tcp and udp) or ',' in line:
            stats['ambiguous'] += 1
            continue
        addr = ipaddress.ip_address(ip4 or ip6)
        family = 'v%d_' % addr.version
        proto = 'tcp' if tcp else 'udp' if udp else 'other'
        port = int(tcp or udp or 0)
        if port in (53,853):
            key = 'dns_or_dot_'+proto
        elif (proto, addr, port) in allowed:
            key = 'outer_'+proto
        elif addr.is_multicast or addr.is_link_local:
            key = 'local_'+proto
        else:
            key = 'review_'+proto
        stats[family+key] += 1
    if not stats:
        raise ValueError('no IP traffic')
    return dict(stats)


def traffic(data):
    """Check all JSON totals without printing package names, labels or byte counts."""
    def require(ok):
        if not ok:
            raise ValueError('invalid report')
    def pair(obj, extra=()):
        require(set(obj)=={'rx_bytes','tx_bytes','total_bytes',*extra})
        x,y=obj['rx_bytes'],obj['tx_bytes']
        require(all(type(v) is int and v>=0 for v in (x,y,obj['total_bytes'])))
        require(x+y==obj['total_bytes'])
        return x,y
    def add(a,b):
        return a[0]+b[0], a[1]+b[1]
    require(set(data)=={'format_version','generated_utc','period','local_date','first_sample_utc',
                        'last_sample_utc','network_filter','transport_filter','incomplete','summary','apps','series'})
    require(data['format_version']==1 and data['incomplete'] is False)
    require(data['period'] in ('session','today','7d','30d','all'))
    require(data['transport_filter'] in ('','QUIC','HTTPS') and data['network_filter'] in ('','WIFI','MOBILE','OTHER'))
    def check_group(g,fields):
        result={}
        subtotal=(0,0)
        for row in g['breakdown']:
            p,n=row['transport'],row['network']
            require(p in ('QUIC','HTTPS') and n in ('WIFI','MOBILE','OTHER'))
            require(data['transport_filter'] in ('',p) and data['network_filter'] in ('',n))
            require((p,n) not in result)
            result[p,n]=pair(row,('transport','network'))
            subtotal=add(subtotal,result[p,n])
        require(subtotal==pair(g,('breakdown',*fields)))
        return result
    expected=check_group(data['summary'],())
    actual={}
    packages=set()
    for app in data['apps']:
        require(app['package'] not in packages)
        packages.add(app['package'])
        for key,v in check_group(app,('package','name')).items():
            actual[key]=add(actual.get(key,(0,0)),v)
    require(actual==expected)
    totals=(0,0)
    for point in data['series']:
        totals=add(totals,pair(point,('local_time',)))
    require(totals==pair(data['summary'],('breakdown',)))


def digest(value):
    return hashlib.sha256(value).hexdigest()


def origin(root):
    # Read a consistent SQLite snapshot. Include credential material in a
    # single digest per table without serializing any actual row to a file.
    db = root/'var/lib/mbox/users.db'
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    data = {}
    try:
        con.execute('BEGIN')
        if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('integrity check failed')
        for name in ('users','subscription_tokens','subscription_primary'):
            if name!='users' and not con.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone():
                continue
            h = hashlib.sha256()
            for row in con.execute('SELECT * FROM '+name+' ORDER BY 1'):
                h.update(repr(row).encode()+b'\n')
            data[name] = h.hexdigest()
    finally:
        con.close()
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string((root/'etc/mbox/mbox.conf').read_text())
    # Additional defaults/sections after 'config upgrade' are allowed.
    data['config'] = {digest((s+'\0'+k).encode()):digest(v.encode())
                      for s in cfg.sections() for k,v in cfg.items(s)}
    for key in ('server_private_key','server_public_key','origin_hmac_secret'):
        path = Path(cfg.get('server',key))
        if not path.is_absolute():
            raise ValueError('expected absolute file path')
        data[key] = digest((root/path.relative_to('/')).read_bytes())
    for name in ('etc/systemd/system/mbox-server.service','usr/local/bin/mbox-server',
                 'usr/local/bin/mbox-native-quic','etc/mbox/relay-rotation.json',
                 'etc/mbox/relay-deploy.json'):
        file = root/name
        if file.is_file() or name.endswith(('mbox-server.service','mbox-server')):
            data[name] = digest(file.read_bytes())
    return data


def differences(before, after, rollback):
    changed = []
    for key,value in before.items():
        if key == 'usr/local/bin/mbox-server' and not rollback:
            continue
        if key == 'config':
            if any(after['config'].get(k)!=v for k,v in value.items()):
                changed.append(key)
        elif after.get(key)!=value:
            changed.append(key)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation',required=True)
    sub.add_parser('sleep').add_argument('journal',type=Path)
    sub.add_parser('traffic').add_argument('report',type=Path)
    p=sub.add_parser('capture')
    p.add_argument('--outer',action='append',nargs=3,metavar=('PROTOCOL','ADDRESS','PORT'),default=[])
    for name in ('before','after','rollback'):
        sub.add_parser(name).add_argument('file',type=Path)
    args = parser.parse_args()
    if args.operation=='sleep':
        with args.journal.open() as f:
            print(json.dumps(sleep_trace(f),indent=2))
    elif args.operation=='traffic':
        traffic(json.loads(args.report.read_text()))
        print('TRAFFIC_TOTALS_OK')
    elif args.operation=='capture':
        allowed={(proto,ipaddress.ip_address(addr),int(port)) for proto,addr,port in args.outer}
        result=capture(sys.stdin,allowed)
        print(json.dumps(result,indent=2))
        if any('review' in k or 'dns' in k or 'ambiguous' in k for k in result):
            return 1
    else:
        snapshot=origin(Path('/'))
        if args.operation=='before':
            with os.fdopen(os.open(args.file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:
                json.dump(snapshot,f)
            print('PRIVATE_BASELINE_WRITTEN')
        else:
            changed=differences(json.loads(args.file.read_text()),snapshot,args.operation=='rollback')
            print('STATE_CHANGED' if changed else 'STATE_PRESERVED')
            return int(bool(changed))
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('CHECK_INCONCLUSIVE '+type(exc).__name__, file=sys.stderr)
        sys.exit(2)
