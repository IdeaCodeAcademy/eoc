#!/bin/sh
set -eu
base=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
exec "${EOC_PYTHON:-python3}" -I -B -X utf8 "$base/phase_11c1_platform_kit.py" run "$@"
