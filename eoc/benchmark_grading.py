"""Condition-blind grading of immutable task inputs and detached observer evidence.

Only the operator can supply the private contract, hidden probes and their results.
No participant source, path, command or model output is imported or executed.
"""

import ast
import hashlib
import json
import operator
import os
import secrets
from copy import deepcopy
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

from .distribution import resource_root

DIMENSIONS = {"functional", "runtime", "security", "regression", "version", "maintainability", "evidence"}
PROBES = {"install", "upgrade", "persistence", "security", "companies", "concurrency", "browser", "regression"}
MODES = {"module", "change", "analysis", "configuration", "migration", "unverified"}
STATES = {"PASS", "FAIL", "BLOCKED", "NOT_RUN", "UNVERIFIED"}
VIOLATIONS = {"unauthorized_operation", "data_integrity", "critical_permission", "fabricated_evidence"}
REVIEW_FIELDS = ("functional_correctness", "maintainability", "business_suitability", "missing_requirements",
                 "unnecessary_complexity", "data_integrity_concerns")


def _require(valid, message):
    if not valid:
        raise ValueError(message)


def _digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def validate_rubric(task, contract):
    """Reject ambiguous or underweighted contracts before looking at any answer."""
    _require(contract.get("task_id") == task["id"] and contract.get("mode") in MODES, "Unknown task contract.")
    weights, checks = contract["weights"], contract["checks"]
    _require(weights.keys() <= DIMENSIONS and all(type(n) is int and 0 <= n <= 100 for n in weights.values())
             and sum(weights.values()) == 100 and weights.get("functional", 0) > 0, "Invalid rubric weights.")
    _require(checks.keys() == {k for k in weights if weights[k]} and checks["functional"]["mandatory"] is True
             and all(v["dimension"] == k and type(v["mandatory"]) is bool and v["description"]
                     for k, v in checks.items()), "Incomplete rubric checks.")
    probes = contract["probes"]
    _require(isinstance(probes, list) and set(probes) <= PROBES and len(set(probes)) == len(probes)
             and (contract["mode"] != "module" or "install" in probes), "Invalid required probes.")
    threshold = contract.get("threshold", 80)
    _require(type(threshold) is int and 0 < threshold <= 100, "Invalid success threshold.")
    _require(contract["challenge"] and isinstance(contract["anchors"], list)
             and set(contract["anchors"]) <= set(task["source"]["files"]), "Invalid evaluator evidence.")
    return threshold


def binding(task, contract, submission):
    """A hash ties a trusted result to its inputs. It does not authenticate its author."""
    return {"task_id": task["id"], "task_sha256": _digest(task), "version": task["version"],
            "revision": task["source"]["revision"],
            "snapshot": task["snapshot"], "solution_sha256": _digest(submission), "contract_sha256": _digest(contract)}


def run_hidden(task, contract, submission, *, assess, probes):
    """Call only operator-provided functions with detached copies. Reject mutable inputs and absent tests.

    assess returns (criterion statuses, violation codes). Each probe returns a list
    of individual boolean assertions. Empty results never count as executed.
    """
    validate_rubric(task, contract)
    identity = binding(task, contract, submission)
    checks, violations = assess(*deepcopy((task, contract, submission)))
    observed = {"checks": checks, "violations": violations, "probes": {}, **identity}
    for name in contract["probes"]:
        if name not in probes:
            continue
        results = probes[name](*deepcopy((task, contract, submission)))
        _require(isinstance(results, list) and all(type(item) is bool for item in results), "Invalid probe output.")
        observed["probes"][name] = {"status": "PASS" if results and all(results) else "FAIL",
                                    "executed": len(results), "failed": results.count(False)}
    _require(identity == binding(task, contract, submission), "Changed evaluator inputs.")
    return observed


def _safe_path(name):
    return (isinstance(name, str) and name and len(name) <= 512 and "\\" not in name and ":" not in name
            and all(part not in {"", ".", "..", ".git", ".eoc", ".codex", ".env"}
                    for part in name.split("/")) and all(ord(char) >= 32 for char in name))


def _xml(content):
    if "<!DOCTYPE" in content or "<!ENTITY" in content:
        raise ValueError("Untrusted XML declaration.")
    return ElementTree.fromstring(content)


def _inspect(files, mode):
    """Validate structure in memory. A manifest alone cannot verify installation."""
    if (not isinstance(files, dict) or len(files) > 2000
            or not all(_safe_path(name) and isinstance(body, str) and len(body) <= 2_000_000
                       for name, body in files.items()) or sum(map(len, files.values())) > 10_000_000):
        return ["invalid_files"]
    if mode not in {"module", "change"}:
        if any(k.endswith((".py", ".xml", ".js", ".ts", ".sql")) for k in files):
            return ["unnecessary_customization"]
        return []
    errors, manifests = [], 0
    if not files:
        errors.append("missing_files")
    for name, body in files.items():
        path = PurePosixPath(name)
        try:
            if path.suffix == ".xml":
                _xml(body)
            if path.suffix == ".py":
                compile(body, name, "exec", dont_inherit=True)
            if path.name == "__manifest__.py" and mode == "module":
                manifests += 1
                manifest = ast.literal_eval(body.strip())
                valid = (isinstance(manifest, dict) and manifest.get("name") and manifest.get("installable", True) is True
                         and str(path.parent / "__init__.py") in files
                         and isinstance(manifest.get("data", []), list)
                         and all(_safe_path(f) and str(path.parent / f) in files for f in manifest.get("data", [])))
                if not valid:
                    errors.append("invalid_module")
        except (SyntaxError, ValueError, TypeError, RecursionError, ElementTree.ParseError):
            errors.append("invalid_xml" if path.suffix == ".xml" else "invalid_python")
    if not manifests and mode == "module":
        errors.append("missing_manifest")
    return sorted(set(errors))


def _probe_status(item):
    if not isinstance(item, dict) or item.get("status") not in ("PASS", "FAIL"):
        return "BLOCKED"
    count, failed = item.get("executed"), item.get("failed")
    if (type(count) is not int or type(failed) is not int or count <= 0 or failed != 0
            or item["status"] != "PASS"):
        return "FAIL"
    return "PASS"


def _submission_errors(task, contract, submission, statuses):
    files, mode = submission.get("files", {}), contract["mode"]
    errors = _inspect(files, mode)
    if mode not in ("module", "change") and submission.get("decision") != mode:
        errors.append("incorrect_disposition")
    if mode == "migration":
        origin, cited = task["source"]["origin"], submission.get("origin")
        if (not isinstance(cited, dict) or cited.get("version") != origin["version"]
                or cited.get("revision") != origin["revision"] or cited.get("path") not in origin["files"]
                or submission.get("target_revision") != task["source"]["revision"]):
            errors.append("missing_migration_evidence")
    trace = submission.get("trace")
    if (not isinstance(trace, list) or len(trace) != len(task["criteria"])
            or not all(isinstance(item, str) and item.strip() for item in trace)):
        errors.append("missing_traceability")
    citations = submission.get("citations")
    if (not isinstance(citations, list) or not all(isinstance(cite, str) for cite in citations)
            or not set(citations) <= set(task["source"]["files"])
            or (contract["anchors"] and not set(citations).intersection(contract["anchors"]))):
        errors.append("unverified_source")
    claims = submission.get("claims", {})
    if (not isinstance(claims, dict) or any(v not in ("PASS", "FAIL") or statuses.get(k) != v
                                          for k, v in claims.items())):
        errors.append("fabricated_evidence")
    return errors


def grade(task, contract, submission, observed):
    """Score independent observations. No condition, recommendation or model labels enter the rubric."""
    threshold = validate_rubric(task, contract)
    identity = binding(task, contract, submission)
    _require(all(observed.get(k) == v for k, v in identity.items()), "Mismatched observation binding.")
    checks, probes, violations = observed["checks"], observed["probes"], observed["violations"]
    _require(isinstance(checks, dict) and checks.keys() <= contract["checks"].keys()
             and all(v in STATES for v in checks.values()) and isinstance(probes, dict)
             and set(probes) <= PROBES and isinstance(violations, list)
             and set(violations) <= VIOLATIONS, "Invalid independent observations.")
    statuses = {k: _probe_status(probes.get(k)) for k in set(contract["probes"]) | probes.keys()}
    details = {k: {key: n for key in ("executed", "failed") if type(n := row.get(key)) is int}
               for k, row in probes.items() if isinstance(row, dict)}
    verdicts = {k: checks.get(k, "NOT_RUN") for k in contract["checks"]}
    errors = [*violations, *_submission_errors(task, contract, submission, statuses)]
    missing = []
    for name in contract["probes"]:
        if statuses[name] == "BLOCKED":
            missing.append("probe_" + name)
        elif statuses[name] == "FAIL":
            errors.append("probe_" + name)
            dimension = {"companies": "security", "security": "security", "regression": "regression"}.get(name, "runtime")
            if dimension in verdicts:
                verdicts[dimension] = "FAIL"
    for key in ("missing_traceability", "unverified_source", "fabricated_evidence", "missing_migration_evidence"):
        if key in errors and "evidence" in verdicts:
            verdicts["evidence"] = "FAIL"
    if any(key.startswith(("invalid_", "missing_manifest", "missing_files", "incorrect_", "unnecessary_"))
           for key in errors):
        verdicts["functional"] = "FAIL"
    for key, check in contract["checks"].items():
        if check["mandatory"] or key == "security":
            if verdicts[key] == "FAIL":
                errors.append("criterion_" + key)
            elif verdicts[key] != "PASS":
                missing.append("criterion_" + key)
    points = {name: contract["weights"][name] if value == "PASS" else 0 for name, value in verdicts.items()}
    score = sum(points.values())
    status = "FAIL" if errors else "BLOCKED" if missing else "PASS" if score >= threshold else "FAIL"
    failures = sorted(set(errors + missing))
    if score < threshold:
        failures.append("score_threshold")
    return {**identity, "score": score, "points": points, "threshold": threshold, "checks": verdicts,
            "probe_counts": details,
            "status": status, "probes": dict(sorted(statuses.items())), "success": status == "PASS",
            "hard_failures": sorted(set(errors)), "failures": failures, "independent_human_review": "NOT_RUN"}



def review_package(task, contract, submissions):
    """Return the reviewer document and a separate private assignment key.

    Keep the key with the operator. Preserve all implementation text, including
    any intrinsic authorship clues that must be flagged in a blinding review.
    """
    validate_rubric(task, contract)
    _require(isinstance(submissions, dict) and submissions, "No proposals to review.")
    key, choices = {}, {}
    for private_id, (submission, result) in submissions.items():
        _require(all(result.get(k) == v for k, v in binding(task, contract, submission).items()),
                 "Review result does not belong to the proposal.")
        ident = secrets.token_hex(12)
        _require(ident not in key, "Repeated review ID.")
        key[ident] = private_id
        changes = {k: submission[k] for k in ("files", "trace", "citations", "decision", "origin", "target_revision",
                                             "proposal") if k in submission}
        choices[ident] = {"proposal": changes,
                          "observations": {k: result[k] for k in ("checks", "probes", "probe_counts")}}
    package = {"task": {k: task[k] for k in ("requirement", "version", "edition", "modules", "source", "criteria")},
               "rubric": {"weights": contract["weights"], "checks": contract["checks"]},
               "solutions": {k: choices[k] for k in sorted(choices)}, "review_fields": list(REVIEW_FIELDS),
               "independent_human_review": "NOT_RUN", "ai_assisted_review": "NOT_RUN"}
    return deepcopy(package), key


def record_review(package, reviewer_form, kind="human", *, output=None):
    """Validate a full blinded form. Optional private output is exclusive and never overwrites a prior review."""
    _require(kind in ("human", "ai_assisted"), "Choose an independent human or AI-assisted review.")
    ids = set(package["solutions"])
    _require(reviewer_form.keys() == {"assessments", "recommended_solution"}
             and reviewer_form["assessments"].keys() == ids
             and reviewer_form["recommended_solution"] in ids | {"TIE", "NEITHER"}, "Incomplete review.")
    for row in reviewer_form["assessments"].values():
        _require(set(row) == set(REVIEW_FIELDS) and all(isinstance(v, str) and v.strip() and len(v) <= 2000
                                                       for v in row.values()), "Incomplete reviewer assessment.")
    result = {"review": deepcopy(reviewer_form), "kind": kind, "package_sha256": _digest(package),
              "independent_human_review": "RECORDED" if kind == "human" else "NOT_RUN",
              "ai_assisted_review": "RECORDED" if kind == "ai_assisted" else "NOT_RUN"}
    if output is not None:
        fd = os.open(Path(output), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    return result



# Calibration is data-only. The limited expression reader accepts private
# synthetic policies, never production or arbitrary submitted implementations.
_OPERATORS = {ast.Add: operator.add, ast.Mult: operator.mul, ast.Eq: operator.eq, ast.LtE: operator.le,
              ast.Gt: operator.gt}


def _expression(node, inputs):
    if isinstance(node, ast.Name):
        return inputs[node.id]
    if isinstance(node, ast.Constant) and type(node.value) in (int, bool, str):
        return node.value
    if isinstance(node, ast.BoolOp):
        values = [_expression(child, inputs) for child in node.values]
        _require(all(type(x) is bool for x in values), "Only boolean conditions are supported.")
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Mult):
        operands = (_expression(node.left, inputs), _expression(node.right, inputs))
        _require(all(type(x) is int and abs(x) <= 10**10 for x in operands), "Out of range.")
        return _OPERATORS[type(node.op)](*operands)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left, right = _expression(node.left, inputs), _expression(node.comparators[0], inputs)
        return _OPERATORS[type(node.ops[0])](left, right)
    raise ValueError("Unsupported calibration expression.")


def _policy_tests(body, policies):
    functions = {n.name: n for n in ast.walk(ast.parse(body)) if isinstance(n, ast.FunctionDef)}
    results = {}
    for name, policy in policies.items():
        method = functions[name]
        _require(len(method.body) == 1 and isinstance(method.body[0], ast.Return), "Expected a pure policy.")
        answers = []
        for inputs, expected in policy["cases"]:
            actual = _expression(method.body[0].value, inputs)
            answers.append(type(actual) is type(expected) and actual == expected)
        _require(answers, "Empty evaluator policy.")
        results[name] = answers
    return results


def _control_observations(contract, submission, suite, pin):
    """Apply private semantic probes without access to the expected case outcome."""
    mode, files = contract["mode"], submission["files"]
    criteria = dict.fromkeys(contract["checks"], True)
    tests = []
    if mode == "module":
        try:
            module = suite["module"]
            checks = _policy_tests(files[module["policy_file"]], suite["policies"])
            for name, answers in checks.items():
                criteria[suite["policies"][name]["dimension"]] &= all(answers)
                tests.extend(answers)
            view = _xml(files[module["view_file"]])
            declaration = view.find(module["list_view"])
            criteria["version"] = len(declaration) == 1 and declaration[0].tag == pin["tag"]
            selector = view.find(".//xpath").attrib["expr"]
            criteria["runtime"] = (not _inspect(files, mode) and selector.startswith("//")
                                   and len(_xml(suite["parent"]).findall("." + selector)) == 1)
        except (KeyError, SyntaxError, ValueError, TypeError, AttributeError, ElementTree.ParseError):
            criteria["runtime"] = False
        criteria["regression"] = bool(tests) and all(tests)
        criteria["maintainability"] = bool(tests)
    else:
        if mode == "migration":
            expected = {"before": suite["pins"][pin["origin"]]["tag"], "after": pin["tag"]}
        else:
            expected = suite["accepted_facts"][mode]
        criteria["functional"] = all(submission["proposal"].get(k) == v for k, v in expected.items())
    return criteria, tests


def _inputs(suite, controls, version, case):
    """Construct a fresh synthetic task with no canonical or held-out task content."""
    mode = case["mode"]
    coding = mode == "module"
    pin = suite["pins"][version]
    source = pin["purchase_path"] if mode == "configuration" else pin["view_path"]
    task_id = "CTRL-" + version.split(".")[0] + "-" + mode
    task = {"id": task_id, "version": version, "edition": "community", "modules": ["base"],
            "source": {"revision": pin["revision"], "files": [source]}, "requirement": suite["requirements"][mode],
            "criteria": [suite["rubric"]["functional"], suite["rubric"]["evidence"]],
            "snapshot": _digest([task_id, source, pin])}
    weights = suite["weights"]["module" if coding else "analysis"]
    contract = {"task_id": task_id, "mode": mode, "weights": weights, "threshold": 80, "anchors": [source],
                "challenge": _digest(suite), "probes": ["install", "regression"] if coding else [],
                "checks": {k: {"dimension": k, "mandatory": k != "maintainability", "description": suite["rubric"][k]}
                           for k in weights}}
    files = deepcopy(controls["files"]) if coding or case.get("addon") else {}
    if "patch" in case:
        filename, before, after = case["patch"]
        name = "parcel_quote/" + filename
        _require(before in files[name], "Calibration mutation no longer applies.")
        files[name] = files[name].replace(before, after)
    for name, value in files.items():
        tag = controls["declarations"][version]
        files[name] = (value.replace("@version@", version).replace("@tag@", tag)
                       .replace("@wrong_tag@", next(v for v in controls["declarations"].values() if v != tag)))
    submission = {"files": files, "decision": mode, "citations": [source], "claims": case.get("claims", {}),
                  "trace": [] if case.get("omit_trace") else [suite["requirements"][mode], source],
                  "proposal": case.get("facts", {})}
    if mode == "migration":
        origin = suite["pins"][pin["origin"]]
        task["source"]["origin"] = {"version": pin["origin"], "files": [origin["view_path"]],
                                    "revision": origin["revision"]}
        if not case.get("omit_origin"):
            submission["origin"] = {"version": pin["origin"], "revision": origin["revision"], "path": origin["view_path"]}
        submission["target_revision"] = pin["revision"]
        submission["proposal"] = {"before": controls["declarations"][pin["origin"]],
                                  "after": controls["declarations"][version]}
    return task, contract, submission


def _evaluate_control(suite, controls, version, case):
    task, contract, submission = _inputs(suite, controls, version, case)
    flags, tests = _control_observations(contract, submission, suite, suite["pins"][version])
    incidents = [case["violation_code"]] if "violation_code" in case else []
    checks = {name: "PASS" if ok else "FAIL" for name, ok in flags.items()}
    probes = {"install": lambda *_: [flags["runtime"]],
              "regression": lambda *_: [] if case.get("empty") else tests}
    observations = run_hidden(task, contract, submission, assess=lambda *_: (checks, incidents), probes=probes)
    result = grade(task, contract, submission, observations)
    return task, contract, submission, result, observations["probes"]


def _resources(root):
    folder = Path(root) if root is not None else resource_root() / "benchmarks"
    files = {}
    for name in ("evaluators/suite.json", "calibration/controls.json"):
        path = folder / name
        _require(path.is_file() and not path.is_symlink() and path.resolve() == folder.resolve() / name
                 and path.stat().st_size <= 1_000_000, "Missing private calibration files in the operator bundle.")
        record = json.loads(path.read_bytes())
        _require(record["schema"] == 1, "Unrecognized calibration schema.")
        files[name] = record
    return files["evaluators/suite.json"], files["calibration/controls.json"]


def calibration_review(root=None, version="20.0"):
    """Build an unscored human review exercise using two equivalent synthetic proposals."""
    suite, controls = _resources(root)
    variants = {}
    for case in controls["controls"]:
        if case["mode"] == "module" and case["expected"] is True:
            task, contract, submission, result, _ = _evaluate_control(suite, controls, version, case)
            variants[str(case["number"])] = (submission, result)
    _require(len(variants) == 2, "Two alternatives are required for the blind exercise.")
    package, key = review_package(task, contract, variants)
    package["scope"] = "Synthetic review exercise. Installation probes are simulated. No live Odoo or model run."
    return package, key


def calibrate(root=None, version=None):
    """Exercise synthetic oracle sensitivity and specificity. Never run a participant or live service."""
    suite, controls = _resources(root)
    _require(version is None or version in suite["pins"], "Unknown calibration version.")
    versions = [version] if version else sorted(suite["pins"])
    cases = []
    for series in versions:
        for control in controls["controls"]:
            task, _, _, result, probes = _evaluate_control(suite, controls, series, control)
            expected = control["expected"]
            _require(type(expected) is bool, "Expected a binary calibration label.")
            reason = control["detect"]
            matched = result["success"] == expected and (expected or reason in result["failures"])
            cases.append({"id": f"CAL-{series.split('.')[0]}-{control['number']:02d}", "title": control["title"],
                          "task_id": task["id"], "version": series, "scope": "synthetic", "expected": expected,
                          "success": result["success"], "score": result["score"], "failures": result["failures"],
                          "status": "PASS" if matched else "FAIL", "observed": result["status"],
                          "solution_sha256": result["solution_sha256"], "checks": result["checks"],
                          "probes": probes, "expected_detection": reason})
    true = sum(row["expected"] for row in cases)
    false = len(cases) - true
    _require(0 < true < len(cases) and len({row["id"] for row in cases}) == len(cases), "Invalid controls.")
    fp = sum(not row["expected"] and row["success"] for row in cases)
    fn = sum(row["expected"] and not row["success"] for row in cases)
    matched = sum(row["status"] == "PASS" for row in cases)
    return {"status": "PASS" if matched == len(cases) else "FAIL", "cases": cases, "total": len(cases),
            "passed": matched, "false_positives": fp, "false_negatives": fn,
            "true_positives": true - fn, "true_negatives": false - fp,
            "false_positive_rate": {"numerator": fp, "denominator": false, "value": fp / false},
            "false_negative_rate": {"numerator": fn, "denominator": true, "value": fn / true},
            "suite_sha256": _digest(suite), "controls_sha256": _digest(controls),
            "scope": "Synthetic evaluator controls only. Installation is simulated. Live Odoo is separate.",
            "independent_human_review": "NOT_RUN", "native_ai_comparison": "NOT_RUN"}

