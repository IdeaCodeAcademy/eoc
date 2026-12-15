"""Run operator preflight only. This module has no model launcher."""

import argparse
import json
import sys
import tarfile
from pathlib import Path

from .controller import preflight


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--sources", type=Path, help="Approved local Community archive root")
    cli.add_argument("--codex", dest="binary", type=Path, help="Reviewed absolute native binary, never a wrapper")
    cli.add_argument("--treatment", dest="kit", type=Path, help="Private offline venv containing EOC and MCP")
    cli.add_argument("--model", default="NOT_AVAILABLE")
    cli.add_argument("--effort", default="NOT_AVAILABLE")
    cli.add_argument("--catalog", type=Path, help="Optional reviewed single-model metadata, without identity")
    args = cli.parse_args(argv)
    try:
        for k in ("sources", "binary", "kit", "catalog"):
            path = getattr(args, k)
            if path is not None:
                if not path.is_absolute() or path.is_symlink():
                    raise ValueError("Expected an absolute reviewed local path.")
                setattr(args, k, path.resolve(strict=True))
        result = preflight(**vars(args))
    except (OSError, ValueError, RuntimeError, KeyError, tarfile.TarError) as error:
        print(json.dumps({"status": "FAIL", "error": type(error).__name__,
                          "message": "Check the operator freeze, paired inputs and approved local tools."}),
              file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return {"PASS": 0, "BLOCKED": 3, "FAIL": 1}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
