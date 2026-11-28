"""Regression tests: production and lab show live staged progress, no fake 100%."""
from pathlib import Path
import os
import subprocess
import textwrap

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'tools/installer-progress.sh'


def read_source(path):
    return (ROOT / path).read_text()


def run_script(tmp_path, body):
    env = os.environ.copy()
    env['MBOX_INSTALL_LOG_DIR'] = str(tmp_path / 'logs')
    return subprocess.run(['bash', '-c', 'set -euo pipefail\n' +
                           f'source {LIB}\n' + body],
                          text=True, capture_output=True,
                          env=env, timeout=20)


def test_progress_reports_actual_steps_with_a_private_log(tmp_path):
    result = run_script(tmp_path, textwrap.dedent('''\
        installer_begin test-example 2
        installer_step "Compile Go"
        installer_task bash -c 'echo hello-compiler; sleep .15'
        installer_step "Validate"
        installer_task true
        installer_done
    '''))
    assert result.returncode == 0, result.stderr
    assert '[  0%]' in result.stdout
    assert '[ 50%]' in result.stdout
    assert '[100%]' in result.stdout
    assert 'Compile Go' in result.stdout
    assert 'Validate' in result.stdout
    assert 'hello-compiler' not in result.stdout
    logs = list((tmp_path / 'logs').glob('test-example.*.log'))
    assert len(logs) == 1
    assert 'hello-compiler' in logs[0].read_text()
    assert logs[0].stat().st_mode & 0o077 == 0


def test_failed_stage_reports_error_without_claiming_success(tmp_path):
    result = run_script(tmp_path, textwrap.dedent('''\
        installer_begin test-failure 2
        installer_step "Compile broken component"
        installer_task bash -c 'echo compiler-err; exit 9'
        installer_step "NEVER EXECUTED"
        installer_task true
        installer_done
    '''))
    assert result.returncode == 9
    assert 'INSTALLATION FAILED' in result.stderr or 'INSTALLATION FAILED' in result.stdout
    assert 'compiler-err' in (result.stderr + result.stdout)
    assert 'NEVER EXECUTED' not in result.stdout
    assert '[100%]' not in result.stdout


def test_both_installers_share_progress_and_keep_lab_check_readonly():
    prod = read_source('install.sh')
    lab = read_source('tools/install-experimental.sh')
    assert 'source "$ROOT/tools/installer-progress.sh"' in prod
    assert 'source "$ROOT/tools/installer-progress.sh"' in lab
    assert 'installer_begin production-origin "$((10 + FRESH_INSTALL))"' in prod
    assert 'installer_begin "experimental-$NAME" 10' in lab
    assert prod.index('source "$ROOT/tools/installer-progress.sh"') < prod.index('if [[ $# == 1 && $1 == --relay-only ]]')
    assert lab.index('if [[ "$MODE" == check ]]; then') < lab.index('installer_begin "experimental-$NAME"')
    assert 'systemctl restart mbox-server' not in lab
    assert 'installer_done' in prod and 'installer_done' in lab
