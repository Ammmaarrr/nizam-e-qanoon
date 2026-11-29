"""t2_synthetic.py [--n 300] [--write-calibration] : T2's provisional measurement (D-196), on pairs built from the
corpus, since no lawyer-labelled claim set exists yet (the oracle-context set, docs/05 §12.1, needs people).

Per sampled released provision (English text, a sentence of 12+ words; fixed sample by md5 of the id):
  supported     the sentence as written; the sentence after "The provision states that"
  unsupported   a number changed (when it has one); a negation inserted (shall -> shall not, may -> may not, is -> is
                not); a sentence of an unrelated provision
Split by md5 of the provision id: dev (2/3) calibrates tau_entail as the lowest threshold whose answered precision on
dev is >= 0.95; test (1/3) is scored once with it. Also int8 against fp32 on the first 200 pairs (label agreement,
largest entailment difference).

These pairs are EASIER than a model's paraphrases: copies and one-word edits. The figures prove the model separates
support from the three edit kinds and that int8 keeps fp32's answers. They are not the support precision of real
claims, which is measured on the oracle-context set before G2's exit. The calibration it writes says so.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation import t2  # noqa: E402
from nizam.inference.nli import OnnxNLI  # noqa: E402
from nizam.storage.db import connect  # noqa: E402

NUMWORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twelve", "fourteen",
            "fifteen", "twenty", "thirty", "sixty", "ninety"]


def sample(n: int) -> list[dict]:
    with connect() as c, c.cursor() as cur:
        cur.execute("""
            SELECT p.id::text, i.id::text, v.text_en
              FROM v_release_provision p JOIN v_release_instrument i ON i.id = p.instrument_id
              JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
             WHERE i.duplicate_of IS NULL AND i.text_language = 'en' AND p.kind IN ('section', 'subsection', 'article')
               AND length(v.text_en) BETWEEN 200 AND 1600 AND v.text_en ~ '(shall|may|is|are)\\s'
             ORDER BY md5(p.id::text) LIMIT %s""", (n * 3,))
        rows = cur.fetchall()
    out = []
    for pid, iid, text in rows:
        sents = [s.strip() for s in re.split(r"(?<=[.;])\s+", " ".join(text.split())) if len(s.split()) >= 12]
        if sents:
            out.append(dict(pid=pid, iid=iid, text=text, sentence=sents[0]))
        if len(out) >= n:
            break
    return out


def changed_number(s: str) -> str | None:
    m = re.search(r"\b(\d+)\b", s)
    if m:
        return s[:m.start()] + str(int(m.group(1)) + 3) + s[m.end():]
    for w in NUMWORDS:
        m = re.search(rf"\b{w}\b", s, re.I)
        if m:
            other = NUMWORDS[(NUMWORDS.index(w) + 3) % len(NUMWORDS)]
            return s[:m.start()] + other + s[m.end():]
    return None


def negated(s: str) -> str | None:
    for a, b in ((r"\bshall\b(?! not)", "shall not"), (r"\bmay\b(?! not)", "may not"), (r"\bis\b(?! not)", "is not"),
                 (r"\bare\b(?! not)", "are not")):
        if re.search(a, s):
            return re.sub(a, b, s, count=1)
    return None


def pairs(rows: list[dict]) -> list[dict]:
    rnd = random.Random(7)
    out = []
    for i, r in enumerate(rows):
        split = "test" if int(hashlib.md5(r["pid"].encode()).hexdigest(), 16) % 3 == 0 else "dev"
        add = lambda h, label, kind: out.append(dict(pid=r["pid"], split=split, premise=r["text"], hyp=h,   # noqa
                                                     label=label, kind=kind))
        add(r["sentence"], 1, "copy")
        add("The provision states that " + r["sentence"][0].lower() + r["sentence"][1:], 1, "framed")
        if (x := changed_number(r["sentence"])):
            add(x, 0, "number")
        if (x := negated(r["sentence"])):
            add(x, 0, "negation")
        other = rows[(i + rnd.randrange(1, len(rows))) % len(rows)]
        if other["iid"] != r["iid"]:
            add(other["sentence"], 0, "foreign")
    return out


def score(nli, ps: list[dict]) -> list[float]:
    """max entailment over the premise's windows, as T2 reads it"""
    jobs, spans = [], []
    for p in ps:
        budget = max(64, nli.info.max_tokens - nli.tokens(p["hyp"]) - 8)
        ws = t2.windows(p["premise"], budget, nli.tokens)
        spans.append((len(jobs), len(jobs) + len(ws)))
        jobs += [(w, p["hyp"]) for w in ws]
    probs = nli.probabilities(jobs)
    return [max(q[0] for q in probs[a:z]) for a, z in spans]


def precision_at(ps, scores, tau):
    ans = [p for p, s in zip(ps, scores) if s >= tau]
    return (sum(p["label"] for p in ans) / len(ans) if ans else None,
            sum(1 for p, s in zip(ps, scores) if s >= tau and p["label"]) / max(1, sum(p["label"] for p in ps)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--write-calibration", action="store_true")
    ap.add_argument("--model-file", default="model.onnx", help="the graph to measure (model.onnx is the served one)")
    ap.add_argument("--no-fp32", action="store_true", help="skip the int8-against-fp32 comparison")
    a = ap.parse_args()
    rows = sample(a.n)
    ps = pairs(rows)
    nli = OnnxNLI(model_file=a.model_file)
    t = time.time()
    s = score(nli, ps)
    secs = time.time() - t
    dev = [(p, x) for p, x in zip(ps, s) if p["split"] == "dev"]
    test = [(p, x) for p, x in zip(ps, s) if p["split"] == "test"]
    dps, dss = [p for p, _ in dev], [x for _, x in dev]
    tau = None
    for cand in sorted(set(round(x, 4) for x in dss)):
        prec, _ = precision_at(dps, dss, cand)
        if prec is not None and prec >= 0.95:
            tau = cand
            break
    tps, tss = [p for p, _ in test], [x for _, x in test]
    by_kind = {}
    for k in ("copy", "framed", "number", "negation", "foreign"):
        xs = [x for p, x in zip(tps, tss) if p["kind"] == k]
        by_kind[k] = dict(n=len(xs), passed=sum(1 for x in xs if tau is not None and x >= tau))
    tprec, trec = precision_at(tps, tss, tau) if tau is not None else (None, None)
    out = dict(model=nli.info.key, model_file=a.model_file, pairs=len(ps), provisions=len(rows), dev=len(dev),
               test=len(test), tau_entail=tau, test_precision=tprec, test_support_recall=trec, test_by_kind=by_kind,
               seconds=round(secs, 1), ms_per_pair=round(1000 * secs / len(ps), 1))
    if not a.no_fp32 and a.model_file != "model-fp32.onnx":
        fp = OnnxNLI(model_file="model-fp32.onnx")
        head = ps[:200]
        s8, s32 = s[:200], score(fp, head)
        agree = sum((x >= 0.5) == (y >= 0.5) for x, y in zip(s8, s32)) / len(head)
        out["against_fp32"] = dict(pairs=len(head), label_agreement_at_0_5=round(agree, 4),
                                   max_entail_diff=round(max(abs(x - y) for x, y in zip(s8, s32)), 4))
    print(json.dumps(out, indent=1))
    tag = a.model_file.replace(".onnx", "")
    (ROOT / f"evals/results/t2-synthetic-{tag}-2026-11-29.json").write_text(json.dumps(out, indent=1),
                                                                            encoding="utf-8")
    if a.write_calibration and tau is not None:
        cal = t2.calibration()
        cal.setdefault("models", {})[nli.info.key] = dict(
            tau_entail=tau, tau_contradiction=0.5, basis="synthetic corpus pairs v1 (evals/t2_synthetic.py): dev "
            "precision >= 0.95; PROVISIONAL until the oracle-context set (lawyer-labelled) recalibrates it",
            measured="2026-11-29", test_precision=tprec, test_support_recall=trec,
            note="tau_contradiction only chooses the reject reason (T2_CONTRADICTED vs T2_NOT_SUPPORTED); both reject")
        t2.CALIBRATION.write_text(json.dumps(cal, indent=1), encoding="utf-8")
        print("wrote", t2.CALIBRATION)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
