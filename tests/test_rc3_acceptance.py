import ipaddress
import json
from pathlib import Path
import runpy
import sqlite3

import pytest

tool=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/rc3-acceptance.py'))


def test_native_ipv6_and_local_dns_need_review():
    allowed={('udp',ipaddress.ip_address('192.0.2.1'),443)}
    rows=['192.0.2.1\t\t\t443\n','\t2001:db8::1\t443\t\n','192.0.2.1\t\t\t53\n',
          '\tfe80::1\t853\t\n','\tff02::1\t\t\n','192.0.2.1\t\t443\t\n']
    assert tool['capture'](rows,allowed)==dict(v4_outer_udp=1,v6_review_tcp=1,v4_dns_or_dot_udp=1,
            v6_dns_or_dot_tcp=1,v6_local_other=1,v4_review_tcp=1)
    with pytest.raises(ValueError):
        tool['capture']([],allowed)


def test_trace_never_echoes_arbitrary_fields():
    def event(t,seq,name):
        return f'2026-01-01T00:00:00Z mono_ms={t} seq={seq} source=APP event={name}'
    data=tool['sleep_trace'](['ignore',event(1,1,'SCREEN_OFF'),event(5,2,'PRIVATE_LABEL'),
            event(101,4,'SCREEN_ON dropped=1'),event(102,5,'MBD3_SWITCH_QUIC_TO_HTTPS'),
            event(130,6,'SCREEN_OFF'),event(10,1,'APP_PROCESS_STARTED'),event(20,2,'SCREEN_ON')])
    assert data['sleep_ms']==[100] and data['sequence_gaps']==data['reported_drops']==1
    assert 'MBD3_SWITCH_QUIC_TO_HTTPS' in str(data) and 'PRIVATE' not in str(data)
    with pytest.raises(ValueError):
        tool['sleep_trace'](['no records'])


def test_private_origin_baseline_handles_wal_and_rollback(tmp_path):
    def write(name,text):
        p=tmp_path/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(text)
    for name in ['etc/systemd/system/mbox-server.service','usr/local/bin/mbox-server',
                 'etc/mbox/a','etc/mbox/b','etc/mbox/c']:
        write(name,'fixture text')
    cfg='[server]\nserver_private_key=/etc/mbox/a\nserver_public_key=/etc/mbox/b\norigin_hmac_secret=/etc/mbox/c\n'
    write('etc/mbox/mbox.conf',cfg)
    (tmp_path/'var/lib/mbox').mkdir(parents=True)
    con=sqlite3.connect(tmp_path/'var/lib/mbox/users.db')
    con.executescript('''PRAGMA journal_mode=WAL;
        CREATE TABLE users(id TEXT PRIMARY KEY,enabled INTEGER);
        CREATE TABLE subscription_primary(user_id TEXT PRIMARY KEY);
        INSERT INTO users VALUES('private fixture',1);''')
    before=tool['origin'](tmp_path)
    assert 'fixture' not in json.dumps(before)
    write('usr/local/bin/mbox-server','new binary')
    write('etc/mbox/mbox.conf',cfg+'new_default=true\n')
    after=tool['origin'](tmp_path)
    assert not tool['differences'](before,after,False)
    assert tool['differences'](before,after,True)==['usr/local/bin/mbox-server']
    con.executescript("UPDATE users SET enabled=0; INSERT INTO subscription_primary VALUES('changed');")
    write('etc/mbox/a','changed')
    assert set(tool['differences'](before,tool['origin'](tmp_path),False))=={
        'users','subscription_primary','server_private_key'}
    con.close()


def test_traffic_consistency_and_unknown_fields():
    counters=dict(rx_bytes=4,tx_bytes=3,total_bytes=7)
    summary=dict(counters,breakdown=[dict(counters,transport='QUIC',network='WIFI')])
    report=dict(format_version=1,period='today',local_date='2026-12-17',generated_utc='2026-12-17T00:00:00Z',
                first_sample_utc=None,last_sample_utc=None,network_filter='WIFI',transport_filter='',
                incomplete=False,summary=summary,apps=[dict(summary,package=None,name='Unknown')],
                series=[dict(counters,local_time='00:00')])
    tool['traffic'](report)
    for diff in (dict(network_filter='MOBILE'),dict(series=[]),dict(incomplete=True),
                 dict(apps=report['apps']*2),dict(unexpected='field')):
        with pytest.raises(ValueError):
            tool['traffic'](dict(report,**diff))
