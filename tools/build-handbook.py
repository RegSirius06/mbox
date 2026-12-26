#!/usr/bin/env python3
"""Validate the handbook and build a public-only static tree with Pandoc 3."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
PAGES = {
    'README': ('index', 'Start here', 'С чего начать'),
    'FIRST_CONNECTION': ('phone', 'Connect Android', 'Подключить Android'),
    'FIRST_SERVER': ('server', 'Set up a server', 'Установить сервер'),
    'INSTALLER': ('installer', 'Upgrade & recovery', 'Обновить и восстановить'),
    'PERIODS': ('periods', 'Traffic & periods', 'Квоты и периоды'),
    'COMPATIBILITY': ('compatibility', 'Subscription API', 'API подписок'),
    'GETTING_STARTED': ('android', 'Android settings', 'Настройки Android'),
    'ANDROID_SCREENS': ('screens', 'Android screens', 'Экраны Android'),
    'ADMIN': ('admin', 'Control Center', 'Веб-панель'),
    'ADMIN_SCREENS': ('panel', 'Panel screenshots', 'Экраны панели'),
    'MBOXCTL_REFERENCE': ('cli', 'CLI commands', 'Команды CLI'),
    'NETWORK_DIAGNOSTICS': ('help', 'Troubleshooting', 'Диагностика'),
    'NETWORK_COMPATIBILITY': ('networks', 'Networks', 'Сети'),
    'MBOX_SUBSCRIPTIONS': ('subscriptions', 'Subscriptions', 'Подписки'),
    'REG_RU_SHARED_HOSTING': ('relay', 'REG.RU relay', 'Релей REG.RU'),
    'QUIC_TLS_ROTATION': ('certificates', 'QUIC certificates', 'Сертификаты QUIC'),
    'UDP': ('udp', 'UDP', 'UDP'),
    'TESTING': ('testing', 'Tests', 'Испытания'),
    'STATUS': ('status', 'Release readiness', 'Готовность к выпуску'),
    'ARCHITECTURE': ('architecture', 'Architecture', 'Архитектура'),
    'SECURITY': ('security', 'Security boundaries', 'Границы безопасности'),
    'CODE_LAYOUT': ('contribute', 'Development', 'Разработка'),
    'LEAN': ('lean', 'Lean verification', 'Проверка в Lean'),
}
PROOFS = [ROOT / 'docs' / lang / 'security/lean.md' for lang in ('', 'ru')]
if any(p.is_file() for p in PROOFS):
    PAGES['security/lean'] = ('proofs', 'Proofs', 'Доказательства')
ROUTES = {
    (ROOT / 'docs' / lang / (key + '.md')): ('ru-' if lang else '') + item[0] + '.html'
    for key, item in PAGES.items() for lang in ('', 'ru')
}
LOGO = ROOT / 'android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png'

SCREENS = {
    ROOT / 'docs/assets' / f'android-{lang}-{name}.png'
    for lang in ('en', 'ru')
    for name in ('ready', 'connected', 'profiles', 'traffic', 'settings', 'tour', 'notification')
}

SCREENS.update(ROOT / 'docs/assets' / f'admin-{name}.png' for name in (
    'overview', 'clients', 'client', 'quota', 'subscriptions', 'relay', 'config',
    'relay-en', 'config-en', 'site', 'simulation', 'shared-caddy', 'fastcgi',
))


def pandoc(src, fmt, dst):
    cmd = ['pandoc', '--sandbox', '-f', fmt, '-t', dst, '--wrap=none']
    return subprocess.run(cmd, input=src, text=True, capture_output=True, check=True).stdout


def links(node):
    if isinstance(node, dict):
        if node.get('t') in ('Link', 'Image'):
            yield node['c'][-1]
        for item in node.values():
            yield from links(item)
    elif isinstance(node, list):
        for item in node:
            yield from links(item)


def compile_page(source, ref):
    raw = source.read_text(encoding='utf-8')
    if source.name == 'LEAN.md' and 'security/lean' in PAGES and '(security/lean.md)' not in raw:
        label = 'Доказательства' if source.parent.name == 'ru' else 'Proofs'
        raw += f'\n[{label}](security/lean.md)\n'
    ast = json.loads(pandoc(raw, 'gfm-raw_html', 'json'))
    for pair in links(ast):
        target = urlsplit(pair[0])
        if target.scheme == 'https' and target.netloc:
            continue
        if target.scheme or target.netloc or target.path.startswith('/') or target.query:
            raise ValueError(f'{source}: unsupported link {pair[0]}')
        if not target.path:
            continue
        file = (source.parent / target.path).resolve(strict=True)
        rel = file.relative_to(ROOT).as_posix()
        web = f'https://github.com/RegSirius06/mbox/blob/{ref}/{quote(rel)}'
        pair[0] = ROUTES.get(file, file.name if file == LOGO or file in SCREENS else web)
        if target.fragment:
            pair[0] += '#' + target.fragment
    body = pandoc(json.dumps(ast), 'json', 'html5')
    heading = next((line for line in raw.splitlines() if line.startswith('# ')), source.stem)
    return heading.lstrip('# '), body


STYLE = """
:root { color-scheme:light dark; --bg:#fbfcfe; --fg:#172f41; --accent:#006955; --line:#cddce3; --soft:#ecf4f5 }
@media(prefers-color-scheme:dark){:root{--bg:#102334;--fg:#ecf5fb;--accent:#66debf;--line:#406072;--soft:#1c3446}}
*{box-sizing:border-box} body{margin:auto; max-width:74rem; padding:2rem; font:1.06rem/1.62 system-ui,sans-serif; background:var(--bg);color:var(--fg)}
figure{margin:1rem 0}figure img{display:block;max-width:100%;max-height:34rem;height:auto;border:1px solid var(--line);border-radius:.6rem}figcaption{font-size:.92rem;margin-top:.4rem}
.panel img{display:block;width:100%;height:auto;border-radius:.7rem;margin-top:.6rem}.panel p:has(img){margin-bottom:2.2rem}
.screens{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,15rem),1fr));gap:1.4rem}
.screens>*{grid-column:1/-1;margin:0}.screens h1{margin-top:2rem}.screens p:has(img){grid-column:auto}.screens img{display:block;width:100%;border-radius:.7rem;margin-top:.5rem}
.screens p:nth-last-child(-n+2):has(img){grid-column:1/-1;max-width:36rem}
header,nav,main{min-width:0}header{display:flex;align-items:center;gap:.9rem;border-bottom:1px solid var(--line);padding-bottom:1rem}
header b{font-size:1.4rem;margin-right:auto} .layout{display:grid;grid-template-columns:14rem minmax(0,1fr);gap:3rem}
nav{padding:2rem 0}nav a, #results a{display:block;padding:.65rem;text-decoration:none} [aria-current=page]{background:var(--soft);border-left:3px solid var(--accent);font-weight:650}
a{color:var(--accent);text-underline-offset:.2em}a:hover{text-decoration:underline}h1,h2{line-height:1.22;letter-spacing:-.02em}h1{margin-top:2rem}h2{margin-top:2.2rem;font-size:1.4rem}
main{overflow-wrap:anywhere} code,pre{background:var(--soft);border-radius:.3rem;font-size:.94em}code{padding:.1em .2em}pre{padding:.9rem;overflow:auto}
blockquote{margin-left:0;padding-left:1rem;border-left:4px solid var(--accent)}li+li{margin-top:.55rem}
table{display:block;overflow:auto;border-collapse:collapse}td,th{padding:.5rem .65rem;text-align:left;vertical-align:top;border:1px solid var(--line)}th{background:var(--soft)}
input{margin-bottom:.7rem;padding:.6rem;width:100%;border:1px solid var(--line);border-radius:.3rem;color:inherit;background:var(--bg);font:inherit}
@media(max-width:760px){body{padding:1rem}.layout{display:block}nav{padding:1rem 0 0}header{flex-wrap:wrap;gap:.65rem}summary{cursor:pointer;padding:.5rem 0}h1{font-size:1.7rem}}
"""


def copy_png(path, out):
    if path.is_symlink() or not path.is_file() or not path.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError(f'Expected a regular PNG file: {path}')
    shutil.copyfile(path, out / path.name)


def build(out, ref):
    data = {p: compile_page(p, ref) for p in ROUTES}
    for home in ('README.md', 'README.ru.md'):
        compile_page(ROOT / home, ref)
    shutil.copyfile(LOGO, out / LOGO.name)
    (out / 'style.css').write_text(STYLE, encoding='utf-8')
    for path in SCREENS:
        copy_png(path, out)
    for source, name in ROUTES.items():
        title, body = data[source]
        ru = name.startswith('ru-')
        main_class = ' class="screens"' if source.stem == 'ANDROID_SCREENS' else ''
        if source.stem == 'ADMIN_SCREENS':
            main_class = ' class="panel"'
        other = name[3:] if ru else 'ru-' + name
        nav, index = [], {}
        for p, file in ROUTES.items():
            if file.startswith('ru-') != ru:
                continue
            base = ROOT / 'docs' / ('ru' if ru else '')
            label = PAGES[p.relative_to(base).with_suffix('').as_posix()][2 if ru else 1]
            current = ' aria-current="page"' if p == source else ''
            nav.append(f'<a href="{file}"{current}>{escape(label)}</a>')
            index[file] = [data[p][0], re.sub('<[^>]+>', ' ', data[p][1]).lower()]
        language, switch, search, empty = (
            ('ru', 'English', 'Поиск в руководстве', 'Совпадений нет') if ru else
            ('en', 'Русский', 'Search handbook', 'No matches')
        )
        contents = 'Оглавление' if ru else 'Contents'
        page = f"""<!doctype html>
<html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · MBox</title><link rel="stylesheet" href="style.css">
<link rel="icon" type="image/png" href="{LOGO.name}">
<header><img src="{LOGO.name}" width="46" height="46" alt=""><b>MBox</b><a href="{other}">{switch}</a>
<a href="https://github.com/RegSirius06/mbox/tree/{ref}">GitHub</a></header>
<div class="layout"><nav><input type="search" id="q" aria-label="{search}" placeholder="{search}">
<div id="results" role="status"></div><details open><summary>{contents}</summary>{''.join(nav)}</details></nav><main{main_class}>{body}</main></div>
<script>
if (matchMedia('(max-width:760px)').matches) document.querySelector('nav details').open = false;
const pages = {json.dumps(index, ensure_ascii=False).replace('<', '&lt;')};
const input = document.getElementById('q'), results = document.getElementById('results');
input.addEventListener('input', () => {{
  results.replaceChildren();
  const q = input.value.trim().toLowerCase();
  if (!q) return;
  for (const [file, [title, text]] of Object.entries(pages)) {{
    if (!text.includes(q)) continue;
    const a = document.createElement('a');
    a.href = file;
    a.textContent = title;
    results.append(a);
  }}
  if (!results.childElementCount) results.textContent = '{empty}';
}});
</script></html>"""
        (out / name).write_text(page, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='New directory for static output. Omit for a validation build.')
    parser.add_argument('--ref', default='main', help='Commit ID or Git tag for links to repository references.')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', args.ref):
        parser.error('Specify a simple Git ref or commit hash')
    if args.out and args.out.exists():
        parser.error('The output path must be new')
    try:
        version = subprocess.run(['pandoc', '--version'], text=True, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        parser.error('Pandoc 3 required. Install pandoc-cli on Arch or pandoc on Ubuntu 24.04.')
    if not version.startswith('pandoc 3.'):
        parser.error('Expected Pandoc 3. Check pandoc --version and PATH.')
    with TemporaryDirectory() as temp:
        build(Path(temp), args.ref)
        if args.out:
            shutil.copytree(temp, args.out)
    print(f'Validated {len(ROUTES)} handbook pages, two project READMEs and their local links.')


if __name__ == '__main__':
    main()
