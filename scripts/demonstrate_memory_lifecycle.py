"""Replay a synthetic transfer, conflict and revalidation without reading a user project."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.memory_portable import (
    export_bundle,
    import_bundle,
    read_package,
    render_bundle,
)
from eoc.memory_search import search
from eoc.memory_store import MemoryStore


def demonstrate():
    with TemporaryDirectory() as directory:
        stores = []
        for label in ("origin", "receiver"):
            project = Path(directory) / label
            project.mkdir()
            (project / "evidence.md").write_text("Synthetic requirement revision one")
            stores.append(MemoryStore(project))
        source, target = stores
        lesson = json.loads((ROOT / "templates/memory-lesson.yaml").read_text())
        lesson["evidence"] = [{"path": "evidence.md"}]

        def vote(identifier, *actions, **kwargs):
            for action in actions:
                source.transition(identifier, action, actor="fixture-reviewer",
                                  reason="Disposable example only", **kwargs)
            return source.get(identifier)["status"]

        def hits():
            return len(search(source, "purchase approval", version="20.0", edition="community")["selected"])

        original = source.add(lesson, origin="fixture")["id"]
        steps = ["CANDIDATE", *(vote(original, action) for action in ("review", "approve", "activate"))]
        package = export_bundle(source, [original])
        parsed = read_package(render_bundle(package))
        preview = import_bundle(target, parsed, allow_transfer=True, dry_run=True)
        transfer = {"round_trip": parsed == package, "dry_run": preview["entries"],
                    "dry_run_created_database": target.exists,
                    "created": import_bundle(target, parsed, allow_transfer=True)["created"],
                    "duplicates_on_repeat": import_bundle(target, parsed, allow_transfer=True)["duplicates"],
                    "receiver": target.stats()["counts"]}
        alternate = {**lesson, "resolution": "A competing fictional policy omits the equality test."}
        other = source.add(alternate, origin="fixture")["id"]
        vote(other, "review", "approve", "activate")
        conflict = {"observed": source.stats()["counts"], "relation": source.related(original)[0]["reason"],
                    "selected": hits(), "superseded": vote(other, "supersede", replacement=original),
                    "after_decision": vote(original, "activate"), "after_review_selected": hits()}
        (source.project / "evidence.md").write_text("Synthetic updated requirement and recheck")
        stale = {"observed": source.get(original)["freshness"], "selected": hits(),
                 "changed": len(source.refresh()), "revalidate": vote(original, "revalidate"),
                 "pending_selected": hits(), "reviewed": vote(original, "approve", "activate"),
                 "selected_after_review": hits()}
        return {"fixture": "Isolated lifecycle rehearsal. No user approval asserted.",
                "steps": steps, "transfer": transfer, "conflict": conflict, "stale": stale,
                "integrity": [store.validate()["status"] for store in stores]}


if __name__ == "__main__":
    print(json.dumps(demonstrate(), indent=2))
