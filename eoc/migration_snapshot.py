"""Immutable declaration snapshots over private Phase 3 indexes, never over a live database."""

import hashlib
import json
import os
import re
import stat
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import source_index as index
from .distribution import resource_root
from .platform_support import NOFOLLOW, private
from .rules import read_json, safe_path, valid_series
from .source_project import Project, _source_entries, _text, _version
from .version_detection import BRANCH
from .versions import profile

SIDES = ("source", "target")
EXTRACTOR_SCHEMA = 1
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
HASH = re.compile(r"[a-f0-9]{64}")
FIELDS = ("kind", "module", "model", "name", "source", "path", "evidence", "class_name", "traits", "id")
DEFAULT_CONFIG = "migration.yaml"


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _relative(root, path):
    require(isinstance(path, str) and path.strip(), "Expected a project-relative directory.")
    path = path.removeprefix("./")
    require(not {".eoc", ".git"}.intersection(path.split("/")), "Private state is outside migration source scope.")
    return safe_path(root, path)


def validate(root, config):
    require(isinstance(config, dict) and not config.keys() - {
        "name", "source", "target", "custom_addons", "oca_addons", "behavior", "options", "synthetic"
    }, "Invalid migration configuration keys.")
    require(isinstance(config.get("name"), str) and KEY.fullmatch(config["name"]), "Expected a portable project label.")
    behavior = config.get("behavior", {})
    require(isinstance(behavior, dict) and not behavior.keys() - {"read_only", "include_tests", "include_oca"}
            and behavior.get("read_only", True) is True and all(type(v) is bool for v in behavior.values())
            and type(config.get("synthetic", False)) is bool, "Migration analysis must be read-only.")
    for side in SIDES:
        spec = config.get(side)
        require(isinstance(spec, dict) and not spec.keys() - {
            "version", "edition", "core_path", "enterprise_path", "custom_addons", "oca_addons", "revision",
            "complete", "reference"
        }, "Both endpoints need independent version and edition declarations.")
        require(valid_series(spec.get("version")) and len(spec["version"]) < 20 and
                spec.get("edition") in ("community", "enterprise"), "Specify an exact series and edition for each endpoint.")
        for flag in ("complete", "reference"):
            require(type(spec.get(flag, False)) is bool, "Coverage and reference flags must be boolean.")
        if "revision" in spec:
            require(isinstance(spec["revision"], str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", spec["revision"]),
                    "Provide a complete repository revision.")
        if "enterprise_path" in spec:
            require(spec["edition"] == "enterprise", "Enterprise sources require an Enterprise endpoint.")
        for k in ("core_path", "enterprise_path"):
            if k in spec:
                _relative(root, spec[k])
        if spec.get("reference"):
            require(not any(k in spec for k in ("core_path", "enterprise_path", "oca_addons", "custom_addons"))
                    and not config.get("oca_addons") and not (side == "source" and config.get("custom_addons"))
                    and not spec.get("complete"), "Reference samples cannot replace configured local files.")
    for spec in (config, config["source"], config["target"]):
        for k in ("custom_addons", "oca_addons"):
            paths = spec.get(k, [])
            require(isinstance(paths, list) and len(paths) <= 100, "Provide an ordered list of addon roots.")
            for path in paths:
                _relative(root, path)
    from .migration_plan import validate_options

    validate_options(config.get("options", {}))
    return config


def read_config(root, filename=DEFAULT_CONFIG):
    path = _relative(root, filename)
    require(path.is_file(), "Select a migration config or use --from and --to for a reference comparison.")
    value = read_json(_text(path))
    if isinstance(value, dict) and set(value) == {"migration"}:
        value = value["migration"]
    return validate(root, value)


def initialize(root, filename, config):
    path = _relative(root, filename)
    validate(root, config)
    for side in SIDES:
        require(all(not path.is_relative_to(src.path) for src in _sources(root, config, side)[0]),
                "Save configuration outside upstream source directories.")
    payload = json.dumps({"migration": config}, indent=2) + "\n"
    descriptor = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL | NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(payload)
    return {"status": "CREATED", "config": filename, "next": "Review both roots and run eoc migration validate."}


def _directory(root, parts, *, write):
    for name in parts:
        root = root / name
        if write:
            root.mkdir(mode=0o700, exist_ok=True)
        require(not root.is_symlink() and root.is_dir() and root.resolve() == root, "Missing or unsafe migration cache.")
        if name != ".eoc":
            require(private(root, root.stat(), check_owner=False), "The migration cache must be private.")
    return root


def _store(path, value, *, immutable):
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as stream:
            tmp = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        # Close before publishing or cleaning up, including under Windows sharing rules.
        if immutable:
            os.link(tmp, path)
        else:
            os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _load(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and private(path, info, check_owner=False),
            "Expected private migration metadata.")
    return read_json(path.read_text(encoding="utf-8"))


def _samples():
    path = resource_root() / "versions/migration-samples.json"
    return read_json(path.read_text(encoding="utf-8"))["samples"]


def _sources(root, config, side):
    spec = config[side]
    declared = []
    seen = set()

    def add(kind, path):
        folder = _relative(root, path)
        require(folder not in seen, "Duplicate migration root.")
        seen.add(folder)
        declared.append({"name": f"{kind}_{len(declared)}", "path": str(folder.relative_to(root)), "type": kind})

    for path in spec.get("custom_addons", config.get("custom_addons", []) if side == "source" else []):
        add("custom", path)
    if config.get("behavior", {}).get("include_oca", True):
        for path in spec.get("oca_addons", config.get("oca_addons", [])):
            add("oca", path)
    if spec.get("enterprise_path"):
        add("enterprise", spec["enterprise_path"])
    if spec.get("core_path"):
        add("community", spec["core_path"])
    sources, missing, _ = _source_entries(root, declared, [], False)
    for src in sources:
        match = BRANCH.fullmatch(src.branch or "")
        require(not src.version or src.version == spec["version"], f"Conflicting {side} release metadata.")
        require(not match or match[1] == spec["version"], f"Conflicting {side} Git branch.")
    return sources, missing


def _observe(project, spec, side):
    files, state, missing = {}, [], list(project.report["missing"])
    revision, dirty, detected, enterprise = None, None, None, False
    for ordinal, (src, inventory) in enumerate(index._inventory(project)):
        hashes = {p: index._fingerprint(src.path, p)[0] for p in sorted(inventory)}
        rev = src.revision
        basis = "git" if rev else "unavailable"
        if src.type == "community":
            detected, release = _version(src.path)
            if release:
                hashes[release] = index._fingerprint(src.path, release)[0]
            sample = _samples().get(spec["version"])
            if not rev and detected and sample and sample["files"] == hashes:
                rev, basis = sample["revision"], "reviewed_file_set"
            revision, dirty = rev, src.dirty
        if src.type == "enterprise":
            enterprise = any(f.module for f in inventory.values() if f.path.endswith("__manifest__.py"))
        files[src.name] = hashes
        state.append({"source": src.name, "origin": src.type, "revision": rev, "basis": basis,
                      "dirty": src.dirty, "branch": src.branch, "precedence": ordinal,
                      "repository_id": digest([project.identity, str(src.path)]), "files": len(hashes)})
    require(not spec.get("revision") or spec["revision"] == revision,
            f"Expected {side} revision is unavailable or changed. Resolve the pin before continuing.")
    if not detected:
        missing.append("Community release metadata")
    if not revision:
        missing.append("Community source revision")
    if spec["edition"] == "enterprise" and not enterprise:
        missing.append("Enterprise implementation source")
    if any(item["dirty"] for item in state):
        missing.append("clean working tree")
    return {"project_id": project.identity, "version": spec["version"], "edition": spec["edition"],
            "detected": detected, "revision": revision, "dirty": dirty, "repositories": state,
            "files": files, "side": side, "parser": index.PARSER_VERSION, "extractor": EXTRACTOR_SCHEMA,
            "coverage": {"enterprise": enterprise, "missing": missing, "complete": False,
                         "runtime": "NOT RUN", "mode": "local"}}


def _project(root, config, side, directory):
    sources, missing = _sources(root, config, side)
    spec = config[side]
    identity = digest(str(root))
    return Project(directory, identity, spec["version"], spec["edition"], sources,
                   config.get("behavior", {}).get("include_tests", True),
                   {"conflicts": [], "missing": [f"{m['source']} root unavailable" for m in missing]})


def _inventory(rows):
    modules = {}
    for row in rows:
        if row["kind"] != "module":
            continue
        name = row["module"]
        if name in modules:
            modules[name]["ambiguous"] = True
            continue
        modules[name] = {"origin": row["evidence"]["origin"], "source": row["source"],
                         "depends": row.get("depends", []), "installable": row.get("installable"),
                         "external_dependencies": row.get("external_dependencies", {}),
                         "path": row["path"], "ambiguous": False}
    return modules


def _extract(project, observation, spec):
    from .migration_extract import enrich

    stats = index.scan(project)
    rows = index.entities(project)
    roots = {src.name: src.path for src in project.sources}
    revs = {s["source"]: s["revision"] for s in observation["repositories"]}

    def read_file(name, path):
        expected = observation["files"][name][path]
        sha, _, content = index._fingerprint(roots[name], path)
        require(sha == expected and content is not None, "Source changed or exceeded the parse limit.")
        return content

    for row in rows:
        ev = row["evidence"]
        require(ev["freshness"] == "CURRENT" and ev["fingerprint"] == observation["files"][row["source"]][row["path"]],
                "Project changed during snapshot extraction.")
        ev["revision"] = revs[row["source"]]
    enriched = enrich(rows, read_file)
    modules = _inventory(rows)
    coverage = observation["coverage"]
    coverage.update(diagnostics=len(stats["diagnostics"]), indexed_files=stats["counts"]["files"])
    if not modules:
        coverage["missing"].append("visible module manifests")
    if any(row["ambiguous"] for row in modules.values()):
        coverage["missing"].append("unambiguous addon precedence")
    if stats["diagnostics"]:
        coverage["missing"].append("clean static diagnostics")
    coverage["complete"] = bool(spec.get("complete") and not coverage["missing"]
                                and observation["dirty"] is False and project.include_tests
                                and all(src.dirty is False for src in project.sources))
    compact = [{key: row[key] for key in FIELDS if key in row} for row in enriched]
    return {**observation, "rows": compact, "modules": modules}


def _check(snapshot, identity, scope, side):
    require(snapshot["project_id"] == identity and snapshot["scope"] == scope and snapshot["side"] == side
            and snapshot["id"] == digest({k: v for k, v in snapshot.items() if k != "id"}),
            "Snapshot contents or project scope do not match the recorded identity.")
    return snapshot


def load_snapshot(root, config, side, identifier):
    require(side in SIDES and isinstance(identifier, str) and HASH.fullmatch(identifier), "Invalid snapshot reference.")
    scope = digest(config)
    folder = _directory(root, (".eoc", "migrations", scope, side), write=False)
    item = _load(folder / f"{identifier}.json")
    require(item["id"] == identifier, "Snapshot reference mismatch.")
    return _check(item, digest(str(root)), scope, side)


def capture(root, config, side, *, write=True, refresh=False):
    """Reuse an immutable snapshot only after content, source identities and parser agree."""
    root = root.resolve(strict=True)
    require(side in SIDES, "Choose source or target.")
    spec = config[side]
    if spec.get("reference"):
        return reference(root, config, side)
    scope = digest(config)
    directory = _directory(root, (".eoc", "migrations", scope, side), write=write)
    project = _project(root, config, side, directory)
    observed = _observe(project, spec, side)
    fingerprint = digest(observed)
    pointer = directory / "latest.json"
    previous = None
    if pointer.exists() or pointer.is_symlink():
        previous = load_snapshot(root, config, side, _load(pointer)["id"])
        if previous["fingerprint"] == fingerprint and not refresh:
            return previous
    require(write, "Snapshot missing or stale. Refresh it with the authorized local CLI.")
    data = _extract(project, observed, spec)
    current = _observe(_project(root, config, side, directory), spec, side)
    require(digest(current) == fingerprint, "Source changed during analysis. Retry against a stable tree.")
    if previous and previous["fingerprint"] == fingerprint and previous["rows"] == data["rows"]:
        return previous
    data.update(scope=scope, fingerprint=fingerprint, extracted_at=datetime.now(UTC).isoformat())
    data["id"] = digest(data)
    _store(directory / (data["id"] + ".json"), data, immutable=True)
    _store(pointer, {"id": data["id"]}, immutable=False)
    return data


def reference(root, config, side):
    """Small, precomputed public metadata for offline comparisons. Never use it as local checkout evidence."""
    spec = config[side]
    version, edition = spec["version"], spec["edition"]
    sample = _samples().get(version, {})
    revision = sample.get("revision")
    require(not spec.get("revision") or spec["revision"] == revision, "No reviewed sample for the requested revision.")
    missing = ["complete source tree", "project-specific implementation"]
    if not revision:
        missing.append("reviewed Community declarations")
    if edition == "enterprise":
        missing.append("Enterprise implementation source")
    data = {**sample, "scope": digest(config), "side": side, "revision": revision, "dirty": None,
            "project_id": digest(str(root)), "version": version, "edition": edition, "detected": None,
            "parser": sample.get("parser"), "extractor": EXTRACTOR_SCHEMA, "modules": sample.get("modules", {}), "rows": sample.get("rows", []),
            "coverage": {"mode": "reference", "complete": False, "enterprise": False, "missing": missing,
                         "runtime": "NOT RUN", "support": profile(version, edition)["status"]}}
    data["fingerprint"] = digest(sample)
    data["id"] = digest(data)
    return data


def summary(snapshot):
    return {**{k: v for k, v in snapshot.items() if k not in ("rows", "scope", "files")},
            "declarations": len(snapshot["rows"]), "file_count": sum(
                len(v) if isinstance(v, dict) else 1 for v in snapshot.get("files", {}).values())}


def inspect_endpoint(root, config, side):
    """Check coverage without mutating the snapshot cache."""
    if config[side].get("reference"):
        return summary(reference(root, config, side))
    project = _project(root, config, side, root)
    observed = _observe(project, config[side], side)
    try:
        current = capture(root, config, side, write=False)
    except ValueError:
        observed["coverage"]["missing"].append("current indexed snapshot")
        return {k: v for k, v in observed.items() if k != "files"}
    return summary(current)
