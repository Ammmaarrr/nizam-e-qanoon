"""Expert validation of the speaker-role labels: make a review sheet, then score/apply the expert's answers.

roles_reviewed.json holds AI-made labels (two blind AI passes agreeing). Nobody with legal training has checked them yet.
This script lets a lawyer do that in ~30 minutes.

    python 10_expert_review.py make [--n 40]      -> expert_review_sheet.md  (excerpts, no labels shown) + expert_review_key.json
    python 10_expert_review.py score answers.json -> agreement/kappa vs the AI labels; with --apply, writes the expert's
                                                      answers into roles_reviewed.json (expert wins) and records the score.

answers.json: {"E0": "judge", "E1": "counsel", "E2": "unknown", ...}  (ids from the sheet).
After --apply, rerun 04_clean_format.py and 09_build_sft.py.
"""
import argparse
import collections
import json
import pathlib
import random

HERE = pathlib.Path(__file__).parent
REVIEW = HERE / "roles_reviewed.json"
SHEET = HERE / "expert_review_sheet.md"
KEY = HERE / "expert_review_key.json"
SRC = HERE / "kaggle_out"


def excerpts(video_id, speaker, n, rng):
    segments = json.loads((SRC / "transcripts" / f"{video_id}.json").read_text(encoding="utf-8"))["segments"]
    turns = sorted(json.loads((SRC / "diarization" / f"{video_id}.json").read_text(encoding="utf-8"))["turns"],
                   key=lambda t: t["start"])
    import importlib.util
    spec = importlib.util.spec_from_file_location("auto_roles", HERE / "08_auto_roles.py")
    roles = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(roles)
    starts = [t["start"] for t in turns]
    seen = collections.Counter(s["text"].strip() for s in segments)
    mine = [s for s in segments if len(s["text"]) > 60 and seen[s["text"].strip()] <= 2
            and roles.assign(s, turns, starts) == speaker]
    return [(round(s["start"]), s["text"].strip()[:220]) for s in rng.sample(mine, min(n, len(mine)))]


def make(n_speakers):
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    labelled = [k for k, v in review["speakers"].items() if v in ("judge", "counsel")]
    rng = random.Random(2026)
    judges = [k for k in labelled if review["speakers"][k] == "judge"]
    counsel = [k for k in labelled if review["speakers"][k] == "counsel"]
    pick = rng.sample(judges, n_speakers // 2) + rng.sample(counsel, n_speakers - n_speakers // 2)
    rng.shuffle(pick)
    key, lines = {}, ["# Courtroom speaker-role review", "",
                      "For each speaker E0..E%d decide from the excerpts whether they are mainly the **judge** (bench), "
                      "**counsel** (advocate/party arguing), or **unknown** (cannot tell / two voices mixed). Transcripts are "
                      "auto-generated and noisy. Answer in `answers.json` as {\"E0\": \"judge\", ...}. Video ids and "
                      "timestamps are given so you can listen to the recording (youtube.com/watch?v=ID&t=SECONDS)." % (len(pick) - 1), ""]
    for i, k in enumerate(pick):
        video_id, speaker = k.split("/")
        key[f"E{i}"] = k
        lines.append(f"## E{i}  ({video_id}, {speaker})")
        for start, text in excerpts(video_id, speaker, 8, rng):
            lines.append(f"- [{start}s] {text}")
        lines.append("")
    SHEET.write_text("\n".join(lines), encoding="utf-8")
    KEY.write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"wrote {SHEET} ({len(pick)} speakers) and {KEY}")


def score(answers_path, apply):
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    key = json.loads(KEY.read_text(encoding="utf-8"))
    answers = json.loads(pathlib.Path(answers_path).read_text(encoding="utf-8"))
    pairs = [(review["speakers"][key[i]], a) for i, a in answers.items() if i in key and a != "unknown"]
    agree = sum(1 for m, a in pairs if m == a)
    n = len(pairs)
    pm = sum(1 for m, _ in pairs if m == "judge") / n
    pa = sum(1 for _, a in pairs if a == "judge") / n
    pe = pm * pa + (1 - pm) * (1 - pa)
    kappa = (agree / n - pe) / (1 - pe) if pe < 1 else 1.0
    print(f"expert vs AI labels: {agree}/{n} agree ({100 * agree / n:.1f}%), kappa {kappa:.2f}")
    for i, a in answers.items():
        if i in key and a != review["speakers"][key[i]]:
            print("  differs:", key[i], "AI:", review["speakers"][key[i]], "expert:", a)
    if apply:
        for i, a in answers.items():
            if i in key:
                review["speakers"][key[i]] = a
        review["expert_validation"] = {"speakers_checked": len(answers), "decided": n, "agree": agree, "kappa": round(kappa, 3)}
        REVIEW.write_text(json.dumps(review, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        print("applied expert answers to roles_reviewed.json; now rerun 04_clean_format.py and 09_build_sft.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--n", type=int, default=40)
    s = sub.add_parser("score")
    s.add_argument("answers")
    s.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    make(args.n) if args.cmd == "make" else score(args.answers, args.apply)
