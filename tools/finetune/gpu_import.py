"""gpu_import.py : training questions retrieved on the GPU profile without a live GPU host (D-236).

The writer serves on the GPU host, whose retrieval is Qwen3-Embedding-8B question vectors and the 8B reranker in 4-bit
(NF4, D-232) with the `gpu-nf4` gate calibration. On the CPU profile the gate refused 383 of rewrite1's 594 situations.
This runs the GPU path in batch, as its evaluation figures were measured (evals/precomputed_encoder.py,
precomputed_reranker.py, gate_features.py), in four steps:

  1. gpu_import.py questions REWRITE_DIR RESULTS_JSON OUT [--only-abstained IMPORT_DIR]
       the situations of the rewrites that pass rewrite_import.check (all, or only those IMPORT_DIR abstained on)
       -> OUT/items.jsonl (local) and OUT/q-kaggle/{questions.json, dev.json} (a private Kaggle dataset: texts only)
  2. Kaggle: kg.sh q8push NAME DATASET (tools/kaggle/query8b_kernel.py, KG_REV = the GPU space's revision)
       -> embedfetch NAME; copy out/q.npy, out/dev_q.npy into OUT/q/
  3. gpu_import.py pairs OUT
       checks the space (the dev questions re-encoded match the reference bundle, cosine >= 0.99), then builds each
       question's GPU slate with the vectors replayed (candidates(windows=SLATE_WINDOWS["gpu"]), the slate ranked()
       builds) and writes every (question, passage) pair, cut as rerank() cuts it (RERANK_INPUT["gpu"])
       -> OUT/rr-kaggle/pairs.jsonl (a private Kaggle dataset: question and statute text only)
  4. Kaggle: KG_QUANT=nf4 kg.sh rrpush NAME DATASET qwen3-8b -> scores; then
     rewrite_import.py REWRITE_DIR RESULTS_JSON IMPORT_DIR --gpu OUT --rerank-scores SCORES.npy --as-of DATE
       the real retrieve() with both replayed: the gate, assembly and packet exactly as the GPU host builds them.

The as-of date is fixed in step 1 (OUT/config.json) and used by every later step, so a slate is built once.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

DATA = Path("/mnt/e/nizam-data")
REFERENCE = DATA / "models/encoder-gpu"                  # the GPU space's own bundle (encoder.json, reference vectors)
DEV_CHECK = DATA / "embed/ds-q8-sets510/dev.json"        # 16 dev questions, text only: the space check
GPU_REV = "1d8ad4ca9b3dd8059ad90a75d4983776a23d44af"


def juris(place: str) -> tuple:
    return ("fed",) if place == "fed" else (place, "fed")


def gpu_reranker_info():
    """the served GPU reranker as its scores are made on Kaggle with KG_QUANT=nf4 (D-232): its precision keys the
    gate's calibration (`…@nf4`), so the replay is gated exactly as the GPU host is"""
    from gate_features import GPU_RERANKER
    from dataclasses import replace
    return replace(GPU_RERANKER, precision="nf4")


def encoder_for(out: Path):
    from precomputed_encoder import PrecomputedEncoder
    q = out / "q"
    shutil.copy(REFERENCE / "encoder.json", q / "encoder.json")
    return PrecomputedEncoder.from_bundle(q, "q.npy", "questions.json")


def cmd_questions(a) -> int:
    from tools.finetune.rewrite_import import check
    seeds = {json.loads(x)["request_id"]: json.loads(x) for x in open(a.rewrite_dir / "seeds.jsonl", encoding="utf-8")}
    only = None
    if a.only_abstained:
        only = {json.loads(x)["seed_request"] for x in open(a.only_abstained / "abstained.jsonl", encoding="utf-8")
                if json.loads(x).get("code") == "INSUFFICIENT_EVIDENCE"}
    kept = ({json.loads(x)["seed_request"] for x in open(a.only_kept / "questions.jsonl", encoding="utf-8")}
            if a.only_kept else None)
    items = []
    for r in json.loads(a.results.read_text(encoding="utf-8")).get("replies", []):
        rid = r["request_id"]
        if rid not in seeds or (only is not None and rid not in only) or (kept is not None and rid not in kept):
            continue
        try:
            reply = json.loads(r.get("text") or "")
        except ValueError:
            continue
        if check(reply):
            continue
        # as retrieve() reads it (query.parse collapses whitespace): the text the vector is made from and replayed by
        items.append(dict(request_id=rid, question=" ".join(reply["situation_en"].split()), place=seeds[rid]["place"]))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "config.json").write_text(json.dumps(dict(as_of=a.as_of or date.today().isoformat(),
                                                       rewrite_dir=str(a.rewrite_dir), results=str(a.results))))
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    (k / "questions.json").write_text(json.dumps([it["question"] for it in items], ensure_ascii=False),
                                      encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    print(json.dumps(dict(questions=len(items), as_of=json.loads((a.out / "config.json").read_text())["as_of"],
                          kaggle=str(k))))
    return 0


def cmd_template(a) -> int:
    """the same first step for questions that are not rewrites (v1's templates, lw1's law words): SRC/questions.jsonl
    -> OUT/items.jsonl {qid, question, place} and OUT/q-kaggle/questions.json. Every question is listed as asked AND,
    where the alias and lay tables glossed it, with its gloss (the D-238 text NIZAM_DENSE_GLOSS=on encodes), so one
    Kaggle encoding serves whichever configuration the test settles."""
    import os
    from nizam.retrieval.candidates import dense_text
    from nizam.retrieval.query import parse
    qs = [json.loads(x) for x in open(a.src / "questions.jsonl", encoding="utf-8")]
    items, texts = [], []
    seen = set()
    old = os.environ.get("NIZAM_DENSE_GLOSS")
    for q in qs:
        text = " ".join(q["question"].split())
        items.append(dict(qid=q["qid"], question=text, place=q["jurisdiction"]))
        spec = parse(text)
        os.environ["NIZAM_DENSE_GLOSS"] = "on"
        both = [text, dense_text(spec)]
        for t in both:
            if t not in seen:
                seen.add(t)
                texts.append(t)
    if old is None:
        os.environ.pop("NIZAM_DENSE_GLOSS", None)
    else:
        os.environ["NIZAM_DENSE_GLOSS"] = old
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "config.json").write_text(json.dumps(dict(as_of=a.as_of or date.today().isoformat(), src=str(a.src))))
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    (k / "questions.json").write_text(json.dumps(texts, ensure_ascii=False), encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    print(json.dumps(dict(questions=len(items), texts_to_encode=len(texts), glossed=len(texts) - len(items),
                          kaggle=str(k))))
    return 0


def space_check(out: Path) -> float:
    """the lowest cosine between a dev question re-encoded in this run and its reference vector: the proof that the
    new vectors are in the corpus's GPU space (D-169: >= 0.99)"""
    import numpy as np
    ref_q = json.loads((REFERENCE / "reference_questions.json").read_text(encoding="utf-8"))
    ref_v = np.load(REFERENCE / "reference_q.npy")
    by = {" ".join(q.split()): v for q, v in zip(ref_q, ref_v)}
    dev = [d["q"] for d in json.loads((out / "q-kaggle" / "dev.json").read_text(encoding="utf-8"))]
    got = np.load(out / "q" / "dev_q.npy")
    cos = []
    for q, v in zip(dev, got):
        r = by.get(" ".join(q.split()))
        if r is not None:
            cos.append(float(v @ r / (np.linalg.norm(v) * np.linalg.norm(r))))
    if not cos:
        raise SystemExit("no dev question of the check set is in the reference bundle")
    return min(cos)


def cmd_pairs(a) -> int:
    import nizam.retrieval.rerank as RR
    from nizam.retrieval.candidates import candidates
    from nizam.retrieval.query import parse
    from nizam.storage import unit_search
    from nizam.storage.lexical import Filters
    worst = space_check(a.out)
    if worst < 0.99:
        raise SystemExit(f"space check failed: a dev question's cosine to its reference is {worst:.4f} (< 0.99)")
    cfg = json.loads((a.out / "config.json").read_text(encoding="utf-8"))
    as_of = date.fromisoformat(cfg["as_of"])
    enc = encoder_for(a.out)
    chars, depth = RR.RERANK_INPUT["gpu"]
    rows, seen, degraded = [], set(), 0
    items = [json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")]
    for i, it in enumerate(items, 1):
        q = it["question"]
        spec = parse(q)
        r = candidates(spec, Filters(as_of=as_of, jurisdictions=juris(it["place"])), 50, encoder=enc,
                       windows=RR.SLATE_WINDOWS["gpu"])
        if r.degraded or r.trace.get("dense_generation") != 2:
            degraded += 1                         # never scored as the GPU path; the import will refuse it too
            continue
        head = r.candidates[:depth]
        with unit_search.session(r.filters) as s:
            texts = s.unit_passages([(c.unit_id, c.version_id) for c in head], max_chars=chars)
        for c in head:
            key = (" ".join(q.split()), texts[c.unit_id])
            if key not in seen:
                seen.add(key)
                rows.append(dict(pid=len(rows), q=q, p=texts[c.unit_id]))
        if i % 50 == 0:
            print(f"{i}/{len(items)} questions, {len(rows)} pairs", flush=True)
    k = a.out / "rr-kaggle"
    k.mkdir(exist_ok=True)
    with open(k / "pairs.jsonl", "w", encoding="utf-8") as f:
        for r_ in rows:
            f.write(json.dumps(r_, ensure_ascii=False) + "\n")
    print(json.dumps(dict(space_check_min_cosine=round(worst, 4), questions=len(items), degraded=degraded,
                          pairs=len(rows), passage_chars=chars, depth=depth, kaggle=str(k))))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("rewrite_dir", type=Path)
    q.add_argument("results", type=Path)
    q.add_argument("out", type=Path)
    q.add_argument("--only-abstained", type=Path)
    q.add_argument("--as-of")
    q.add_argument("--only-kept", type=Path, help="only the rewrites a finished import dir kept (its questions.jsonl)")
    t = sub.add_parser("template")
    t.add_argument("src", type=Path)
    t.add_argument("out", type=Path)
    t.add_argument("--as-of")
    p = sub.add_parser("pairs")
    p.add_argument("out", type=Path)
    a = ap.parse_args()
    return {"questions": cmd_questions, "template": cmd_template, "pairs": cmd_pairs}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
