#!/bin/sh
set -eu
if [ "$#" -ne 0 ]; then
    echo 'The native QA launcher takes no arguments.' >&2
    exit 2
fi
exec /usr/bin/python3 "$(dirname "$0")/runtime.py" run
