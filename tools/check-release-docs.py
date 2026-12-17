#!/usr/bin/env python3
"""Read-only rc.3 working-tree documentation and release identity gate.

Dated earlier-beta docs are historical evidence and are intentionally excluded
from current-version assertions. Fail closed on missing links in active docs.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.0-rc.3'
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
ACTIVE += ['RC3_IMPLEMENTATION_REPORT.md', 'RC3_TEST_REPORT.md',
           'RC3_HOME_ACCEPTANCE.md', 'RC3_CHANGELOG.md']
HISTORICAL = ['docs/BETA52_STATUS.md', 'docs/ru/BETA52_STATUS.md', 'docs/BETA52_MIGRATION.md', 'docs/ru/BETA52_MIGRATION.md', 'docs/BETA52_MBD3_INTEGRATION.md', 'docs/BETA52_STABILIZATION.md', 'docs/BETA44_DATAGRAM_EXPERIMENT.md', 'docs/ru/BETA44_DATAGRAM_EXPERIMENT.md', 'docs/BETA44_FASTCGI_RECOVERY.md', 'docs/ru/BETA44_FASTCGI_RECOVERY.md', 'docs/BETA44_MONITORING.md', 'docs/ru/BETA44_MONITORING.md', 'docs/BETA44_OPERATIONS.md', 'docs/ru/BETA44_OPERATIONS.md', 'docs/BETA44_RELAY_DEPLOYMENT.md', 'docs/ru/BETA44_RELAY_DEPLOYMENT.md']
HISTORICAL += ['docs/RC1_MBD3_ONLY.md', 'docs/ru/RC1_MBD3_ONLY.md',
               'docs/RC1_UPDATER.md', 'docs/ru/RC1_UPDATER.md']
REQUIRED = [
    ('README.md', 'MBD3'), ('README.ru.md', 'MBD3'),
    ('RELEASE_NOTES.md', 'MBD3'), ('RELEASE_NOTES.ru.md', 'MBD3'),
    ('README.md', 'DATAGRAM'), ('README.ru.md', 'DATAGRAM'),
    ('RELEASE_NOTES.md', 'REG.RU'), ('RELEASE_NOTES.ru.md', 'REG.RU'),
    ('docs/ARCHITECTURE.md', 'MBD2'), ('docs/ru/ARCHITECTURE.md', 'MBD2'),
    ('docs/BETA44_DATAGRAM_EXPERIMENT.md', 'No periodic'),
    ('docs/ru/BETA44_DATAGRAM_EXPERIMENT.md', 'PING'),
    ('docs/GITHUB_RELEASE_BODY.md', 'PENDING_SIGNED_APK_SHA256'),
    ('docs/ru/GITHUB_RELEASE_BODY.md', 'PENDING_SIGNED_APK_SHA256'),
]

def fail(message):
    print('FAIL:', message, file=sys.stderr)
    return False

def check():
    ok = True
    if (ROOT/'VERSION').read_text().strip() != VERSION:
        ok = fail('VERSION is not rc.3')
    code=(ROOT/'android/app/build.gradle').read_text()
    for part in ("versionCode 17", "versionName '1.0.0-rc.3'", "applicationId 'io.mbox.android'"):
        if part not in code: ok = fail('Gradle version or applicationId: '+part)
    for rel, marker in (
        ('tools/mboxctl/mboxctl.py', 'mboxctl 1.0.0-rc.3'),
        ('install.sh', '1.0.0-rc.3'),
        ('tools/build-release-apk.sh', VERSION),
        ('tools/check-production-apk.sh', "versionCode='17' versionName='1.0.0-rc.3'"),
    ):
        if marker not in (ROOT/rel).read_text(): ok=fail('release source mismatch: '+rel)
    admin = (ROOT/'tools/mbox-admin/index.html').read_text()
    for marker in ('CONTROL CENTER · rc.3', 'class="quiet">rc.3</span>'):
        if marker not in admin: ok = fail('outdated admin label: '+marker)
    for rel in ACTIVE + HISTORICAL:
        p=ROOT/rel
        if not p.is_file(): ok=fail('missing active doc: '+rel); continue
        s=p.read_text(encoding='utf-8')
        if rel in ACTIVE and VERSION not in s: ok=fail('outdated current release doc: '+rel)
        # No attempt to treat external links, mailto, anchors, or templated URLs as files.
        for target in re.findall(r'(?<!!).*?\[[^\]\n]+\]\(([^)]+)\)',s):
            path=target.split('#',1)[0].split('?',1)[0]
            if not path or path.startswith(('https://','http://','mailto:','/')): continue
            if not (p.parent/path).exists(): ok=fail('dead local link: '+rel+' -> '+path)
    for rel, marker in REQUIRED:
        if marker not in (ROOT/rel).read_text(): ok=fail('missing feature/risk marker: '+rel+': '+marker)
    if ok: print(f'PASS: rc.3 version, signer gate and {len(ACTIVE)} current EN/RU docs + {len(HISTORICAL)} historical docs checked')
    return 0 if ok else 1

if __name__=='__main__': sys.exit(check())
