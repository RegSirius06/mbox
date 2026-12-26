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
    'COMMUNITY': ('community', 'Questions & support', 'Вопросы и помощь'),
    'FIRST_CONNECTION': ('phone', 'Connect Android', 'Подключить Android'),
    'GETTING_STARTED': ('android', 'Android settings', 'Настройки Android'),
    'ANDROID_SCREENS': ('screens', 'Android screens', 'Экраны Android'),
    'FIRST_SERVER': ('server', 'Set up a server', 'Установить сервер'),
    'INSTALLER': ('installer', 'Upgrade & recovery', 'Обновить и восстановить'),
    'ADMIN': ('admin', 'Control Center', 'Веб-панель'),
    'ADMIN_SCREENS': ('panel', 'Panel screenshots', 'Экраны панели'),
    'MBOX_SUBSCRIPTIONS': ('subscriptions', 'Subscriptions', 'Подписки'),
    'PERIODS': ('periods', 'Traffic & periods', 'Квоты и периоды'),
    'MBOXCTL_REFERENCE': ('cli', 'CLI commands', 'Команды CLI'),
    'REG_RU_SHARED_HOSTING': ('relay', 'REG.RU relay', 'Релей REG.RU'),
    'QUIC_TLS_ROTATION': ('certificates', 'QUIC certificates', 'Сертификаты QUIC'),
    'NETWORK_DIAGNOSTICS': ('help', 'Troubleshooting', 'Диагностика'),
    'NETWORK_COMPATIBILITY': ('networks', 'Networks', 'Сети'),
    'UDP': ('udp', 'UDP', 'UDP'),
    'ARCHITECTURE': ('architecture', 'Architecture', 'Архитектура'),
    'COMPATIBILITY': ('compatibility', 'Subscription API', 'API подписок'),
    'SECURITY': ('security', 'Security boundaries', 'Границы безопасности'),
    'TESTING': ('testing', 'Tests', 'Испытания'),
    'STATUS': ('status', 'Release readiness', 'Готовность к выпуску'),
    'CODE_LAYOUT': ('contribute', 'Development', 'Разработка'),
    'LEAN': ('lean', 'Lean verification', 'Проверка в Lean'),
}
GROUPS = {
    'FIRST_CONNECTION': ('Android', 'Android'),
    'FIRST_SERVER': ('Server', 'Сервер'),
    'NETWORK_DIAGNOSTICS': ('Network', 'Сеть'),
    'ARCHITECTURE': ('Under the hood', 'Устройство MBox'),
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
        view = 'tree' if file.is_dir() else 'blob'
        web = f'https://github.com/RegSirius06/mbox/{view}/{ref}/{quote(rel)}'
        pair[0] = ROUTES.get(file, file.name if file == LOGO or file in SCREENS else web)
        if target.fragment:
            pair[0] += '#' + target.fragment
    if source.name == 'README.md' and source in ROUTES:
        # The site header and cover replace the GitHub introduction above the first section.
        blocks = ast['blocks']
        start = next(i for i, block in enumerate(blocks)
                     if block['t'] == 'Header' and block['c'][0] == 2)
        ast['blocks'] = blocks[start:]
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
header a{text-decoration:none;font-weight:600}.brand{font-size:1.42rem;margin-right:auto;display:flex;align-items:center;gap:.6rem;color:inherit}.brand img{border-radius:.6rem} .layout{display:grid;grid-template-columns:14rem minmax(0,1fr);gap:3rem}
nav{padding:2rem 0}nav b{display:block;font-size:.76rem;text-transform:uppercase;letter-spacing:.11em;margin:1.4rem .65rem .25rem}nav a{line-height:1.3}summary{cursor:pointer}input::placeholder{color:inherit;opacity:.75}nav a, #results a{display:block;padding:.65rem;text-decoration:none} [aria-current=page]{background:var(--soft);border-left:3px solid var(--accent);font-weight:650}
a{color:var(--accent);text-underline-offset:.2em}a:hover{text-decoration:underline}h1,h2{line-height:1.22;letter-spacing:-.02em}h1{margin-top:2rem}h2{margin-top:2.2rem;font-size:1.4rem}
main{overflow-wrap:anywhere} code,pre{background:var(--soft);border-radius:.3rem;font-size:.94em}code{padding:.1em .2em}pre{padding:.9rem;overflow:auto}
blockquote{margin-left:0;padding-left:1rem;border-left:4px solid var(--accent)}li+li{margin-top:.55rem}
table{display:block;overflow:auto;border-collapse:collapse}td,th{padding:.5rem .65rem;text-align:left;vertical-align:top;border:1px solid var(--line)}th{background:var(--soft)}
input{margin-bottom:.7rem;padding:.6rem;width:100%;border:1px solid var(--line);border-radius:.3rem;color:inherit;background:var(--bg);font:inherit}
.cover{display:flex;position:relative;isolation:isolate;background:radial-gradient(ellipse at 83% 115%,#21615f,transparent 53%),#101e31;overflow:hidden;border-radius:1.45rem;color:#f5f9ff;margin-top:1.5rem;padding:clamp(1.4rem,4vw,3.4rem)}
.cover div{width:66%}.cover strong{color:#77e3c8;font-size:.85rem;text-transform:uppercase;letter-spacing:.12em}
.cover h1{font-size:clamp(1.8rem,3vw,2.7rem);line-height:1.14;letter-spacing:-.035em;margin:1rem 0 1.7rem;text-wrap:balance}
.cover a{color:white;font-weight:600;display:inline-block}.cover .cta{color:#09182b;background:#6de5c6;text-decoration:none;padding:.7rem 1.15rem;border-radius:.7rem;margin-right:1rem}.cta:hover{background:#a2f6df}
.cover .phone{position:absolute;top:12%;right:7%;width:22%;border:.3rem solid #384b61;border-radius:2rem;overflow:hidden;transform:rotate(7deg);box-shadow:0 0 0 2px #09111d,0 1rem 3rem #040a15aa}
.phone img{display:block;width:100%}
.home>ul:first-of-type{padding:0;list-style:none;display:grid;gap:.8rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr))}
.home>ul:first-of-type li{margin:0;position:relative;border:1px solid var(--line);padding:1rem;border-radius:.9rem;font-size:.98rem}
.home>ul:first-of-type li:hover{background:var(--soft)}
.home>ul:first-of-type a{display:inline-block;text-decoration:none;font-weight:700;font-size:1.06rem;margin-bottom:.4rem}
.home>ul:first-of-type a:after{content:"";position:absolute;inset:0}
@media(max-width:760px){.cover div{width:100%}.cover .phone{display:none}.cover .cta{margin-bottom:.6rem}.cover a{font-size:.94rem}header{font-size:.95rem}.brand{font-size:1.15rem;gap:.35rem}.brand img{width:34px;height:34px}body{padding:1rem}.layout{display:block}nav{padding:1rem 0 0}header{flex-wrap:wrap;gap:.65rem}summary{padding:.5rem 0}h1{font-size:1.7rem}}
"""


def copy_png(path, out):
    if path.is_symlink() or not path.is_file() or not path.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError(f'Expected a regular PNG file: {path}')
    shutil.copyfile(path, out / path.name)


def build(out, ref):
    data = {p: compile_page(p, ref) for p in ROUTES}
    for home in ('README.md', 'README.ru.md'):
        compile_page(ROOT / home, ref)
    copy_png(LOGO, out)
    version = escape((ROOT / 'VERSION').read_text().strip())
    (out / 'style.css').write_text(STYLE, encoding='utf-8')
    for path in SCREENS:
        copy_png(path, out)
    for source, name in ROUTES.items():
        title, body = data[source]
        ru = name.startswith('ru-')
        prefix = 'ru-' if ru else ''
        home = source.stem == 'README'
        main_class = ' class="home"' if home else ''
        if source.stem == 'ANDROID_SCREENS':
            main_class = ' class="screens"'
        if source.stem == 'ADMIN_SCREENS':
            main_class = ' class="panel"'
        other = name[3:] if ru else 'ru-' + name
        nav, index = [], {}
        for p, file in ROUTES.items():
            if file.startswith('ru-') != ru:
                continue
            base = ROOT / 'docs' / ('ru' if ru else '')
            key = p.relative_to(base).with_suffix('').as_posix()
            if key in GROUPS:
                nav.append(f'<b>{GROUPS[key][int(ru)]}</b>')
            label = PAGES[key][2 if ru else 1]
            current = ' aria-current="page"' if p == source else ''
            nav.append(f'<a href="{file}"{current}>{escape(label)}</a>')
            if home:
                terms = re.sub('<[^>]+>', ' ', data[p][1])
                index[file] = [data[p][0], f'{label} {data[p][0]} {terms}'.lower()]
        language, switch, search, empty = (
            ('ru', 'English', 'Поиск в руководстве', 'Совпадений нет') if ru else
            ('en', 'Русский', 'Search handbook', 'No matches')
        )
        contents = 'Оглавление' if ru else 'Contents'
        if home:
            # Classic scripts also work from a locally unpacked copy of the site.
            payload = json.dumps(index, ensure_ascii=False)
            (out / f'{prefix}search.js').write_text(f'const pages = {payload};\n', encoding='utf-8')
        help_label = 'Помощь' if ru else 'Help'
        cover = ''
        if home:
            intro = ('Подключите Android по личной ссылке или запустите собственный VPN на Linux.'
                     if ru else 'Connect Android with a personal link or run your own VPN on Linux.')
            downloads = 'Выпуски и APK' if ru else 'Releases & APKs'
            tour = 'Экраны Android' if ru else 'Android screens'
            guide = 'Руководство' if ru else 'Handbook'
            cover = f"""<section class="cover">
<div><strong>{guide} · {version}</strong><h1>{intro}</h1>
<a class="cta" href="https://github.com/RegSirius06/mbox/releases">{downloads}</a>
<a href="{prefix}screens.html">{tour}</a></div>
<a class="phone" href="{prefix}screens.html" aria-label="{tour}">
<img src="android-{language}-connected.png" alt=""></a></section>"""
        page = f"""<!doctype html>
<html lang="{language}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · MBox</title><link rel="stylesheet" href="style.css">
<link rel="icon" type="image/png" href="{LOGO.name}">
<header><a class="brand" href="{prefix}index.html"><img src="{LOGO.name}" width="42" height="42" alt="">MBox</a>
<a href="{prefix}community.html">{help_label}</a><a href="{other}">{switch}</a>
<a href="https://github.com/RegSirius06/mbox/tree/{ref}">GitHub</a></header>
{cover}
<div class="layout"><nav><input type="search" id="q" aria-label="{search}" placeholder="{search}">
<div id="results" role="status"></div><details open><summary>{contents}</summary>{''.join(nav)}</details></nav><main{main_class}>{body}</main></div>
<script src="{prefix}search.js"></script>
<script>
if (matchMedia('(max-width:760px)').matches) document.querySelector('nav details').open = false;

const input = document.getElementById('q'), results = document.getElementById('results');
input.addEventListener('input', () => {{
  results.replaceChildren();
  const q = input.value.trim().toLowerCase();
  if (!q) return;
  const words = q.split(/\\s+/);
  for (const [file, [title, text]] of Object.entries(pages)) {{
    if (!words.every(word => text.includes(word))) continue;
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
