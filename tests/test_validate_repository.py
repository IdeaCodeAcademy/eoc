"""Offline tests for the Phase 0 scaffold validator."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.validate_repository import (
    CONFIG_FILE,
    PYPROJECT_FILE,
    REQUIRED_FILES,
    SCHEMA_FILE,
    validate,
)

CHECKOUT = Path(__file__).resolve().parent.parent
VALIDATOR = CHECKOUT / "scripts/validate_repository.py"


class RepositoryValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "checkout"

        for name in REQUIRED_FILES:
            self.write(name, "# Fixture\n\nThis directory has a documented purpose.\n")
        for name in (CONFIG_FILE, SCHEMA_FILE, PYPROJECT_FILE):
            self.write(name, (CHECKOUT / name).read_text(encoding="utf-8"))

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def config(self) -> dict:
        return json.loads((self.root / CONFIG_FILE).read_text(encoding="utf-8"))

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(VALIDATOR), "--root", str(self.root), *args],
            cwd=self.root.parent,
            check=False,
            capture_output=True,
            text=True,
        )

    def test_complete_repository_passes_without_reading_unrelated_files(self) -> None:
        (self.root / "EOC-Instructions.txt").write_bytes(b"\xff\xff")
        self.write("EOC-Prompts.md", "[Ignored](missing-file.md)")
        self.assertEqual(validate(self.root), [])
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "EOC Phase 0 repository validation passed.\n")
        self.assertEqual(result.stderr, "")

    def test_invalid_config_reports_precise_keys(self) -> None:
        config = self.config()
        config["schema_version"] = True
        config["target"]["series"] = "19.0"
        config["policy"]["runtime_integrations"] = True
        del config["target"]["deployment"]
        config["target"]["api_key"] = "test value"
        self.write(CONFIG_FILE, json.dumps(config))
        self.assertEqual(
            validate(self.root),
            [
                "eoc.yaml.policy.runtime_integrations: expected false",
                "eoc.yaml.schema_version: expected integer",
                "eoc.yaml.target.api_key: unexpected key",
                "eoc.yaml.target.deployment: required key is missing",
                'eoc.yaml.target.series: expected "20.0"',
            ],
        )

    def test_duplicate_config_keys_and_bad_toml_are_reported(self) -> None:
        self.write(CONFIG_FILE, '{"schema_version": 1, "schema_version": 2}')
        self.write(PYPROJECT_FILE, "[project\n")
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate key 'schema_version'", result.stderr)
        self.assertIn("pyproject.toml: invalid TOML", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_unsupported_schema_keyword_fails_explicitly(self) -> None:
        schema_path = self.root / SCHEMA_FILE
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        schema["properties"]["target"]["properties"]["series"]["pattern"] = "20"
        self.write(SCHEMA_FILE, json.dumps(schema))
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported keywords pattern", result.stderr)

    def test_schema_that_omits_paths_cannot_crash_cli(self) -> None:
        schema = {"type": "object", "properties": {}, "required": [], "additionalProperties": True}
        self.write(SCHEMA_FILE, json.dumps(schema))
        self.write(CONFIG_FILE, "{}")
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stderr, "error: eoc.yaml.paths: expected an object of documentation paths\n",
        )

    def test_missing_scaffold_is_deterministic_and_nonzero(self) -> None:
        (self.root / "adapters/chatgpt/instructions.txt").unlink()
        (self.root / "adapters/codex/README.md").unlink()
        (self.root / "adapters/codex").rmdir()
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(
            result.stderr.splitlines(),
            [
                "error: adapters/chatgpt/instructions.txt: missing required file",
                "error: adapters/codex/README.md: missing required file",
                "error: adapters/codex: missing required directory",
            ],
        )
        self.assertEqual(self.run_cli().stderr, result.stderr)
        failure = self.run_cli("--invalid-flag")
        self.assertEqual(failure.returncode, 2)
        self.assertIn("unrecognized arguments", failure.stderr)

    def test_heading_only_readme_and_invalid_utf8_are_reported(self) -> None:
        self.write("memory/README.md", "# Memory\n\nTODO\n")
        (self.root / "rules/README.md").write_bytes(b"\xff")
        self.assertEqual(
            validate(self.root),
            [
                "memory/README.md: explain this directory's purpose in the README",
                "rules/README.md: file must be valid UTF-8",
            ],
        )

    def test_documentation_paths_are_contained_and_required(self) -> None:
        outside = self.root.parent / "private-reference.md"
        outside.write_text("Private test marker", encoding="utf-8")
        (self.root / "docs/private-alias.md").symlink_to(outside)

        config = self.config()
        config["paths"]["architecture"] = "../private-reference.md"
        config["paths"]["source_discovery"] = "docs/private-alias.md"
        config["paths"]["phase_acceptance"] = "docs/missing.md"
        self.write(CONFIG_FILE, json.dumps(config))
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("paths.architecture: path escapes the repository", result.stderr)
        self.assertIn("paths.source_discovery: path escapes the repository", result.stderr)
        self.assertIn("paths.phase_acceptance: expected an existing Markdown file", result.stderr)
        self.assertNotIn("private-reference", result.stderr)
        self.assertNotIn("Private test marker", result.stderr)

    def test_links_check_missing_local_targets_and_ignore_examples(self) -> None:
        self.write(
            "docs/README.md",
            "# Docs\n"
            "[Architecture](architecture.md#heading)\n"
            "[Root](../README.md)\n"
            "[External](https://example.com/no-network)\n"
            "[Fragment](#docs)\n"
            "[Missing](missing.md)\n"
            "[reference]: reference-missing.md\n"
            "`[Inline Code](ignored.md)`\n"
            "```md\n"
            "[Example](ignored.md)\n"
            "```\n"
            "    [Indented example](ignored.md)\n",
        )
        self.assertEqual(
            validate(self.root),
            [
                "docs/README.md:6: missing local link destination 'missing.md'",
                "docs/README.md:7: missing local link destination 'reference-missing.md'",
            ],
        )

    def test_links_cannot_follow_external_symlinks_or_encoded_traversal(self) -> None:
        outside = self.root.parent / "outside.md"
        outside.write_text("Private test marker", encoding="utf-8")
        (self.root / "docs/pointer.md").symlink_to(outside)
        self.write(
            "docs/README.md",
            "# Docs\n"
            "[Alias](pointer.md)\n"
            "[Outside](%2e%2e/%2e%2e/outside.md)\n",
        )
        self.assertEqual(
            validate(self.root),
            [
                "docs/README.md:2: path escapes the repository",
                "docs/README.md:3: path escapes the repository",
            ],
        )


if __name__ == "__main__":
    unittest.main()
