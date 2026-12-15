"""Review boundaries and source-free regression tests for the six incident fixtures."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from scripts.demonstrate_phase_8 import (
    CASES,
    PIN,
    QUERY,
    SAMPLES,
    TARGET,
    incidents,
    quality_controls,
)


class IncidentTests(unittest.TestCase):
    def test_candidates_and_retrieval(self):
        with TemporaryDirectory() as tmp:
            results = incidents(Path(tmp))
            self.assertEqual(len(results), 6)
            self.assertEqual([item["sample"] for item in results], list(CASES))
            for result in results:
                sample = json.loads((SAMPLES / (result["sample"] + ".json")).read_text(encoding="utf-8"))
                self.assertEqual(result["captured"], "CANDIDATE")
                self.assertEqual(sample["title"], result["fixture_match"])
                self.assertTrue(all(sample[key] for key in ("problem", "root_cause", "resolution", "limitations",
                                                          "evidence", "knowledge", "rules", "agents", "skills")))
            store = MemoryStore(Path(tmp), revision=PIN)
            self.assertFalse(search(store, QUERY, version="19.0", edition="community")["selected"])
            self.assertFalse(search(store, QUERY, version="20.0", edition="enterprise")["selected"])
            drifted = MemoryStore(Path(tmp), revision="f" * 40)
            self.assertFalse(search(drifted, QUERY, **TARGET)["selected"])

    def test_fixture_review_refuses_existing_store(self):
        with TemporaryDirectory() as tmp:
            project = Path(tmp)
            store = MemoryStore(project, revision=PIN)
            sample = json.loads((SAMPLES / "01-access.json").read_text(encoding="utf-8"))
            draft = store.add(sample)
            with self.assertRaisesRegex(ValueError, "existing memory store"):
                incidents(project)
            self.assertIsNone(store.get(draft["id"])["approval"])
            self.assertEqual(len(store.list()), 1)

    def test_legacy_filename_detected_even_with_current_header(self):
        result = quality_controls()
        self.assertEqual(result["legacy"]["status"], "FAIL")
        self.assertEqual(result["legacy"]["collected"], [
            {"type": "review_finding", "title": "Review QG-07 access-filename", "status": "CANDIDATE"},
        ])
        self.assertEqual(result["current"]["status"], "PASS")
        self.assertEqual(result["current"]["company_restriction_static"], "PASS")
