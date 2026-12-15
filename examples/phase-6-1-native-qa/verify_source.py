import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

run = Path('/private/tmp/eoc-p61f-docker.current').read_text().strip()
root = Path(run) / 'pinned'
git = Path('/private/tmp/eoc-p3-public.GsyOQD')
pin = '3cd2912ec1fd23193316157c1fa0001226b5cda0'
items = subprocess.check_output(['git', '-C', str(git), 'ls-tree', '-rz', pin, '--', 'odoo', 'addons', 'odoo-bin'])
expected = {}
for row in items.rstrip(b'\0').split(b'\0'):
    details, rel = row.split(b'\t', 1)
    mode, kind, expected_hash = details.decode().split()
    if kind != 'blob':
        raise RuntimeError(f'Unexpected object: {kind} {os.fsdecode(rel)}')
    expected[os.fsdecode(rel)] = (mode, expected_hash)
actual = {}
for directory, dirs, files in os.walk(root, followlinks=False):
    for name in [*files, *(name for name in dirs if (Path(directory) / name).is_symlink())]:
        path = Path(directory) / name
        relative = path.relative_to(root).as_posix()
        st_mode = path.lstat().st_mode
        if stat.S_ISLNK(st_mode):
            data = os.fsencode(path.readlink())
            mode = '120000'
        else:
            if not stat.S_ISREG(st_mode):
                raise RuntimeError(f'Unexpected extracted file type: {relative}')
            data = path.read_bytes()
            mode = '100755' if st_mode & 0o111 else '100644'
        actual[relative] = (mode, hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest())
if expected != actual:
    diff = [path for path in sorted(expected.keys() | actual.keys()) if expected.get(path) != actual.get(path)]
    raise RuntimeError(f'{len(diff)} mismatch(es) against pinned source; sample: {diff[:6]}')
report = {'source_revision': pin, 'verified_git_blobs_and_modes': len(actual), 'status': 'PASS', 'tree_roots': ['odoo', 'addons', 'odoo-bin'], 'source_archive_sha256': hashlib.file_digest(Path('/private/tmp/eoc-p3-archive.eZc6W8').open('rb'), 'sha256').hexdigest()}
(Path(run) / 'evidence' / 'pinned-source.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
print(json.dumps(report, sort_keys=True))
