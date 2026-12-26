#!/usr/bin/env python3
"""SSH-only MBox administration preview. Stdlib only; no public HTTP listener.

Reads the existing SQLite users table, delegates every mutation to mboxctl.
Never stores or logs provisioning links. Run behind a root-owned Unix socket.
"""
import argparse
import base64
import configparser
from collections import deque
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
_cfg_spec = spec_from_file_location('mbox_browser_config_settings', Path(__file__).with_name('config_ui.py'))
config_ui = module_from_spec(_cfg_spec)
_cfg_spec.loader.exec_module(config_ui)
import re
import secrets
import socket
import socketserver
import sqlite3
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit

MAX_BODY = 16 * 1024
USER_ID = re.compile(r"[A-Za-z0-9._-]{1,63}\Z")
SESSIONS = {}
SESSION_LIFETIME = 60 * 60
ADMIN = None


# MBOX_BETA44_MONITOR: one bounded, authenticated observation; no idle polling.
import threading
import selectors
import math

MONITOR_DIR = Path('/etc/mbox-admin/relay-monitor')
MONITOR_LOCK = threading.Lock()
MONITOR_JOB = None
MONITOR_DURATIONS = (0, 300, 900, 1800, 3600)
MONITOR_INTERVALS = (5, 10, 30)


def monitor_settings():
    # Only root-provisioned fixed target and pinned host key; never supplied by HTTP.
    for p in (MONITOR_DIR, MONITOR_DIR/'config.json', MONITOR_DIR/'id_ed25519', MONITOR_DIR/'known_hosts'):
        s = p.lstat()
        expected = stat.S_ISDIR if p == MONITOR_DIR else stat.S_ISREG
        if not expected(s.st_mode) or s.st_uid != 0 or s.st_mode & 0o077:
            raise ValueError('Unsafe monitor files')
    host = json.loads((MONITOR_DIR/'config.json').read_text())['host']
    if not isinstance(host, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.-]*', host):
        raise ValueError('Invalid monitor target')
    return ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile='+str(MONITOR_DIR/'known_hosts'),
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'ConnectTimeout=8',
            '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2',
            '-i', str(MONITOR_DIR/'id_ed25519'), host, 'mbox-monitor']


def monitor_row(raw):
    obj = json.loads(raw)
    keys = ('elapsed_s', 'cpu_pct', 'rss_kib', 'workers', 'active_slots', 'max_slots', 'incomplete', 'turnover')
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ValueError('Invalid sample')
    for k in keys[:6]:
        v = obj[k]
        if v is None and k in ('cpu_pct', 'active_slots'):
            continue
        if type(v) not in (int, float) or v < 0 or v > 10**12 or not math.isfinite(v):
            raise ValueError('Invalid sample')
    if not 1 <= obj['max_slots'] <= 128 or (obj['active_slots'] is not None and obj['active_slots'] > obj['max_slots']):
        raise ValueError('Invalid sample')
    if any(type(obj[k]) is not bool for k in keys[6:]):
        raise ValueError('Invalid sample')
    return obj


def monitor_worker(job, argv):
    p = None
    outcome = 'finished'
    try:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, close_fds=True)
        p.stdin.write((json.dumps({'duration':job['duration'], 'interval':job['interval']})+'\n').encode())
        p.stdin.close()
        deadline = time.monotonic() + job['duration'] + 25
        buffer = b''
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout, selectors.EVENT_READ)
            while not job['stop'].is_set():
                if time.monotonic() >= deadline:
                    raise RuntimeError('timeout')
                if not sel.select(0.5):
                    continue
                chunk = os.read(p.stdout.fileno(), 4096)
                if not chunk:
                    break
                buffer += chunk
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    if len(line) > 2048:
                        raise ValueError('sample size')
                    row = monitor_row(line)
                    with MONITOR_LOCK:
                        if len(job['samples']) >= 723:
                            raise ValueError('sample limit')
                        job['samples'].append(row)
                if len(buffer) > 2048:
                    raise ValueError('sample size')
        if job['stop'].is_set():
            outcome = 'stopped'
        elif buffer or p.wait(timeout=3) != 0 or not job['samples']:
            outcome = 'error'
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        outcome = 'error'
    finally:
        if p is not None:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    p.kill(); p.wait()
            if p.stdout: p.stdout.close()
            if p.stdin: p.stdin.close()
        with MONITOR_LOCK:
            job['state'] = outcome


def monitor_start(data):
    global MONITOR_JOB
    duration, interval = data.get('duration'), data.get('interval')
    if type(duration) is not int or type(interval) is not int or duration not in MONITOR_DURATIONS or interval not in MONITOR_INTERVALS:
        raise ValueError('Invalid monitoring interval or duration')
    try: argv = monitor_settings()
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('Configure SSH monitoring on VPS first')
    with MONITOR_LOCK:
        if MONITOR_JOB and MONITOR_JOB['state'] == 'running':
            raise ValueError('Monitoring already running')
        job = {'state':'running', 'duration':duration, 'interval':interval, 'samples':[], 'stop':threading.Event()}
        MONITOR_JOB = job
        threading.Thread(target=monitor_worker, args=(job,argv), daemon=True).start()
    return {'ok':True}


def monitor_status():
    with MONITOR_LOCK:
        if MONITOR_JOB is None:
            return {'state':'idle', 'samples':[]}
        return {k: list(v) if k == 'samples' else v for k,v in MONITOR_JOB.items() if k != 'stop'}


def monitor_stop():
    with MONITOR_LOCK:
        if MONITOR_JOB and MONITOR_JOB['state'] == 'running':
            MONITOR_JOB['stop'].set()
    return {'ok':True}



def validate_uid(value):
    if not isinstance(value, str) or not USER_ID.fullmatch(value) or value.startswith('-'):
        raise ValueError('Invalid user ID (1..63 characters: letters, digits, . _ -; cannot start with -)')
    return value


def password_digest(password, salt):
    if len(password) < 12:
        raise ValueError('Administrator password must be at least 12 characters')
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=32)


def create_password_file(path, password):
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise ValueError('Password file already exists; refusing to overwrite')
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    salt = secrets.token_bytes(16)
    payload = {'salt': salt.hex(), 'digest': password_digest(password, salt).hex()}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(payload, f)
        f.write('\n')
    os.chmod(path, 0o600)


def load_password(path):
    path = Path(path)
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError('Password file permissions must be 0600 and file must not be symlink')
    d = json.loads(path.read_text(encoding='utf-8'))
    return bytes.fromhex(d['salt']), bytes.fromhex(d['digest'])


# Browser uses a closed command catalogue. Never interpret a command line from HTTP.
# id -> (section, title, fixed argv with optional typed placeholders, confirmation)
OPS = {}
def operation(group, key, title, argv, confirm=False):
    OPS[key] = (group,title,argv.split(),confirm)

for key,title,cmd in (
    ('server-status','Состояние службы','server status'),('admin-status','Состояние панели','admin status'),
    ('status','Общий статус','status'),('validate','Проверить конфигурацию','config validate'),
    ('logs','События службы','logs --lines :lines'),('paths','Файлы Origin','origin paths'),
    ('caddy','Фрагмент Caddy для Origin','origin caddy'),('db','Проверить базу','db check'),
    ('assetlinks','Android Asset Links','android assetlinks --sha256-cert :fingerprint')):
    operation('Сервер',key,title,cmd)
for key,title,cmd in (
    ('start','Запустить Origin','server start'),('restart','Перезапустить Origin','server restart'),
    ('stop','Остановить Origin','server stop'),('sync','Синхронизировать конфигурацию','sync'),
    ('upgrade','Обновить формат конфигурации','config upgrade'),('vacuum','Уплотнить SQLite','db vacuum')):
    operation('Сервер',key,title,cmd,True)
for name,title in [('status','Состояние'),('test','Проверить маршрут'),('enable','Включить и перезапустить Origin'),
                   ('disable','Отключить и перезапустить Origin'),('simulate','Симуляция без сетевых запросов')]:
    operation('Фоновый трафик','cover-'+name,title,'cover '+name+(' --hours :hours' if name=='simulate' else ''),name in ('enable','disable'))
operation('Фоновый трафик','cover-seed','Повторяемая симуляция','cover simulate --hours :hours --seed :seed')
for key,title,cmd,change in (
    ('site','Текущий сайт','site status',False),('verify','Проверить публикацию','site verify :target',False),
    ('choose','Сменить сайт Origin','site set :theme',True),('custom','Импорт из /srv/mbox-import','site set --from-dir /srv/mbox-import',True),
    ('restore','Вернуть предыдущий сайт Origin','site rollback',True),
    ('check-caddy','Проверить маршрут Caddy','site caddy',False),('apply-caddy','Применить маршрут Caddy','site caddy --apply',True),
    ('shared-check','Общий Caddy · проверить маршрут','site caddy --shared',False),
    ('shared-apply','Общий Caddy · подключить сайт и проверить HTTPS','site caddy --shared --apply',True),
    ('shared-undo','Общий Caddy · убрать маршрут сайта','site caddy --shared --undo',True),
    ('preview','Проверить сайт REG.RU','site relay :relaytheme',False),
    ('publish','Опубликовать на REG.RU','site relay :relaytheme --apply',True),
    ('undo','Откатить сайт REG.RU','site relay-rollback --apply',True)):
    operation('Сайты',key,title,cmd,change)
for key,title,cmd,change in (
    ('test','Запрос без авторизации','relay test',False),('stats','Процессы и слоты','relay stats',False),
    ('state','Проверить деплой','relay status',False),('files','Локальные пути','relay paths',False),
    ('plan','Проверить пакет без отправки','relay deploy --dry-run',False),
    ('bundle','Собрать пакет на VPS','relay bundle',True),('deploy','Развернуть на сохранённом хосте','relay deploy',True),
    ('rollback','Восстановить резервную копию релея','relay rollback --backup-id :backupid',True),
    ('profile','Выбрать заранее проверенный профиль SSH','relay configure',True),
    ('bench','Тест собственного /health','relay bench --confirm --requests :requests --rps :rps --concurrency :concurrency --timeout :timeout',True),
    ('uninstall','Удалить таймер и службу ротации','relay rotation uninstall',True)):
    operation('Релей',key,title,cmd,change)
for key,title,cmd,change in (
    ('list','Список копий','backup list',False),('create','Создать и проверить','backup create',True),
    ('verify-copy','Проверить архив','backup verify :archive',False),
    ('preview-prune','Предпросмотр очистки','backup prune --keep :keep --dry-run',False),
    ('prune','Удалить старые копии','backup prune --keep :keep',True)):
    operation('Архивы',key,title,cmd,change)
for key,title,cmd,change in (
    ('user','Карточка пользователя','user show :id',False),('rename','Переименовать и отозвать старые ссылки подписки','user rename :id :newid',True),
    ('expiry-days','Заменить срок доступа, считая от текущего момента','user expiry :id --days :days',True),
    ('expiry','Установить точную дату окончания','user expiry :id --at :date',True),
    ('import-users','Импорт /etc/mbox-admin/users.csv','user import /etc/mbox-admin/users.csv',True),
    ('export-users','Экспорт активных профилей в /root','user export --all-enabled --egress-id :egress',True),
    ('inspect','Проверить профиль без PSK','link inspect /etc/mbox-admin/profile.mbox --redact',False)):
    operation('Пользователи',key,title,cmd,change)

THEMES = ['nebosvod','pulse','duet','pigment','takt']
FIELDS = {
    'theme':('Сайт',['random']+THEMES),'relaytheme':('Сайт',THEMES),'target':('Где проверить',['origin','relay']),
    'lines':('Последние строки журнала, 1–1000','80'),
    'days':('Суток от текущего момента, 1–3650','30'),
    'seed':('Начальное число, 0–18446744073709551615','1'),
    'requests':('Количество запросов, 1–500','40'),'rps':('Запросов в секунду, 1–20','4'),
    'concurrency':('Параллельных запросов, 1–16 с учётом лимита релея','2'),
    'timeout':('Ожидание ответа в секундах, 1–15','5'),
    'hours':('Часы, 1–168','24'),'keep':('Сколько последних оставить','3'),
    'id':('ID пользователя',''),'newid':('Новый ID',''),'date':('Дата с часовым поясом','2027-01-01T00:00:00Z'),
    'egress':('ID выхода',''),'fingerprint':('SHA-256 сертификата Android',''),
    'backupid':('ID копии релея','latest'),'archive':('Имя архива в /root','')}


OP_LIMITS = dict(hours=168, keep=168, lines=1000, days=3650, requests=500,
                 rps=20, concurrency=16, timeout=15, seed=2**64-1)


def op_field(name,value):
    if not isinstance(value,str) or not value or len(value)>180:
        raise ValueError('Проверьте поле '+name)
    if name in ('id','newid'):
        return validate_uid(value)
    if name in OP_LIMITS:
        minimum = 0 if name == 'seed' else 1
        if not re.fullmatch('0|[1-9][0-9]{0,19}',value) or not minimum <= int(value) <= OP_LIMITS[name]:
            raise ValueError(f'Допустимо от {minimum} до {OP_LIMITS[name]}')
        return value
    if name=='archive':
        if not re.fullmatch(r'mbox-(?:backup|preinstall|pre-reinit)-[a-zA-Z0-9_-]+\.tar\.gz',value):
            raise ValueError('Требуется имя резервной копии MBox')
        return '/root/'+value
    if name in ('theme','relaytheme','target'):
        if value not in FIELDS[name][1]:
            raise ValueError('Неизвестный вариант')
    elif not re.fullmatch({'egress':'[a-z][a-z0-9_-]{0,15}','fingerprint':'(?:[a-fA-F0-9]{2}:?){31}[a-fA-F0-9]{2}',
                           'date':r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{5,8}(?:Z|[+-][0-9]{2}:[0-9]{2})',
                           'backupid':'latest|[0-9]{8}-[0-9]{6}-[a-f0-9]{8}'}[name],value):
        raise ValueError('Неверный формат поля '+name)
    return value


def operation_args(data):
    key=data.get('key')
    if not isinstance(key,str) or key not in OPS:
        raise ValueError('Неизвестное действие')
    _,_,template,change=OPS[key]
    if change and data.get('confirm')!=key:
        raise ValueError('Подтвердите действие')
    params=data.get('params',{})
    # A page opened before a server upgrade sends no fields for these two actions.
    if key in ('logs','bench') and params == {}:
        params = {a[1:]:FIELDS[a[1:]][1] for a in template if a.startswith(':')}
    if not isinstance(params,dict) or set(params)!={arg[1:] for arg in template if arg.startswith(':')}:
        raise ValueError('Проверьте параметры')
    args=[op_field(arg[1:],params[arg[1:]]) if arg.startswith(':') else arg for arg in template]
    if key=='bench' and int(params['requests']) > 210 * int(params['rps']):
        raise ValueError('Сократите тест до 210 секунд с запасом на завершение запросов')
    if key=='export-users':
        args+=['--output','/root/mbox-profiles-'+secrets.token_hex(8)+'.tar.gz']
    if key in ('profile','rollback'):
        path=Path('/etc/mbox-admin/relay-target.json' if key=='profile' else '/etc/mbox/relay-deploy.json')
        if not path.is_file() or path.is_symlink() or path.stat().st_uid or path.stat().st_mode & 0o022:
            raise ValueError('Нужен проверенный профиль root на VPS')
        profile=json.loads(path.read_bytes())
        for option,field in [('--ssh','ssh'),('--remote-dir','remote_dir'),('--remote-private-dir','remote_private_dir')]:
            value=profile.get(field)
            pattern=r'[A-Za-z0-9_.]+[A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9.-]*' if field=='ssh' else r'/[A-Za-z0-9_./-]+'
            if not isinstance(value,str) or not re.fullmatch(pattern,value) or '..' in value.split('/'):
                raise ValueError('Недопустимый профиль')
            args+=[option,value]
    return args


class OperationFailure(RuntimeError):
    """Only fixed labels and numeric HTTP codes may reach the browser."""


def operation_error(key, stderr):
    err = (stderr or '').lower()
    if key in ('check-caddy', 'shared-check'):
        # Only fixed diagnostic text may leave the server. Never include stderr.
        for marker, hint in (
            ('shared route installed', 'Уже настроен общий маршрут. Выберите «Общий Caddy · проверить маршрут».'),
            ('existing static or custom route', 'Есть собственные правила сайта. Для файлового сервера на порту 443 выберите «Общий Caddy · проверить маршрут».'),
            ('run mboxctl site set first', 'На VPS нет начальной страницы сайта. Проверьте раздел «Сайт VPS».'),
            ('select a bundled site first', 'Общий маршрут рассчитан на встроенный сайт. Проверьте выбор в разделе «Сайт VPS».'),
            ('expected exactly one standalone', 'Не найден единственный отдельный блок домена. Проверьте структуру Caddyfile.'),
            ('ambiguous origin block', 'Не удалось однозначно определить блок домена Origin в Caddyfile.'),
            ('expected one https host', 'Для домена Origin нужен один HTTPS-маршрут на порту 443.'),
            ('expected existing file server fallback', 'В конце маршрутов домена на порту 443 ожидается файловый сервер.'),
            ('overlap with an existing route', 'Пути сайта пересекаются с действующим маршрутом. Проверьте правила вручную.'),
            ('shared caddy site requires https port 443', 'Для общего маршрута нужен HTTPS на порту 443.'),
            ('failed: systemctl is-active', 'Служба Caddy не активна. Проверьте её состояние на VPS.'),
            ('failed: caddy adapt', 'Caddy не смог разобрать конфигурацию. Проверьте Caddyfile на VPS.'),
            ('unsafe caddyfile', 'Проверьте файл Caddyfile, его владельца, права и размер.'),
            ('site file differs from package', 'Файлы сайта отличаются от встроенной версии. Проверьте их перед изменением маршрута.'),
        ):
            if marker in err:
                return 'Caddy · ' + hint
        cmd = 'mboxctl site caddy' + (' --shared' if key == 'shared-check' else '')
        return 'Проверка Caddy не завершена. Для диагностики на VPS выполните ' + cmd
    if key == 'cover-test':
        match = re.search(r'\[curl=([0-9]{1,3}) http=([0-9]{3})\]', err)
        if not match:
            return 'Не удалось проверить публичный маршрут. Проверьте конфигурацию фонового трафика и curl.'
        code, status = match.groups()
        reason = {'6':'не удалось определить адрес сервера (DNS)', '7':'нет соединения',
                  '28':'время ожидания истекло', '35':'сбой TLS', '60':'ошибка сертификата TLS',
                  '63':'слишком большой ответ'}.get(code)
        if reason is None:
            reason = ('HTTP '+status if status not in ('000','200') else
                      'HTTP 200, неверный формат ответа' if code=='0' else 'ошибка запроса curl '+code)
        return 'Публичный маршрут probe.json · '+reason+'. Проверьте адрес и маршрут на веб-сервере.'
    if key in ('publish','undo') and 'permission denied (publickey' in err:
        return 'REG.RU · Вход по ключу публикации не удался. Откройте «Настроить» и запустите sudo mboxctl relay setup на VPS.'
    if key in ('preview','publish','undo','state','stats','deploy','rollback'):
        match = re.search(r'(refusing custom file|missing managed file) ([a-z0-9_.-]{1,96}(?:/[a-z0-9_.-]{1,96})?)\s*$',err,re.M)
        if match:
            hint = 'Файл изменён или не зарегистрирован' if match[1].startswith('refusing') else 'Отсутствует файл сайта'
            return 'REG.RU · '+hint+' · '+match[2]+'. Проверьте файлы до публикации.'
        for marker, hint in (
            ('site publication key missing','Ключ публикации отсутствует. Выполните sudo mboxctl relay setup на VPS.'),
            ('site_packet_refused','Тема или адрес изменились. Сверьте профиль и запустите sudo mboxctl relay setup --refresh sites.'),
            ('site_target_mismatch','Адрес Origin или маршрут не совпадает с настройкой ключа сайта.'),
            ('site_dir_denied','Проверьте владельца и права на каталоги сайта и резервных копий.'),
            ('unsafe relay site identity','Проверьте владельца и права ключа сайта на VPS.'),
            ('site operation completed but public health failed','Сайт изменён, но HTTPS не отвечает. Не повторяйте публикацию до проверки.'),
            ('public health not ready','HTTPS релея недоступен. Проверьте состояние сайта перед повтором.'),
            ('remote host identification has changed','Изменился ключ хоста. Сверьте отпечаток с REG.RU.'),
            ('host key verification failed','Ключ хоста не подтверждён. Сверьте отпечаток с REG.RU.'),
            ('permission denied (publickey','Вход по ключу не удался. Проверьте логин и авторизацию ключа.'),
            ('unsafe relay check identity','Проверьте владельца и права ключа проверок на VPS.'),
            ('could not resolve hostname','Не удалось определить адрес SSH-сервера.'),
            ('connection refused','Хост отклонил соединение SSH.'),
            ('timed out','Время ожидания истекло. Проверьте доступность хоста.'),
            ('relay deployment profile','Проверьте профиль релея и его права на VPS.'),
            ('missing installed relay template','На VPS отсутствует локальный шаблон релея.'),
            ('relay origin or route mismatch','Маршрут или адрес Origin расходится с настройками релея.'),
            ('invalid directories','Проверьте пути к каталогам релея.'),
            ('missing or unsafe relay files','Проверьте relay.fcgi и relay.json на хостинге.'),
            ('relay ssh failed (exit 255)','Не удалось установить SSH-соединение.'),
            ('relay ssh failed','Удалённая проверка не прошла. Проверьте файлы и права на хостинге.')):
            if marker in err:
                return 'REG.RU · '+hint
        return 'REG.RU · Операция не подтверждена. Проверьте профиль и журнал команды на VPS.'
    return 'Выполнение не подтверждено. Проверьте журнал команды на VPS.'


# UnixServer handles requests sequentially. Keep SSH out of its request loop.
_check_lock = threading.Lock()
_check = {'state':'idle', 'message':'', 'at':0}


def site_key_result(output):
    first=output.partition('\n')[0].strip()
    if re.fullmatch('SITE_KEY_STATUS=(OK|UNSET|FAILED|TARGET|UNREACHABLE|UNSAFE|PERMISSIONS)',first):
        return first.split('=')[1]
    return 'UNKNOWN'


def _probe_relay(ctl):
    site='UNKNOWN'
    try:
        output = run_operation(ctl, {'key':'state'})
        site=site_key_result(output)
        if not re.search(r'(?m)^REMOTE_SHA256=[a-f0-9]{64}$', output):
            raise OperationFailure('Не получен результат проверки релея.')
        state, message = 'ok', 'Статус релея получен по SSH.'
        if 'CANDIDATE_MATCH=False' in output.splitlines():
            message += ' Версия файла на хостинге отличается от локальной.'
    except OperationFailure as exc:
        state, message = 'error', str(exc)
        site=getattr(exc,'site',site)
    except Exception:
        state, message = 'error', 'Проверка недоступна. Проверьте mboxctl и systemd на VPS.'
    with _check_lock:
        _check.update(state=state, message=message, site=site, at=int(time.time()))


def relay_access(ctl, start):
    with _check_lock:
        if start and _check['state'] != 'running' and time.time()-_check['at'] >= 3:
            _check.update(state='running',message='',at=0)
            try:
                threading.Thread(target=_probe_relay, args=(ctl,), daemon=True).start()
            except RuntimeError:
                _check.update(state='error',message='Не удалось запустить проверку.',at=int(time.time()))
        return dict(_check)


def run_operation(ctl,data):
    if not os.path.isabs(ctl):
        raise ValueError('Invalid CLI')
    args=operation_args(data)
    # The panel has ProtectHome and a read-only system. Invoke only this validated argv.
    limit=45 if data['key']=='state' else 240
    proc=subprocess.run(['/usr/bin/systemd-run','--quiet','--wait','--pipe','--collect',
          f'--property=RuntimeMaxSec={limit}','--property=UMask=0077','--setenv=MBOX_ADMIN_BATCH=1',
          ctl,*args],capture_output=True,text=True,errors='replace',timeout=limit+10,stdin=subprocess.DEVNULL)
    if proc.returncode:
        error=OperationFailure(operation_error(data['key'],proc.stderr))
        if data['key']=='state':
            error.site=site_key_result(proc.stdout)
        raise error
    output=proc.stdout.strip()
    if data['key']=='user':
        person=json.loads(output)
        output=json.dumps({k:person.get(k) for k in ('id','state','expires_at','session_limit','created_at')},indent=2)
    if data['key']=='inspect':
        profile=json.loads(output)
        output=json.dumps({'v':profile.get('v'),'egress_id':profile.get('transport',{}).get('egress_id')})
    if data['key'] in ('logs','status','server-status'):
        # Never pass free-form journal entries, headers or URLs to the browser.
        lines=[]
        for line in output.splitlines():
            match=re.search(r'\b(?:Active: (?:active|inactive|failed)|COVER (?:enabled|disabled)|SHUTDOWN (?:signal|complete)|(?:ACTIVE_SESSIONS|WORKERS|REQUESTS)=[0-9]+)\b',line)
            if match:
                lines.append(match[0])
        output='\n'.join(lines) or 'Нет событий для безопасного отображения'
    if data['key']=='export-users':
        output=args[-1]
    return output[:16000] or 'Готово'


class AdminConfig:
    def __init__(self, ctl, db, status, password_path, quic_url='', quic_ca_file=''):
        self.ctl, self.db, self.status = str(ctl), str(db), str(status)
        self.salt, self.digest = load_password(password_path)
        if bool(quic_url) != bool(quic_ca_file):
            raise ValueError('QUIC URL and CA file must be supplied together')
        self.quic_url, self.quic_ca_file = quic_url, quic_ca_file
        self.failures = deque(maxlen=10)
        self.subscription_cli = '/usr/local/bin/mbox-subscription'

    def quic_enabled(self):
        # Read only the authoritative [quic] section; no subprocess or mutations.
        if self.quic_url:
            return True  # legacy URL+CA override
        cp = configparser.ConfigParser(interpolation=None)
        try:
            if not cp.read('/etc/mbox/mbox.conf'):
                return False
            return cp.getboolean('quic', 'enabled', fallback=False)
        except (OSError, ValueError, configparser.Error):
            return False

    def authenticate(self, password):
        now = time.monotonic()
        if len(self.failures) >= 5 and now - self.failures[0] < 60:
            return False
        if not isinstance(password, str) or len(password) > 256:
            self.failures.append(now)
            return False
        try:
            derived = password_digest(password, self.salt)
        except ValueError:
            self.failures.append(now)
            return False
        success = hmac.compare_digest(derived, self.digest)
        if success:
            self.failures.clear()
        else:
            self.failures.append(now)
        return success

    def run(self, *args):
        if not os.path.isabs(self.ctl):
            raise RuntimeError('mboxctl path must be absolute')
        proc = subprocess.run([self.ctl, *args], text=True, capture_output=True,
                              timeout=15, check=False, stdin=subprocess.DEVNULL)
        if proc.returncode:
            # Do not leak secret-bearing stdout/stderr to the browser.
            raise RuntimeError(f'mboxctl exited with code {proc.returncode}; inspect local server logs')
        return proc.stdout.strip()

    def rotation(self, data):
        if not os.path.isabs(self.ctl):
            raise RuntimeError('mboxctl path must be absolute')
        op = data.get('op')
        if op not in ('status','dry-run','restart','enable','disable'):
            raise ValueError('Invalid operation')
        args = [self.ctl, 'relay', 'rotation', op]
        if op in ('enable','dry-run'):
            mode, hours = data.get('mode'), data.get('hours')
            if mode not in ('idle','full') or type(hours) != int or not 1 <= hours <= 168:
                raise ValueError('Invalid mode or interval')
            args.extend(['--mode', mode, '--hours', str(hours)])
        # Keep ProtectHome on the web process. Only this fixed operation runs
        # under the same root SSH identity as the timer.
        proc = subprocess.run(['/usr/bin/systemd-run','--quiet','--wait','--pipe','--collect',
                               '--property=RuntimeMaxSec=210', *args], text=True, capture_output=True,
                              timeout=220, stdin=subprocess.DEVNULL)
        if proc.returncode:
            error=re.search(r'ROTATION_FAILED=([a-z0-9_]{1,64})\b',proc.stderr or '')
            if error:
                raise ValueError('ROTATION_FAILED='+error.group(1))
            raise RuntimeError('Relay maintenance failed')
        return [s for s in proc.stdout.splitlines() if
                re.fullmatch(r'(?:RELAY_ROTATION_[A-Z_]+|ROTATION_RESULT|RELAY_HEALTH)=[A-Za-z0-9=.:+ _-]{1,90}',s)]

    def sub_run(self, *args):
        # Separate allowlisted CLI. Never invoke a shell or pass unbounded data.
        proc = subprocess.run([self.subscription_cli, *args], text=True, capture_output=True,
                              timeout=15, check=False, stdin=subprocess.DEVNULL)
        if proc.returncode:
            raise RuntimeError('subscription operation failed; inspect local server logs')
        return proc.stdout.strip()

    def users(self):
        dbpath = Path(self.db)
        connection = sqlite3.connect(dbpath.as_uri() + '?mode=ro', uri=True, timeout=3)
        connection.row_factory = sqlite3.Row
        try:
            columns = {col[1] for col in connection.execute('PRAGMA table_info(users)')}
            revoked = 'revoked_at IS NOT NULL' if 'revoked_at' in columns else '0'
            rows = connection.execute('SELECT id, label, enabled, max_sessions, expires_at, created_at, '
                                      f'{revoked} AS revoked FROM users ORDER BY id LIMIT 5001').fetchall()
            # Safe aggregate only: never expose token digests or plaintext URLs.
            try:
                counts = {uid: n for uid, n in connection.execute(
                    'SELECT user_id, COUNT(*) FROM subscription_tokens WHERE revoked_at IS NULL GROUP BY user_id')}
            except sqlite3.OperationalError as exc:
                if 'no such table' not in str(exc):
                    raise
                counts = {}
        finally:
            connection.close()
        if len(rows) > 5000:
            raise RuntimeError('User list exceeds UI safety limit')
        try:
            snap = json.loads(Path(self.status).read_text(encoding='utf-8'))
            active = snap.get('clients') or {}
        except (OSError, ValueError, TypeError):
            active = {}
        result = []
        now = time.time()
        from datetime import datetime, timezone
        for row in rows:
            r = dict(row)
            key = 'client#' + hashlib.sha256(r['id'].encode()).digest()[:6].hex()
            r['online'] = int(active.get(key, 0)) if isinstance(active, dict) else 0
            # The DB does not yet contain per-user traffic counters; do not invent them.
            r['traffic_bytes'] = None
            r['subscription_count'] = int(counts.get(r['id'], 0))
            r['enabled'] = bool(r['enabled'])
            r['revoked'] = bool(r['revoked'])
            expiry = r['expires_at']
            if expiry:
                try:
                    r['expired'] = datetime.fromisoformat(expiry.replace('Z', '+00:00')) <= datetime.now(timezone.utc)
                except (ValueError, TypeError):
                    r['expired'] = True
            else:
                r['expired'] = False
            result.append(r)
        return result

    def execute(self, action, data):
        if action=='catalog':
            return dict(ops=[dict(key=key,group=g,title=t,confirm=change,
                             fields={a[1:]:FIELDS[a[1:]] for a in args if a.startswith(':')})
                      for key,(g,t,args,change) in OPS.items()])
        if action=='operation':
            return dict(output=run_operation(self.ctl,data))
        if action=='limits':
            if data.get('op') in ('period-preview','period-apply'):
                days,anchor=data.get('days'),data.get('anchor')
                if type(days)!=int or not 1<=days<=3650:
                    raise ValueError('Длительность от 1 до 3650 суток')
                cmd=['user','periods','--period-days',str(days)]
                if anchor is not None:
                    if type(anchor)!=int or not 0<=anchor<=int(time.time()):
                        raise ValueError('Проверьте дату начала общего периода')
                    cmd+=['--anchor',str(anchor)]
                if data['op']=='period-apply':
                    token=data.get('token')
                    if data.get('confirm_all')!='APPLY' or not isinstance(token,str) or not re.fullmatch('[0-9a-f]{64}',token):
                        raise ValueError('Сначала проверьте список изменений')
                    cmd+=['--apply',token]
                out=json.loads(self.run(*cmd))
                return {k:out[k] for k in ('affected','confirm','confirmed') if k in out}
            uid=validate_uid(data.get('id'))
            op=data.get('op')
            cmd=['user','limits',uid]
            if op!='status':
                if data.get('confirm_id')!=uid:
                    raise ValueError('Подтвердите ID пользователя')
                if op=='set':
                    devices=data.get('devices')
                    amount=data.get('bytes')
                    if type(devices)!=int or not 0<=devices<=64 or not isinstance(amount,str) or not re.fullmatch('[0-9]{1,19}',amount) or int(amount)>=2**63:
                        raise ValueError('Устройства 0–64, трафик в байтах до 2⁶³−1')
                    cmd+=['--devices',str(devices),'--bytes',amount]
                elif op=='schedule':
                    days,anchor=data.get('days'),data.get('anchor')
                    digest=data.get('revision')
                    if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):
                        raise ValueError('Обновите данные подписки')
                    if type(days)!=int or not 0<=days<=3650:
                        raise ValueError('Длительность от 1 до 3650 суток или 0 для снятия расписания')
                    cmd+=['--period-days',str(days),'--expect-period',digest]
                    if days:
                        if type(anchor)!=int or not 0<=anchor<=int(time.time()):
                            raise ValueError('Проверьте дату начала общего периода')
                        if data.get('billing') not in ('paid','free') or data.get('renewal') not in ('auto','stop'):
                            raise ValueError('Укажите тип оплаты и действие на границе периода')
                        cmd+=['--anchor',str(anchor),'--billing',data['billing'],'--renewal',data['renewal']]
                        balance=data.get('periods')
                        if balance is not None:
                            if type(balance)!=int or not 0<=balance<=(100000 if data['billing']=='paid' else 1):
                                raise ValueError('Проверьте остаток периодов')
                            cmd+=['--periods',str(balance)]
                elif op in ('reset-traffic','reset-devices'):
                    cmd+=['--'+op]
                else:
                    raise ValueError('Неизвестная операция')
            out=json.loads(self.run(*cmd))
            schedule={}
            if out.get('period_api')==1:
                period=out.get('period')
                schedule=dict(period=period,expired='period_expired' in out['reasons'],
                              revision=hashlib.sha256(json.dumps(period,sort_keys=True).encode()).hexdigest())
            return schedule | {k:str(out[k]) for k in ('device_limit','device_used','traffic_limit_bytes','traffic_used_bytes')} | {'exhausted':'traffic_limit' in out['reasons']}
        if action == 'config_apply':
            return config_ui.apply(data.get('revision'), data.get('changes'), data.get('confirm'))
        if action == 'qr_encode':
            link = data.get('link')
            app_url = isinstance(link,str) and re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/mbox/provision#profile=mbox%3A%2F%2F[A-Za-z0-9%._~-]+',link)
            if not isinstance(link, str) or len(link) > 32000 or '\n' in link or '\r' in link or not (app_url or link.startswith('mbox://') or (link.startswith(config_ui.snapshot()['subscription_url'] + '/') and re.fullmatch(r'[A-Za-z0-9_-]{42,48}', link.rsplit('/',1)[-1]) is not None)):
                raise ValueError('Only MBox profile or subscription links may be encoded')
            try:
                result = subprocess.run(['qrencode', '-8', '-t', 'PNG', '-o', '-', '-s', '5'],
                                        input=link.encode('utf-8'), stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, timeout=5, check=False)
            except FileNotFoundError:
                raise ValueError('qrencode not installed on VPS')
            if result.returncode or not result.stdout.startswith(b'\x89PNG\r\n\x1a\n') or len(result.stdout) > 120000:
                raise ValueError('QR cannot hold this link; use subscription URL instead')
            return base64.b64encode(result.stdout).decode('ascii')
        if action == 'exit_list':
            return self.sub_run('exit-list')
        if action == 'exit_set':
            eid, label, upstream = data.get('exit_id',''),data.get('exit_name',''),data.get('exit_upstream','')
            if not isinstance(eid,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,15}',eid):
                raise ValueError('Invalid exit ID')
            if not isinstance(label,str) or not 1 <= len(label) <= 48 or any(ch in label for ch in '\r\n\t'):
                raise ValueError('Invalid exit name')
            if not isinstance(upstream,str) or len(upstream)>64:
                raise ValueError('Invalid upstream')
            return self.sub_run('exit-set',eid,label,upstream)
        if action == 'exit_delete':
            eid = data.get('exit_id','')
            if not isinstance(eid,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,15}',eid) or data.get('confirm_id') != eid:
                raise ValueError('Exit deletion requires ID confirmation')
            return self.sub_run('exit-delete',eid)
        # MBOX_BETA5_SUBSCRIPTION_BRANDING_V1: only an allowlisted name update, never a shell/config rewrite.
        if action == 'subscription_name_get':
            return self.sub_run('name-get')
        if action == 'subscription_name_set':
            name = data.get('name')
            if not isinstance(name, str) or not 1 <= len(name) <= 48 or name != name.strip() or any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
                raise ValueError('Invalid subscription name')
            return self.sub_run('name-set', name)
        if action == 'endpoint_list':
            return self.sub_run('endpoint-list')
        if action == 'endpoint_set':
            eid = data.get('endpoint_id', '')
            label = data.get('endpoint_name', '')
            url = data.get('endpoint_url', '')
            if not isinstance(eid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', eid):
                raise ValueError('Invalid endpoint ID')
            if not isinstance(label, str) or not 1 <= len(label) <= 48 or '\n' in label:
                raise ValueError('Invalid endpoint label')
            if not isinstance(url, str) or len(url) > 512 or not url.startswith('https://'):
                raise ValueError('Endpoint must use HTTPS')
            return self.sub_run('endpoint-set', eid, label, url)
        if action == 'endpoint_delete':
            eid = data.get('endpoint_id', '')
            if not isinstance(eid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', eid):
                raise ValueError('Invalid endpoint ID')
            if data.get('confirm_id') != eid:
                raise ValueError('Endpoint removal requires ID confirmation')
            return self.sub_run('endpoint-delete', eid)
        if action == 'delete_batch':
            ids = data.get('ids')
            if not isinstance(ids, list) or not 2 <= len(ids) <= 100 or len(set(map(str, ids))) != len(ids):
                raise ValueError('Select 2..100 distinct user IDs')
            for uid in ids:
                validate_uid(uid)
            if data.get('confirm') != 'DELETE ' + str(len(ids)):
                raise ValueError('Batch deletion confirmation mismatch')
            return self.run('user', 'delete', *ids, '--yes')
        if action == 'ctl_read':
            # Safe, fixed read-only commands. A root CLI shell in the browser
            # would bypass all input and confirmation rules.
            cmd = data.get('command')
            safe = {'version': ('version',), 'doctor': ('doctor',),
                    'user-list': ('user', 'list'), 'user-count': ('user', 'count'),
                    'user-enabled': ('user', 'list', '--enabled'),
                    'user-revoked': ('user', 'list', '--revoked'),
                    'resources': ('resources',), 'db-check': ('db', 'check')}
            if not isinstance(cmd, str) or cmd not in safe:
                raise ValueError('Read-only command is not allowed')
            result = self.run(*safe[cmd])
            return result[:12000]
        if action in ('sub_issue', 'sub_revoke'):
            uid = validate_uid(data.get('id'))
            if action == 'sub_issue':
                link = self.sub_run('ensure', uid)
                if not link.startswith('https://') or '\n' in link or len(link) > 2048:
                    raise RuntimeError('invalid subscription URL')
                return link
            if data.get('confirm_id') != uid:
                raise ValueError('Revoking subscriptions requires user ID confirmation')
            return self.sub_run('revoke-all', uid)
        if action == 'add_batch':
            # Batch creation uses the CLI's existing single SQLite transaction.
            # Bound both count and generated IDs before invoking any root command.
            count = data.get('count')
            if isinstance(count, bool) or not isinstance(count, int) or not 2 <= count <= 100:
                raise ValueError('count must be an integer between 2 and 100')
            prefix = data.get('prefix')
            if not isinstance(prefix, str) or not prefix:
                raise ValueError('Invalid user prefix')
            validate_uid(prefix + '001')
            validate_uid(prefix + f'{count:03d}')
            cmd = ['user', 'add', '--count', str(count), '--prefix', prefix, '--width', '3']
            n = data.get('max_sessions')
            if n is not None:
                if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 10000:
                    raise ValueError('max_sessions must be 1..10000')
                cmd += ['--max-sessions', str(n)]
            days = data.get('days')
            if days is not None:
                if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650:
                    raise ValueError('days must be 1..3650')
                cmd += ['--days', str(days)]
            return self.run(*cmd)
        if action == 'add':
            uid = validate_uid(data.get('id'))
            cmd = ['user', 'add', uid]
            n = data.get('max_sessions')
            if n is not None:
                if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 10000:
                    raise ValueError('max_sessions must be 1..10000')
                cmd += ['--max-sessions', str(n)]
            days = data.get('days')
            if days is not None:
                if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 3650:
                    raise ValueError('days must be 1..3650')
                cmd += ['--days', str(days)]
            return self.run(*cmd)
        uid = validate_uid(data.get('id'))
        if action == 'revoke' and data.get('confirm_id') != uid:
            raise ValueError('Для отзыва доступа введите точный ID клиента')
        if action in ('enable', 'disable', 'revoke'):
            return self.run('user', action, uid)
        if action == 'rotate':
            return self.run('user', 'rotate', uid)
        if action == 'renew':
            days = data.get('days')
            if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 3650:
                raise ValueError('days must be 1..3650')
            return self.run('user', 'renew', uid, str(days))
        if action == 'limit':
            n = data.get('max_sessions')
            if n == -1:
                return self.run('user', 'limit', uid, '--unlimited')
            if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 10000:
                raise ValueError('max_sessions must be 1..10000 or -1')
            return self.run('user', 'limit', uid, str(n))
        if action == 'expiry_clear':
            return self.run('user', 'expiry', uid, '--clear')
        if action == 'delete':
            # Two independent confirmations: browser asks the operator to type
            # the exact ID, and the server enforces it before --yes reaches CLI.
            if data.get('confirm_id') != uid:
                raise ValueError('Deletion requires the exact user ID as confirmation')
            return self.run('user', 'delete', uid, '--yes')
        if action in ('link','app_link'):
            egress = data.get('egress_id')
            if not isinstance(egress, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,15}', egress):
                raise ValueError('Select an explicit egress ID')
            cmd = ['user', 'link' if action=='link' else 'app-link', uid, '--egress-id', egress]
            if self.quic_url:
                cmd += ['--quic-url', self.quic_url, '--quic-ca-file', self.quic_ca_file]
            link = self.run(*cmd)
            if not link.startswith('mbox://' if action=='link' else 'https://') or '\n' in link or len(link) > 32768:
                raise RuntimeError('Invalid provisioning output from mboxctl')
            return link
        raise ValueError('Unknown action')


def configured_public_host():
    """Explicit, single public HTTPS hostname; never infer trust from forwarded headers."""
    name = os.environ.get('MBOX_ADMIN_PUBLIC_HOST', '')
    if not name:
        return ''
    if len(name) > 253 or name != name.lower() or name.endswith('.') or '.' not in name:
        raise ValueError('MBOX_ADMIN_PUBLIC_HOST must be one lowercase DNS hostname')
    labels = name.split('.')
    if any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', item)
           for item in labels):
        raise ValueError('Invalid MBOX_ADMIN_PUBLIC_HOST label')
    # Avoid accidentally treating localhost or a raw IP as a public domain.
    if name.endswith('.localhost') or name.endswith('.local') or name == 'localhost':
        raise ValueError('MBOX_ADMIN_PUBLIC_HOST must be a real DNS hostname')
    try:
        import ipaddress
        ipaddress.ip_address(name)
    except ValueError:
        return name
    raise ValueError('MBOX_ADMIN_PUBLIC_HOST cannot be an IP address')


class Handler(BaseHTTPRequestHandler):
    server_version = 'MBoxAdminPreview'
    sys_version = ''
    protocol_version = 'HTTP/1.0'

    def log_message(self, format, *args):
        # No URLs, bodies, cookies, provisioning links, or client identifiers in logs.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def expected_origin(self):
        # Reject duplicated Host headers; never trust X-Forwarded-Host or Proto.
        hosts = self.headers.get_all('Host', [])
        if len(hosts) != 1:
            return None
        host = hosts[0]
        if re.fullmatch(r'(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]{1,5})?', host):
            return 'http://' + host
        public = configured_public_host()
        if public and host in (public, public + ':443'):
            return 'https://' + public
        return None

    def headers_safe(self):
        return self.expected_origin() is not None

    def respond(self, status, payload, cookie=None):
        data = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        if cookie:
            # Public sessions must never be sent over plain HTTP.
            if (self.expected_origin() or '').startswith('https://'):
                cookie += '; Secure'
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(data)

    def session(self):
        try:
            c = SimpleCookie()
            c.load(self.headers.get('Cookie', ''))
            sid = c.get('mbox_admin')
            if sid is None:
                return None, None
            token = sid.value
            item = SESSIONS.get(token)
            if item and item['until'] > time.monotonic():
                return token, item
            SESSIONS.pop(token, None)
        except (ValueError, KeyError):
            pass
        return None, None

    def do_GET(self):
        if not self.headers_safe():
            return self.respond(403, {'error': 'Forbidden host'})
        path = urlsplit(self.path).path
        if path == '/':
            html = (Path(__file__).parent / 'index.html').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(html)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            return self.wfile.write(html)
        _, session = self.session()
        if not session:
            return self.respond(401, {'error': 'Authentication required'})
        if path == '/api/monitor':
            return self.respond(200, monitor_status())
        if path == '/api/session':
            return self.respond(200, {'csrf': session['csrf'], 'quic_profiles': ADMIN.quic_enabled()})
        if path == '/api/settings':
            try:return self.respond(200, config_ui.snapshot())
            except (OSError, ValueError, configparser.Error):return self.respond(503, {'error':'Cannot load configuration'})
        if path == '/api/users':
            try:
                return self.respond(200, {'users': ADMIN.users()})
            except (OSError, sqlite3.Error, RuntimeError) as e:
                return self.respond(503, {'error': 'Cannot read user database/status'})
        return self.respond(404, {'error': 'Not found'})

    def do_POST(self):
        expected = self.expected_origin()
        if expected is None:
            return self.respond(403, {'error': 'Forbidden host'})
        origins = self.headers.get_all('Origin', [])
        origin = origins[0] if len(origins) == 1 else ''
        if (len(origins) > 1 or (origin and origin != expected) or
                (expected.startswith('https://') and not origin)):
            return self.respond(403, {'error': 'Invalid Origin'})
        if not self.headers.get('Content-Type', '').split(';')[0].strip() == 'application/json':
            return self.respond(415, {'error': 'JSON required'})
        try:
            n = int(self.headers.get('Content-Length', '-1'))
            if n < 0 or n > MAX_BODY:
                return self.respond(413, {'error': 'Invalid body size'})
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError()
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            return self.respond(400, {'error': 'Invalid JSON'})
        path = urlsplit(self.path).path
        if path == '/api/login':
            if not ADMIN.authenticate(data.get('password')):
                return self.respond(401, {'error': 'Wrong password or rate limit'})
            for key, item in list(SESSIONS.items()):
                if item['until'] <= time.monotonic():
                    del SESSIONS[key]
            if len(SESSIONS) >= 16:
                SESSIONS.pop(next(iter(SESSIONS)))
            token = secrets.token_urlsafe(32)
            SESSIONS[token] = {'csrf': secrets.token_urlsafe(32), 'until': time.monotonic()+SESSION_LIFETIME}
            return self.respond(200, {'ok': True}, 'mbox_admin='+token+'; HttpOnly; SameSite=Strict; Path=/')
        token, session = self.session()
        if not session:
            return self.respond(401, {'error': 'Authentication required'})
        if not hmac.compare_digest(self.headers.get('X-MBox-CSRF', ''), session['csrf']):
            return self.respond(403, {'error': 'CSRF mismatch'})
        if path == '/api/logout':
            SESSIONS.pop(token, None)
            return self.respond(200, {'ok': True}, 'mbox_admin=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/')
        if path == '/api/relay-access':
            if data not in ({'action':'check'}, {'action':'status'}):
                return self.respond(400, {'error':'Invalid relay check'})
            return self.respond(200, relay_access(ADMIN.ctl, data['action']=='check'))
        if path == '/api/monitor':
            try:
                action = data.get('action')
                if action == 'start': return self.respond(200, monitor_start(data))
                if action == 'stop': return self.respond(200, monitor_stop())
                raise ValueError('Invalid monitor action')
            except ValueError as exc:
                return self.respond(400, {'error': str(exc)})
        if path == '/api/rotation':
            try:
                return self.respond(200, {'lines': ADMIN.rotation(data)})
            except ValueError as exc:
                if str(exc).startswith('ROTATION_FAILED='):
                    return self.respond(503,{'error':str(exc)})
                return self.respond(400, {'error': 'Недопустимый режим или интервал'})
            except (OSError, RuntimeError, subprocess.SubprocessError):
                return self.respond(503, {'error': 'Операция не подтверждена. Проверьте статус ротации и журнал systemd.'})
        if path != '/api/action':
            return self.respond(404, {'error': 'Not found'})
        try:
            action = data.get('action')
            if not isinstance(action, str) or action not in {'catalog','operation','limits','app_link','add','add_batch','enable','disable','revoke','rotate','renew','limit','expiry_clear','delete','delete_batch','link','sub_issue','sub_revoke','endpoint_list','endpoint_set','endpoint_delete','exit_list','exit_set','exit_delete','ctl_read','config_apply','qr_encode','subscription_name_get','subscription_name_set'}:
                raise ValueError('Invalid action')
            result = ADMIN.execute(action, data)
            if action in ('catalog','operation','limits'):
                return self.respond(200,result)
            if action in ('link', 'app_link', 'sub_issue'):
                return self.respond(200, {'link': result})
            if action == 'config_apply':
                return self.respond(200, result)
            if action in ('endpoint_list', 'exit_list', 'ctl_read', 'subscription_name_get'):
                return self.respond(200, {'output': result})
            if action == 'qr_encode':
                return self.respond(200, {'qr_png': result})
            return self.respond(200, {'ok': True})
        except ValueError as exc:
            return self.respond(400, {'error': str(exc)})
        except RuntimeError as exc:
            # config_ui errors are fixed safe labels (never subprocess output).
            if action=='limits':
                return self.respond(503,{'error':'Изменение не подтверждено. Откройте лимиты заново, проверьте Origin, баланс и занятые места. Для массовой операции повторите предпросмотр.'})
            if action=='operation':
                msg = str(exc) if isinstance(exc,OperationFailure) else 'Выполнение не подтверждено. Проверьте журнал на VPS.'
                return self.respond(503,{'error':msg})
            if action == 'config_apply':
                return self.respond(503, {'error': str(exc)})
            return self.respond(503, {'error': 'Command failed; inspect server locally'})
        except (OSError, subprocess.TimeoutExpired):
            return self.respond(503, {'error': 'Command failed; inspect server locally'})


class UnixServer(socketserver.UnixStreamServer):
    allow_reuse_address = True


def serve(args):
    global ADMIN
    if os.geteuid() != 0 and not args.allow_nonroot_test:
        raise SystemExit('Run as root: mboxctl mutations require root')
    public = configured_public_host()  # invalid public configuration fails at startup
    ADMIN = AdminConfig(args.ctl, args.db, args.status, args.password_file, args.quic_url, args.quic_ca_file)
    path = Path(args.socket)
    if not path.is_absolute():
        raise ValueError('Socket path must be absolute')
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    parent_stat = path.parent.stat()
    if os.geteuid() == 0:
        mode = parent_stat.st_mode & 0o777
        # SSH-only: root:root 0700. Public: root:proxy-group 0750.
        # Group must be set explicitly in the systemd opt-in drop-in.
        if (parent_stat.st_uid != 0 or
                mode != (0o750 if public else 0o700) or
                (public and parent_stat.st_gid != os.getegid())):
            raise ValueError('Admin socket directory permissions/group do not match access mode')
    if path.is_symlink():
        raise ValueError('Refusing symlink socket')
    if path.exists():
        if not stat.S_ISSOCK(path.stat().st_mode):
            raise ValueError('Refusing to replace non-socket path')
        path.unlink()  # only within the secured socket directory
    old_umask = os.umask(0o077)
    try:
        with UnixServer(str(path), Handler) as server:
            os.chmod(path, 0o660 if public else 0o600)
            try:
                server.serve_forever(poll_interval=0.2)
            finally:
                path.unlink(missing_ok=True)
    finally:
        os.umask(old_umask)


def main():
    p = argparse.ArgumentParser(description='MBox admin: SSH by default, explicit HTTPS reverse-proxy opt-in')
    sub = p.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init', help='Create admin password file (interactive)')
    init.add_argument('--password-file', default='/etc/mbox-admin/password.json')
    s = sub.add_parser('serve', help='Serve Unix socket (optionally available to a configured reverse-proxy group)')
    s.add_argument('--password-file', default='/etc/mbox-admin/password.json')
    s.add_argument('--socket', default='/run/mbox-admin/admin.sock')
    s.add_argument('--ctl', default='/usr/local/bin/mboxctl')
    s.add_argument('--db', default='/var/lib/mbox/users.db')
    s.add_argument('--status', default='/run/mbox/status.json')
    s.add_argument('--quic-url', default=os.environ.get('MBOX_ADMIN_QUIC_URL', ''))
    s.add_argument('--quic-ca-file', default=os.environ.get('MBOX_ADMIN_QUIC_CA_FILE', ''))
    s.add_argument('--allow-nonroot-test', action='store_true', help=argparse.SUPPRESS)
    args = p.parse_args()
    if args.command == 'init':
        if os.geteuid() != 0:
            raise SystemExit('Admin password installation requires root')
        x = getpass.getpass('New admin password (at least 12 characters): ')
        y = getpass.getpass('Repeat password: ')
        if not hmac.compare_digest(x, y):
            raise SystemExit('Passwords differ')
        create_password_file(args.password_file, x)
        print('Password file created; do not share it.')
    else:
        serve(args)


if __name__ == '__main__':
    main()
