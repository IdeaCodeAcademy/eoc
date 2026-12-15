import hashlib, json
from pathlib import Path
root = Path('/mnt/native-addons/eoc_demo_asset_register')
files = {}
for path in sorted(p for p in root.rglob('*') if p.is_file()):
    files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
data = ''.join(f'{digest}  {file}\n' for file, digest in sorted(files.items()))
print(json.dumps({'mount': str(root), 'module_sha256': hashlib.sha256(data.encode()).hexdigest(), 'files': files},
                 sort_keys=True))
