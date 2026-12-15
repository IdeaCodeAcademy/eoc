"""Package identity, profile selection and read-only runtime resource lookup."""

import hashlib
import json
import re
import tomllib
from importlib import metadata
from pathlib import Path

NAME = "everything-odoo-code"


def _product_version():
    """Read the checkout's pyproject or its generated distribution metadata."""
    package = Path(__file__).resolve().parent
    if (package / "_inventory.json").exists() or (package / "_data").exists():
        return metadata.version(NAME)
    with (package.parent / "pyproject.toml").open("rb") as stream:
        return tomllib.load(stream)["project"]["version"]


VERSION = _product_version()
SCHEMAS = {"configuration": 1, "project": 1, "memory": 2, "workflow": 1, "source": 1, "installation": 1}
BASE = ("core", "rules", "knowledge", "source")
DEVELOPER = (*BASE, "skills", "agents", "context", "workflows", "quality", "hooks", "memory", "git", "adapters")
PROFILES = {
    "minimal": BASE,
    "developer": DEVELOPER,
    "business_analyst": (*BASE, "skills", "agents", "context", "workflows", "adapters"),
    "qa": (*DEVELOPER, "runner"),
    "full": (*DEVELOPER, "runner", "mcp", "organization"),
    "organization": (*DEVELOPER, "organization"),
    "custom": (),
}


def components(profile, custom=()):
    if profile not in PROFILES:
        raise ValueError("Unknown installation profile.")
    if profile != "custom":
        if custom:
            raise ValueError("Component selection requires the custom profile.")
        return list(PROFILES[profile])
    if not custom or not set(custom) <= set(PROFILES["full"]):
        raise ValueError("Select known components for the custom profile.")
    return list(dict.fromkeys(("core", *custom)))


def resource_root():
    """Pip unpacks wheels on disk. Editable installs refer to the reviewed checkout."""
    package = Path(__file__).resolve().parent
    if (package / "_inventory.json").exists() or (package / "_data").exists():
        return package / "_data"
    return package.parent


def verify_resources(root=None):
    package = Path(__file__).resolve().parent
    root = (root or resource_root()).resolve()
    if root == package / "_data":
        inventory = json.loads((package / "_inventory.json").read_text(encoding="utf-8"))
        if (not isinstance(inventory, dict) or inventory.get("version") != VERSION
                or not isinstance(inventory.get("hashes"), dict) or "__main__.py" not in inventory["hashes"]
                or "_data/rules/registry.yaml" not in inventory["hashes"]
                or not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h)
                           for h in inventory["hashes"].values())):
            raise ValueError("Package identity mismatch.")
        base, files = package, inventory["hashes"]
    else:
        entries = json.loads((root / "distribution.json").read_text(encoding="utf-8"))
        base = root
        files = dict.fromkeys(entries["resources"] + entries["modules"])
    for name, expected in files.items():
        path = base / name
        if (not name or Path(name).is_absolute() or ".." in Path(name).parts or not path.is_relative_to(base)
                or path.resolve() != path or not path.is_file()):
            raise ValueError("Missing or redirected distribution resource.")
        if expected and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Modified distribution resource.")
    return {"verified": len(files), "verification": "sha256" if base == package else "source inventory"}
