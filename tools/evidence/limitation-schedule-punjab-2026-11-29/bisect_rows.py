"""bisect_rows.py -- the first reviewed row the segmenter refuses: builds with the first N rows (and the containers
and set-asides) and halves N until the failure is pinned (a reading aid; nothing written)"""
import sys

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon/tools/evidence/limitation-schedule-punjab-2026-11-29")
import build_readings as B  # noqa: E402
from nizam.storage import legal_write  # noqa: E402
from nizam.workers.segment import build, reviewed_structural_overrides  # noqa: E402

ov, rows, _p = B.overrides(B.load_blocks())
_d, sha, obs, source_id, title, year, _t, url = next(
    t for t in legal_write.documents_needing_segmentation(redo=True, include_review=True) if t[0] == B.DOC)
blocks = legal_write.blocks_for(B.DOC)
patches = legal_write.segmentation_patches_for(obs)
res = legal_write.structural_resolutions_for(B.DOC)
base = reviewed_structural_overrides(res, patches) or {}
specs = ov["source_reviewed_grid_rows"]


def err(n: int):
    o = dict(base)
    for k, v in ov.items():
        o[k] = list(o.get(k) or []) + list(v)
    o["source_reviewed_grid_rows"] = specs[:n]
    # containers whose rows are not given cannot be reached: keep those above the last row only
    last = specs[n - 1]["source_block_id"] if n else None
    order = {b["id"]: i for i, b in enumerate(blocks)} if isinstance(blocks[0], dict) else {}
    if last and order:
        o["source_reviewed_containers"] = [c for c in ov["source_reviewed_containers"]
                                           if order.get(c["source_block_id"], 0) <= order.get(last, 0)]
    try:
        build(B.DOC, sha, obs, source_id, title, year, url, blocks, legal_write.observed_on(obs), patches,
              toc_dispositions=legal_write.toc_dispositions_for(obs), structural_resolutions=res, structural_overrides=o)
        return None
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__}: {e}"


lo, hi = 0, len(specs)
print("all:", err(hi))
while hi - lo > 1:
    mid = (lo + hi) // 2
    e = err(mid)
    print(mid, specs[mid - 1]["label"], (e or "ok")[:140])
    if e and "never reached" not in e:
        hi = mid
    else:
        lo = mid
print("first refused row:", specs[hi - 1]["label"], specs[hi - 1])
