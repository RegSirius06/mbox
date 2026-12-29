#!/usr/bin/env python3
"""Verify release identity and validate current guides in both languages."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.1'
ACTIVE = [
    'README.md', 'README.ru.md', 'CHANGELOG.md', 'CHANGELOG.ru.md',
    'RELEASE_NOTES.md', 'RELEASE_NOTES.ru.md',
    'RELEASE_CHECKLIST.md', 'RELEASE_CHECKLIST.ru.md',
    'docs/README.md', 'docs/ru/README.md',
    'docs/ARCHITECTURE.md', 'docs/ru/ARCHITECTURE.md',
    'docs/STATUS.md', 'docs/ru/STATUS.md',
    'docs/ANDROID_RELEASE_ENGINEERING.md', 'docs/ru/ANDROID_RELEASE_ENGINEERING.md',
    'docs/GITHUB_RELEASE_BODY.md', 'docs/ru/GITHUB_RELEASE_BODY.md',
    'docs/GETTING_STARTED.md', 'docs/ru/GETTING_STARTED.md',
    'docs/SERVER_QUICKSTART.md', 'docs/ru/SERVER_QUICKSTART.md',
    'android/README.md', 'android/README.ru.md',
    'docs/ADMIN.md', 'docs/ru/ADMIN.md',
    'docs/ANDROID_MULTI_SUBSCRIPTIONS.md', 'docs/ru/ANDROID_MULTI_SUBSCRIPTIONS.md',
    'docs/MBOX_SUBSCRIPTIONS.md', 'docs/ru/MBOX_SUBSCRIPTIONS.md',
    'docs/TESTING.md', 'docs/ru/TESTING.md',
    'docs/REG_RU_SHARED_HOSTING.md', 'docs/ru/REG_RU_SHARED_HOSTING.md',
    'docs/SECURITY.md', 'docs/ru/SECURITY.md',
]
ACTIVE += ['CONTRIBUTING.md', 'CONTRIBUTING.ru.md',
           'docs/PLATFORM_ROADMAP.md', 'docs/ru/PLATFORM_ROADMAP.md']
GUIDES = ['ANDROID_SCREENS','ADMIN_SCREENS','COMMUNITY','FIRST_CONNECTION','FIRST_SERVER','INSTALLER','LEAN','security/lean','PERIODS',
          'COMPATIBILITY','CODE_LAYOUT','NETWORK_DIAGNOSTICS','NETWORK_COMPATIBILITY']
HANDBOOK = [f'docs/{lang}{name}.md' for name in GUIDES for lang in ('','ru/')]
REQUIRED = [
    ('README.md', 'MBD3'), ('README.ru.md', 'MBD3'),
    ('RELEASE_NOTES.md', 'MBD3'), ('RELEASE_NOTES.ru.md', 'MBD3'),
    ('README.md', 'DATAGRAM'), ('README.ru.md', 'DATAGRAM'),
    ('RELEASE_NOTES.md', 'REG.RU'), ('RELEASE_NOTES.ru.md', 'REG.RU'),
    ('docs/ARCHITECTURE.md', 'MBD2'), ('docs/ru/ARCHITECTURE.md', 'MBD2'),
    ('docs/GITHUB_RELEASE_BODY.md', 'MBox-1.0.1-android-arm64.apk'),
    ('docs/ru/GITHUB_RELEASE_BODY.md', 'MBox-1.0.1-android-arm64.apk'),
]

def fail(message):
    print('FAIL:', message, file=sys.stderr)
    return False

def check():
    ok = True
    if (ROOT/'VERSION').read_text().strip() != VERSION:
        ok = fail('VERSION is not 1.0.1')
    code=(ROOT/'android/app/build.gradle').read_text()
    for part in ("versionCode 19", "versionName '1.0.1'", "applicationId 'io.mbox.android'"):
        if part not in code: ok = fail('Gradle version or applicationId: '+part)
    for rel, marker in (
        ('tools/mboxctl/mboxctl.py', '"mboxctl 1.0.1"'),
        ('install.sh', '"$source_version" == "1.0.1"'),
        ('tools/build-release-apk.sh', '"$VERSION" == 1.0.1 ]]'),
        ('tools/rollout.sh', 'MBox-1.0.1-android-arm64.apk'),
        ('tools/check-production-apk.sh', "versionCode='19' versionName='1.0.1'"),
    ):
        if marker not in (ROOT/rel).read_text(): ok=fail('release source mismatch: '+rel)
    admin = (ROOT/'tools/mbox-admin/index.html').read_text()
    for marker in ('CONTROL CENTER · 1.0.1', 'class="quiet">1.0.1</span>'):
        if marker not in admin: ok = fail('outdated admin label: '+marker)
    for lang, suffix in (('', '.md'), ('ru/', '.ru.md')):
        notes = (ROOT / ('RELEASE_NOTES' + suffix)).read_text()
        body = (ROOT / 'docs' / lang / 'GITHUB_RELEASE_BODY.md').read_text()
        if notes != body or not body.startswith(f'# MBox v{VERSION}\n') or 'PENDING_' in body:
            ok = fail('release notes mismatch or placeholder: ' + lang)
        for guide in ('SERVER_QUICKSTART', 'ORIGIN_OPERATIONS'):
            if f'git checkout --detach refs/tags/v{VERSION}\n' not in (ROOT / 'docs' / lang / (guide+'.md')).read_text():
                ok = fail('wrong checkout in ' + lang + guide)
    for rel in ('.github/ISSUE_TEMPLATE/bug_report.yml', '.github/DISCUSSION_TEMPLATE/q-a.yml',
                'docs/COMMUNITY.md', 'docs/ru/COMMUNITY.md'):
        if VERSION not in (ROOT / rel).read_text():
            ok = fail('stale version example: ' + rel)
    for rel in ACTIVE + HANDBOOK:
        p=ROOT/rel
        if not p.is_file(): ok=fail('missing active doc: '+rel); continue
        s=p.read_text(encoding='utf-8')
        if rel in ACTIVE and VERSION not in s: ok=fail('outdated current release doc: '+rel)
        if re.search(r'(?i)\b1\.0\.[01]-rc(?:\.|\b)', s):
            ok=fail('outdated release version: '+rel)
        # No attempt to treat external links, mailto, anchors, or templated URLs as files.
        for target in re.findall(r'(?<!!).*?\[[^\]\n]+\]\(([^)]+)\)',s):
            path=target.split('#',1)[0].split('?',1)[0]
            if not path or path.startswith(('https://','http://','mailto:','/')): continue
            if not (p.parent/path).exists(): ok=fail('dead local link: '+rel+' -> '+path)
    for rel, marker in REQUIRED:
        if marker not in (ROOT/rel).read_text(): ok=fail('missing feature/risk marker: '+rel+': '+marker)
    if ok: print(f'PASS: 1.0.1 version, signer gate and {len(ACTIVE)} current EN/RU docs + {len(HANDBOOK)} handbook pages checked')
    return 0 if ok else 1

if __name__=='__main__': sys.exit(check())
