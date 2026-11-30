"""nli_compare.py OUT.json : claim-checker (NLI) models compared on our own claims (D-213).

Correct claims: every claim of the verified smoke answers (runs 2 and 3, and the policy-/4 rebuild when present), each
with the law text it cites (the item's words around its quote, up to 1,600 characters). They passed the production
checks and were read against the law (D-211 read the ones T2 disputed).
Wrong claims, made from each correct claim by the errors that matter in law:
  negation  "shall" -> "shall not", "is" -> "is not", or a "not" removed
  number    the first number or number word changed (a deadline, a term of years, a fine)
  modal     "may" <-> "shall"/"must"
A claim the rule cannot perturb gives no wrong twin of that kind.
Each model scores entailment(premise = cited text, hypothesis = claim). Reported: AUROC; and accuracy and wrong-claim
recall at the threshold that maximises accuracy on the even-numbered claims, scored on the odd ones (no peeking).
Needs torch and transformers (run under `uv run --with torch --with transformers`).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MODELS = {
    "mdeberta-v3-base-xnli (ours)": "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
    "bge-m3-zeroshot-v2.0": "MoritzLaurer/bge-m3-zeroshot-v2.0",
    "xlm-roberta-large-xnli": "joeddav/xlm-roberta-large-xnli",
    "modernbert-large-zeroshot-v2.0": "MoritzLaurer/ModernBERT-large-zeroshot-v2.0",
}
NUM_WORDS = {"one": "three", "two": "five", "three": "seven", "five": "ten", "seven": "fourteen", "ten": "twenty",
             "fourteen": "thirty", "fifteen": "forty", "twenty": "fifty", "thirty": "sixty", "sixty": "ninety",
             "ninety": "thirty", "hundred": "thousand", "thousand": "hundred"}


def perturb(claim: str) -> dict:
    out = {}
    if re.search(r"\bshall not\b|\bmay not\b|\bis not\b|\bdoes not\b|\bcannot\b", claim):
        out["negation"] = re.sub(r"\b(shall|may|is|does) not\b", r"\1", claim, count=1).replace("cannot", "can")
    elif re.search(r"\b(shall|is|are|must)\b", claim):
        out["negation"] = re.sub(r"\b(shall|is|are|must)\b", r"\1 not", claim, count=1)
    m = re.search(r"\b\d+\b", claim)
    if m:
        out["number"] = claim[:m.start()] + str(int(m.group()) * 3 + 2) + claim[m.end():]
    else:
        w = next((w for w in NUM_WORDS if re.search(rf"\b{w}\b", claim, re.I)), None)
        if w:
            out["number"] = re.sub(rf"\b{w}\b", NUM_WORDS[w], claim, count=1, flags=re.I)
    if re.search(r"\bmay\b", claim):
        out["modal"] = re.sub(r"\bmay\b", "shall", claim, count=1)
    elif re.search(r"\b(shall|must)\b", claim):
        out["modal"] = re.sub(r"\b(shall|must)\b", "may", claim, count=1)
    return {k: v for k, v in out.items() if v != claim}


def collect() -> list[dict]:
    from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion
    from nizam.generation.draft import propose
    from nizam.generation.packet import from_record
    from nizam.generation.providers.fake import ScriptedProvider
    from nizam.generation.render import DatabaseReader
    from tools.finetune.grading import grade
    E = Path("/mnt/e/nizam-data/embed")
    runs = [("gensmoke-20261130", "out-gensmoke2"), ("gensmoke-20261130", "out-gensmoke3")]
    reader, rows, seen = DatabaseReader(), [], set()
    for pdir, rdir in runs:
        prompts = {p["request_id"]: p for p in json.loads((E / pdir / "prompts.json").read_text(encoding="utf-8"))}
        for r in json.loads((E / rdir / "out/results.json").read_text(encoding="utf-8"))["replies"]:
            p = prompts.get(r["request_id"])
            if not p or not r.get("text"):
                continue
            packet = from_record(p["packet"])
            if not grade(packet, r["request_id"], r["text"], r.get("finish") or "stop", reader).clean:
                continue
            d = propose(GenerationRequest(request_id=r["request_id"], task="legal_answer", packet=packet),
                        ScriptedProvider(ProviderCompletion(text=r["text"], finish="stop", model="c")))
            assert isinstance(d, Draft)
            for b in d.blocks:
                for c in b.claims:
                    s = next((s for s in c.support if s.quote), None)
                    if s is None or c.text in seen:
                        continue
                    seen.add(c.text)
                    item = packet.item(s.handle).text
                    i = max(0, item.find(s.quote[:40]))
                    rows.append(dict(claim=c.text, premise=item[max(0, i - 600): i + 1000], kind="correct"))
    out = []
    for n, r in enumerate(rows):
        out.append(dict(r, id=n, label=1))
        for kind, wrong in perturb(r["claim"]).items():
            out.append(dict(r, id=n, claim=wrong, kind=kind, label=0))
    return out


def auroc(scores, labels):
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    return sum((p > q) + 0.5 * (p == q) for p in pos for q in neg) / max(1, len(pos) * len(neg))


def main() -> int:
    """nli_compare.py --collect PAIRS.json   (project venv: reads the database and the smoke runs)
       nli_compare.py PAIRS.json OUT.json    (a torch environment: scores the pairs with every model)"""
    if sys.argv[1] == "--collect":
        data = collect()
        Path(sys.argv[2]).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(len(data), "pairs")
        return 0
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    sys.argv = [sys.argv[0], sys.argv[2]]
    print(len(data), "pairs:", {k: sum(d["kind"] == k for d in data) for k in ("correct", "negation", "number", "modal")})
    results = {}
    dev = "cuda" if torch.cuda.is_available() else "cpu"           # a Kaggle GPU when run there (D-213), else the CPU
    for name, hub in MODELS.items():
        t = time.time()
        tok = AutoTokenizer.from_pretrained(hub)
        m = AutoModelForSequenceClassification.from_pretrained(hub).to(dev).eval()
        lab = {v.lower(): k for k, v in m.config.id2label.items()}
        ent = next(i for k, i in lab.items() if k.startswith("entail"))
        scores = []
        for d in data:
            x = tok(d["premise"], d["claim"], truncation="only_first", max_length=512, return_tensors="pt").to(dev)
            with torch.inference_mode():
                p = torch.softmax(m(**x).logits[0], -1)
            scores.append(float(p[ent]))
        labels = [d["label"] for d in data]
        tr = [i for i, d in enumerate(data) if d["id"] % 2 == 0]
        te = [i for i, d in enumerate(data) if d["id"] % 2 == 1]
        cands = sorted({round(scores[i], 4) for i in tr}) or [0.5]
        best = max(cands, key=lambda th: sum((scores[i] >= th) == bool(labels[i]) for i in tr))
        acc = sum((scores[i] >= best) == bool(labels[i]) for i in te) / max(1, len(te))
        wrong_te = [i for i in te if not labels[i]]
        right_te = [i for i in te if labels[i]]
        results[name] = dict(hub=hub, auroc=round(auroc(scores, labels), 3), threshold=best, test_accuracy=round(acc, 3),
                             wrong_caught=round(sum(scores[i] < best for i in wrong_te) / max(1, len(wrong_te)), 3),
                             correct_kept=round(sum(scores[i] >= best for i in right_te) / max(1, len(right_te)), 3),
                             by_kind={k: round(auroc([scores[i] for i, d in enumerate(data) if d["kind"] in (k, "correct")],
                                                     [labels[i] for i, d in enumerate(data) if d["kind"] in (k, "correct")]), 3)
                                      for k in ("negation", "number", "modal")},
                             at_production_tau=round(sum((scores[i] >= 0.3894) == bool(labels[i]) for i in range(len(data)))
                                                     / len(data), 3) if "ours" in name else None,
                             seconds=round(time.time() - t))
        print(name, json.dumps(results[name]), flush=True)
    Path(sys.argv[1]).write_text(json.dumps(dict(pairs=len(data), results=results, data=data), indent=1,
                                            ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
