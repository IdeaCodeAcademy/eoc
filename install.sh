#!/bin/sh
# Run a reviewed local bootstrap. Never edit shell startup files.
set -eu
base=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd)
if [ -f "$base/bootstrap.py" ]; then
    script="$base/bootstrap.py"
else
    script="$base/eoc/installer.py"
fi
if [ -n "${EOC_PYTHON:-}" ]; then
    exec "$EOC_PYTHON" -I -B "$script" "$@"
fi
for python in python3 python3.14 python3.13 python3.12 python3.11 python; do
    if command -v "$python" >/dev/null 2>&1 && "$python" -I -B -c 'import sys;sys.exit(sys.version_info < (3,11))'; then
        exec "$python" -I -B "$script" "$@"
    fi
done
echo 'EOC needs Python 3.11+ with venv. Set EOC_PYTHON to the interpreter path.' >&2
exit 3
