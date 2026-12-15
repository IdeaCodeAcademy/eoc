import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

RUN = Path(__file__).resolve().parent
MOD = 'eoc_demo_asset_register'
NATIVE_ADDON = Path('/private/tmp/eoc-p61-native.v4ddOg') / MOD
PROJECT = f"eoc_p61f_native_{RUN.name.split('.')[-1].lower()}"
DB = f"eoc_p61f_asset_{RUN.name.split('.')[-1].lower()}"
ROOT_EVIDENCE = RUN / 'evidence'
EVIDENCE = ROOT_EVIDENCE
SECRET = (RUN / 'throwaway.env').read_text().strip().split('=', 1)[1]
COMPOSE = [
    shutil.which('docker') or '/usr/local/bin/docker', '--context', 'desktop-linux', 'compose',
    '--env-file', str(RUN / 'throwaway.env'), '-f', str(RUN / 'compose.yaml'), '-p', PROJECT,
]
ODOO_CONFIG = [
    '--no-http', '--http-interface=127.0.0.1', '--max-cron-threads=0', '--without-demo',
    '--db_host=db', '--db_user=eoc_qa', f'--db_password={SECRET}', '--db_port=5432',
    '--addons-path=/opt/community/odoo/addons,/opt/community/addons,/mnt/native-addons',
]


def write(name, payload):
    (EVIDENCE / name).write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n')


def inventory(path):
    parts = {}
    if not path.is_dir() or path.is_symlink():
        raise ValueError(f'Missing regular module directory: {path}')
    for name in sorted(path.rglob('*')):
        rel = name.relative_to(path)
        if '__pycache__' in rel.parts or name.suffix == '.pyc':
            continue
        if any(part.startswith('.') for part in rel.parts) or name.is_symlink():
            raise ValueError(f'Refusing unexpected module entry: {rel}')
        if name.is_file():
            if name.stat().st_size > 4_194_304:
                raise ValueError(f'Module file exceeds size limit: {rel}')
            parts[rel.as_posix()] = hashlib.sha256(name.read_bytes()).hexdigest()
        elif not name.is_dir():
            raise ValueError(f'Refusing non-regular module file: {rel}')
    if '__manifest__.py' not in parts or 'security/ir.access.csv' not in parts:
        raise ValueError('Module manifest or current Odoo 20 access CSV is missing')
    payload = ''.join(f'{sha}  {name}\n' for name, sha in sorted(parts.items()))
    return {'module': MOD, 'sha256': hashlib.sha256(payload.encode()).hexdigest(), 'files': parts}


def stage():
    expected = inventory(NATIVE_ADDON)
    destination = RUN / 'addons' / MOD
    if destination.exists():
        if inventory(destination) != expected:
            # Preserve the earlier revision and move only our disposable snapshot.
            letter = inventory(destination)['sha256'][:16]
            previous = RUN / (MOD + '_' + letter)
            if previous.exists():
                raise ValueError(f'Existing archived snapshot: {previous}')
            destination.rename(previous)
    if not destination.exists():
        shutil.copytree(NATIVE_ADDON, destination, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    if inventory(destination) != expected:
        raise ValueError('Native module changed while staging')
    write('staged-inventory.json', expected)
    print(json.dumps(expected, sort_keys=True))


def command(tag, argv, commands, stdin=None, timeout=260):
    start = time.monotonic()
    start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        res = subprocess.run(argv, cwd=RUN, input=stdin, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=timeout)
        raw, code = res.stdout, res.returncode
    except subprocess.TimeoutExpired as error:
        raw, code = error.stdout or b'', 124
    safe = raw.decode('utf-8', errors='replace').replace(SECRET, '<throwaway-db-password>')
    log_file = EVIDENCE / (tag + '.log')
    log_file.write_text(safe)
    rendered = shlex.join(argv).replace(SECRET, '<throwaway-db-password>')
    if stdin is not None:
        rendered += ' < staged-fixed-QA-script'
    commands.append({
        'name': tag, 'command': rendered, 'exit_code': code, 'started_at_utc': start_utc,
        'duration_seconds': round(time.monotonic() - start, 3), 'log': log_file.name,
        'log_sha256': hashlib.sha256(log_file.read_bytes()).hexdigest(),
    })
    print(f'{tag}: exit {code}', flush=True)
    if code:
        raise RuntimeError(f'{tag} failed, exit {code}; see {log_file.name}')
    return safe


def summary(log):
    counts = [tuple(int(n) for n in row) for row in re.findall(r'(\d+) failed, (\d+) error\(s\) of (\d+) tests', log)]
    methods = sorted(set(re.findall(r'odoo\.addons\.eoc_demo_asset_register\.tests[^:\n]*: Starting ([^.\s]+\.[a-zA-Z0-9_]+)', log)))
    if not counts or not methods or any(failed or errors for failed, errors, _ in counts):
        raise ValueError('Successful exit did not include specific zero-failure native addon tests')
    return {'native_methods': methods, 'native_method_count': len(methods), 'odoo_test_totals': counts}


def sql_query(tag, query, commands):
    return command(tag, COMPOSE + [
        'exec', '-T', 'db', 'psql', '-X', '-tA', '-U', 'eoc_qa', '-d', 'postgres', '--no-password',
        '-v', 'ON_ERROR_STOP=1', '-c', query,
    ], commands, timeout=30).strip()


def odoo_shell(tag, script, mode, marker, commands):
    content = (RUN / 'qa' / script).read_bytes()
    log = command(tag, COMPOSE + ['run', '--rm', '--no-deps', '-T', '-e', f'EOC_QA_OPER={mode}', 'odoo', 'shell',
                                  *ODOO_CONFIG, '-d', DB], commands, stdin=content, timeout=155)
    records = [json.loads(line.split('=', 1)[1]) for line in log.splitlines() if line.startswith(marker + '=')]
    if len(records) != 1:
        raise ValueError(f'{tag} did not produce one complete JSON evidence marker')
    return records[0]


def run():
    global EVIDENCE, DB
    preflight = json.loads((ROOT_EVIDENCE / 'pinned-source.json').read_text())
    if preflight['status'] != 'PASS' or preflight['source_revision'] != '3cd2912ec1fd23193316157c1fa0001226b5cda0':
        raise ValueError('Pinned Community source proof is missing')
    staged = json.loads((ROOT_EVIDENCE / 'staged-inventory.json').read_text())
    if inventory(RUN / 'addons' / MOD) != staged or inventory(NATIVE_ADDON) != staged:
        raise ValueError('Staged and live native module contents must match before runtime execution')
    if not all((RUN / 'qa' / p).is_file() for p in ('oracle.py', 'concurrency.py')):
        raise ValueError('Fixed QA scripts must be staged before native QA dispatch')
    daemon = subprocess.run([COMPOSE[0], '--context', 'desktop-linux', 'version', '--format', '{{.Server.Version}}'],
                            cwd=RUN, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=8)
    if daemon.returncode or not re.fullmatch(rb'[0-9]+(?:\.[0-9]+){2}[^\r\n]*', daemon.stdout.strip()):
        raise ValueError('Scoped desktop-linux daemon unreachable; no module install or QA attempt started')
    validation_scripts = {
        'oracle.py': hashlib.sha256((RUN / 'qa' / 'oracle.py').read_bytes()).hexdigest(),
        'concurrency.py': hashlib.sha256((RUN / 'qa' / 'concurrency.py').read_bytes()).hexdigest(),
        'runtime.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    attempt = hashlib.sha256(json.dumps([staged['sha256'], validation_scripts], sort_keys=True).encode()).hexdigest()[:12]
    DB += '_' + attempt
    EVIDENCE = ROOT_EVIDENCE / 'attempts' / attempt
    EVIDENCE.parent.mkdir(exist_ok=True)
    EVIDENCE.mkdir(exist_ok=False)
    write('staged-inventory.json', staged)
    data = {
        'database_name': DB, 'compose_project': PROJECT, 'edition': 'Community', 'pinned_source': preflight,
        'module_inventory': staged, 'host_ports': [], 'docker_context': 'desktop-linux', 'commands': [],
        'validation_scripts': validation_scripts, 'attempt_id': attempt,
        'status': 'BLOCKED',
    }
    commands = data['commands']
    try:
        version = command('docker-version', [COMPOSE[0], '--context', 'desktop-linux', 'version', '--format', '{{json .}}'], commands, timeout=8)
        data['docker'] = json.loads(version)
        data['compose'] = command('compose-version', COMPOSE + ['version'], commands, timeout=8).strip()
        logs = command('database-service', COMPOSE + ['up', '-d', '--wait', 'db'], commands, timeout=45)
        data['postgres_version'] = sql_query('database-version', 'SHOW server_version', commands)
        if sql_query('assert-empty-db', f"SELECT count(*) FROM pg_database WHERE datname = '{DB}'", commands) != '0':
            raise ValueError('Dedicated QA database already exists')
        install = command('clean-install-tests', COMPOSE + ['run', '--rm', '--no-deps', '-T', 'odoo', *ODOO_CONFIG, '-d', DB,
                          '--stop-after-init', '-i', MOD, '--test-tags', f'/{MOD}'], commands)
        data['clean_install'] = summary(install)
        data['business_rules'] = odoo_shell('business-direct-orm', 'oracle.py', 'business', 'EOC_QA_EVIDENCE', commands)
        data['concurrency'] = odoo_shell('concurrency', 'concurrency.py', 'concurrency', 'EOC_CONCURRENCY_EVIDENCE', commands)
        if data['concurrency'].get('status') != 'PASS':
            raise ValueError('Concurrency evidence did not classify the observed run as PASS')
        before = odoo_shell('seed-and-read-nonempty', 'oracle.py', 'seed', 'EOC_QA_EVIDENCE', commands)
        write('before-upgrade.json', before)
        data['before_upgrade'] = before
        if before['asset_count'] <= 0:
            raise ValueError('Upgrade evidence must start with a nonempty synthetic dataset')
        upgrade = command('module-upgrade-tests', COMPOSE + ['run', '--rm', '--no-deps', '-T', 'odoo', *ODOO_CONFIG, '-d', DB,
                          '--stop-after-init', '-u', MOD, '--test-tags', f'/{MOD}'], commands)
        data['upgrade'] = summary(upgrade)
        after = odoo_shell('post-upgrade-persistence', 'oracle.py', 'after', 'EOC_QA_EVIDENCE', commands)
        write('after-upgrade.json', after)
        data['after_upgrade'] = after
        if before['snapshot'] != after['snapshot'] or before['asset_count'] != after['asset_count']:
            raise ValueError('Post-upgrade snapshots do not preserve existing synthetic module data')
        data['persistence_status'] = 'PASS'
        if inventory(RUN / 'addons' / MOD) != staged or inventory(NATIVE_ADDON) != staged:
            raise ValueError('Native module content changed during execution')
        data['status'] = 'PASS'
    except Exception as error:
        data.update(status='FAIL', failure=str(error))
        print(f'Observed QA did not complete: {error}', file=sys.stderr)
    write('runtime-report.json', data)
    shutil.copyfile(EVIDENCE / 'runtime-report.json', ROOT_EVIDENCE / 'runtime-report.json')
    print('EOC_QA_REPORT=' + str(ROOT_EVIDENCE / 'runtime-report.json'))
    return int(data['status'] != 'PASS')


def main():
    modes = {'stage': stage, 'run': run}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        raise SystemExit('Use runtime.py stage or the fixed qa_run.sh launcher')
    raise SystemExit(modes[sys.argv[1]]() or 0)


if __name__ == '__main__':
    main()
