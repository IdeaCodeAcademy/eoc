"""Small dependency-free PEP 517/660 backend for EOC's reviewed, pure Python file list."""

import base64
import csv
import gzip
import hashlib
import io
import json
import re
import tarfile
import tomllib
import zipfile
from pathlib import Path

from eoc.installer import version_key

ROOT = Path(__file__).resolve().parent
META = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
NAME = META["name"].replace("-", "_")


def _read(name):
    file = ROOT / name
    if (not re.fullmatch(r"[a-zA-Z0-9_./-]+", name) or file.resolve() != file or not file.is_relative_to(ROOT)
            or any(part.startswith(".") for part in name.split("/")) or not file.is_file()):
        raise ValueError(f"Invalid distribution entry {name!r}")
    return file.read_bytes()


def _inventory():
    version_key(META["version"])
    config = json.loads(_read("eoc.yaml"))
    schema = json.loads(_read("configurations/eoc.schema.json"))
    if (config["project"]["version"] != META["version"]
            or schema["properties"]["project"]["properties"]["version"]["const"] != META["version"]):
        raise ValueError("EOC scaffold identity differs from pyproject.toml.")
    record = json.loads(_read("distribution.json"))
    names = record["modules"] + record["resources"] + record["build"]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate distribution file.")
    if set(record["modules"]) != {p.relative_to(ROOT).as_posix() for p in (ROOT / "eoc").glob("*.py")}:
        raise ValueError("Update the reviewed distribution.json module list.")
    return record


def _metadata(version):
    fields = ["Metadata-Version: 2.4", f"Name: {META['name']}", f"Version: {version}",
              f"Summary: {META['description']}", f"Requires-Python: {META['requires-python']}",
              f"License-Expression: {META['license']}", "License-File: LICENSE",
              "Description-Content-Type: text/markdown"]
    if META["dependencies"]:
        raise ValueError("Core dependency changes require explicit backend review.")
    for extra, requirements in META["optional-dependencies"].items():
        fields.append(f"Provides-Extra: {extra}")
        fields.extend(f'Requires-Dist: {req}; extra == "{extra}"' for req in requirements)
    return ("\n".join(fields) + "\n\n").encode() + _read(META["readme"])


def _payload(version):
    manifest = _inventory()
    files = {path: _read(path) for path in manifest["modules"]}
    files.update({"eoc/_data/" + path: _read(path) for path in manifest["resources"]})
    if version != META["version"]:
        # Keep explicitly requested release fixtures internally consistent.
        for path in ("eoc/_data/eoc.yaml", "eoc/_data/configurations/eoc.schema.json"):
            files[path] = files[path].replace(json.dumps(META["version"]).encode(), json.dumps(version).encode())
    hashes = {name.removeprefix("eoc/"): hashlib.sha256(data).hexdigest() for name, data in files.items()}
    files["eoc/_inventory.json"] = json.dumps({"version": version, "hashes": hashes}, sort_keys=True).encode()
    return files


def _wheel(directory, version, *, editable=False):
    version_key(version)
    stem = f"{NAME}-{version}"
    info = stem + ".dist-info/"
    dest = Path(directory) / (stem + "-py3-none-any.whl")
    files = _payload(version)
    if editable:
        if any(c in str(ROOT) for c in "\r\n"):
            raise ValueError("Unsupported path for editable installation.")
        files = {f"{NAME}.pth": (str(ROOT) + "\n").encode("utf-8")}
    scripts = "\n".join(f"{key} = {val}" for key, val in META["scripts"].items())
    files.update({
        info + "METADATA": _metadata(version),
        info + "WHEEL": b"Wheel-Version: 1.0\nGenerator: eoc_build\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        info + "entry_points.txt": ("[console_scripts]\n" + scripts + "\n").encode(),
        info + "licenses/LICENSE": _read("LICENSE"),
    })
    rows = io.StringIO(newline="")
    record = csv.writer(rows)
    for key, data in sorted(files.items()):
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        record.writerow([key, "sha256=" + digest, len(data)])
    record.writerow([info + "RECORD", "", ""])
    files[info + "RECORD"] = rows.getvalue().encode()
    with zipfile.ZipFile(dest, "w") as archive:
        for key, data in sorted(files.items()):
            entry = zipfile.ZipInfo(key)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    return dest.name


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    return _wheel(wheel_directory, META["version"])


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    return _wheel(wheel_directory, META["version"], editable=True)


def build_sdist(sdist_directory, config_settings=None):
    version = META["version"]
    stem = f"{NAME}-{version}"
    dest = Path(sdist_directory) / (stem + ".tar.gz")
    manifest = _inventory()
    files = {path: _read(path) for path in manifest["build"] + manifest["resources"] + manifest["modules"]}
    files["PKG-INFO"] = _metadata(version)
    with dest.open("wb") as target, gzip.GzipFile(fileobj=target, mode="wb", mtime=0) as compressed, \
            tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for key, data in sorted(files.items()):
            entry = tarfile.TarInfo(f"{stem}/{key}")
            entry.size = len(data)
            entry.mode = 0o755 if key == "install.sh" else 0o644
            archive.addfile(entry, io.BytesIO(data))
    return dest.name
