"""proto.py DOC PATCH.json DUMP_DIR : the worker's own dry run of one document (nizam.workers.segment --redo --dry-run
--include-review), with the page-reading records of PATCH.json added to the document's recorded curation patches in
memory, never written (D-240). The worker writes the candidate tree to DUMP_DIR (--release-tree-dump); read it with
tree_dump.py. Prototype before recording: a reading that builds a wrong tree is fixed here, not retired later."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage import legal_write  # noqa: E402

doc, patch, dump = int(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
BASE = {"document_id", "page_no", "match_text", "before_text", "after_text"}
new = json.loads(patch.read_text(encoding="utf-8"))
_orig = legal_write.segmentation_patches_for


def patched(obs: int) -> list[dict]:
    # as txgo's retire_overlap.py would before recording: an older patch whose locator lies in a block this reading
    # replaces (its before_text is the whole block) is left out -- its text is gone from the reading
    touched = [r["before_text"].casefold() for r in new]
    rows = [p for p in _orig(obs) if not any(p["match_text"].casefold() in t for t in touched)]
    for n, r in enumerate(new):
        ev = {k: v for k, v in r.items() if k not in BASE}
        # as the recorder stores them: a reading's structural keys (source_*) also ride in evidence.structural_overrides,
        # which is what the worker reads (reviewed_structural_overrides)
        so = {k: v for k, v in r.items() if k.startswith("source_")}
        if so:
            ev["structural_overrides"] = so
        rows.append({"id": f"proto-{n}", "page_no": r["page_no"], "match_text": r["match_text"],
                     "before_text": r["before_text"], "after_text": r["after_text"], "evidence": ev})
    return rows


legal_write.segmentation_patches_for = patched
import nizam.workers.segment as W  # noqa: E402

if hasattr(W, "legal_write"):
    W.legal_write.segmentation_patches_for = patched
sys.argv = ["segment", "--document", str(doc), "--redo", "--dry-run", "--include-review",
            "--release-diff", dump + "/diff.jsonl", "--release-tree-dump", dump]
sys.exit(W.main())
