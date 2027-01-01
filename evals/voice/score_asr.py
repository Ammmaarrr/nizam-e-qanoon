"""Score the speech recognisers compared on Kaggle (D-431): python -I evals/voice/score_asr.py asr.jsonl [--worst MODEL MODE SET]

Word error rate and character error rate, summed over a set (errors / reference units), after one normalisation applied
to the reference and the transcript alike. What the normalisation folds is what two careful typists write differently for
the same sounds: punctuation, vowel marks, Arabic and Urdu forms of one letter, digits, Latin capitals, British and
American spellings the court lines use. It never folds words, so "302" against "three zero two" counts as an error and is
reported in its own column (`num`), since a section number misheard matters more than a comma.
"""
from __future__ import annotations

import collections
import json
import re
import sys
import unicodedata

FOLD = {"ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ة": "ہ", "ه": "ہ", "ھ": "ہ", "ۂ": "ہ", "ۃ": "ہ", "أ": "ا", "إ": "ا", "ٱ": "ا",
        "آ": "ا", "ؤ": "و", "ۓ": "ے", "ں": "ن"}
DIGITS = {**{chr(0x660 + i): str(i) for i in range(10)}, **{chr(0x6F0 + i): str(i) for i in range(10)}}
SPELL = {"colour": "color", "honour": "honor", "honourable": "honorable", "cctv": "cctv"}


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKC", t)
    t = "".join(FOLD.get(c, DIGITS.get(c, c)) for c in t if not unicodedata.combining(c) and c not in "\u200c\u200d\u200e\u200f\u0640")
    t = re.sub(r"(?<=\w)['\u2019](?=\w)", "", t.lower())
    t = re.sub(r"[^\w\s]|_", " ", t)
    return " ".join(SPELL.get(w, w) for w in t.split())


def distance(a, b) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def numbers(t: str) -> list:
    return re.findall(r"\d+", norm(t))


def main(path: str, worst=None) -> None:
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    by = collections.defaultdict(list)
    for r in rows:
        ref, hyp = norm(r["ref"]), norm(r["hyp"] or "")
        r["w"], r["wn"] = distance(ref.split(), hyp.split()), len(ref.split())
        r["c"], r["cn"] = distance(ref.replace(" ", ""), hyp.replace(" ", "")), len(ref.replace(" ", ""))
        r["num"] = numbers(r["ref"]) == numbers(r["hyp"] or "") if numbers(r["ref"]) else None
        by[(r["set"], r["model"], r["mode"])].append(r)
    if worst:
        for r in sorted(by[tuple([worst[2], worst[0], worst[1]])], key=lambda r: -r["w"] / max(1, r["wn"])):
            print(f"{r['w']}/{r['wn']}  {r['id'][-24:]}\n   ref {r['ref']}\n   got {r['hyp']}")
        return
    last = None
    order = sorted(by.items(), key=lambda kv: (kv[0][0], sum(r["w"] for r in kv[1]) / max(1, sum(r["wn"] for r in kv[1]))))
    print(f"{'set':<16}{'model':<22}{'mode':<9}{'n':>4}{'WER':>8}{'CER':>8}{'exact':>7}{'num':>8}{'lang':>8}{'s/clip':>8}{'p95':>7}")
    for (st, model, mode), rs in order:
        if last not in (None, st):
            print()
        last = st
        nums = [r["num"] for r in rs if r["num"] is not None]
        langs = [r for r in rs if r.get("lang")]
        want = "en" if st in ("court-en", "EngPk") else "ur"
        secs = sorted(r["sec"] for r in rs)
        print(f"{st:<16}{model:<22}{mode:<9}{len(rs):>4}{sum(r['w'] for r in rs) / max(1, sum(r['wn'] for r in rs)):>8.3f}"
              f"{sum(r['c'] for r in rs) / max(1, sum(r['cn'] for r in rs)):>8.3f}{sum(r['w'] == 0 for r in rs):>7}"
              f"{(str(sum(nums)) + '/' + str(len(nums))) if nums else '-':>8}"
              f"{(str(sum(r['lang'] == want for r in langs)) + '/' + str(len(langs))) if langs else '-':>8}"
              f"{sum(secs) / len(secs):>8.2f}{secs[int(.95 * (len(secs) - 1))]:>7.2f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[2:5] if len(a) > 4 and a[1] == "--worst" else None)
