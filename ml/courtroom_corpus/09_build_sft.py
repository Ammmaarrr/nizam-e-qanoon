"""Turn role-labelled hearing turns (corpus/*.jsonl) into chat fine-tuning data for the courtroom style model.

Each example: the last few turns of the hearing as context -> the next bench (judge) or counsel turn.
The model learns the *manner* of argument (pointed bench questions, counsel pushing back, Urdu/English
code-mixing) -- never legal facts. The system prompt says so, and the simulation still grounds every
citation in the case packet (see simulation/METHODOLOGY.md; rules, not the model, decide verdicts).

Usage:
    python 09_build_sft.py                       # -> ../data/courtroom/{train,eval}.jsonl + stats.json
    python 09_build_sft.py --lang mixed          # only turns that mix Urdu and English
    python 09_build_sft.py --max-context-turns 8 --max-target-chars 700

Train/eval are split by hearing (never by turn) so the eval set is genuinely unseen.
Urdu in the source transcripts is noisy (Whisper large-v3 on courtroom Urdu), so turns are filtered by
script mix and repetition; --lang en keeps the cleanest subset.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
CORPUS = HERE / "corpus"
OUT = HERE.parent / "data" / "courtroom"

ROLE_NAME = {"judge": "Bench", "counsel": "Counsel"}

SYSTEM = {
    "judge": (
        "You are a judge on a Pakistani superior-court bench hearing an appeal. Speak the way the bench does in open "
        "court: short, pointed, sceptical. Test the advocate's submission, ask which provision or precedent supports it, "
        "press on weak points, and direct counsel to proceed. Reply in the language mix of the hearing (Urdu, English, or "
        "both). Do not invent case law, section numbers or facts; ask counsel to cite from the case file."
    ),
    "counsel": (
        "You are an advocate arguing before a Pakistani superior-court bench. Address the bench as 'My Lord', "
        "answer each question directly, then advance your submission with structure and conviction, and push back "
        "respectfully when the bench is wrong. Reply in the language mix of the hearing (Urdu, English, or both). "
        "Do not invent case law, section numbers or facts; rely only on authorities in the case file."
    ),
}

ARABIC = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")
DIGIT = re.compile(r"\d")


def script_mix(text: str) -> tuple[float, float]:
    letters = len(ARABIC.findall(text)) + len(LATIN.findall(text))
    if not letters:
        return 0.0, 0.0
    return len(ARABIC.findall(text)) / letters, len(LATIN.findall(text)) / letters


def language_class(text: str) -> str:
    ar, la = script_mix(text)
    if ar >= 0.85:
        return "ur"
    if la >= 0.85:
        return "en"
    return "mixed"


def looks_degenerate(text: str) -> bool:
    """Whisper loops ('a a a a', same clause repeated) and number soup are not speech."""
    words = text.split()
    if len(words) < 4:
        return True
    if len(set(words)) / len(words) < 0.45:
        return True
    if len(DIGIT.findall(text)) / max(len(text), 1) > 0.25:
        return True
    return False


def turn_block(row: dict) -> str:
    return f"[{ROLE_NAME.get(row['speaker_role'], 'Court')}]: {row['text'].strip()}"


def load_hearings() -> dict[str, list[dict]]:
    hearings = {}
    for path in sorted(CORPUS.glob("*.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if rows:
            hearings[path.stem] = sorted(rows, key=lambda r: r["turn_index"])
    return hearings


def is_eval(video_id: str, eval_fraction: float) -> bool:
    digest = int(hashlib.sha1(video_id.encode()).hexdigest(), 16)
    return (digest % 1000) / 1000.0 < eval_fraction


def build(hearings, args):
    examples = {"train": [], "eval": []}
    stats = collections.Counter()
    seen = set()
    for video_id, rows in hearings.items():
        split = "eval" if is_eval(video_id, args.eval_fraction) else "train"
        for i, row in enumerate(rows):
            role = row["speaker_role"]
            if role not in ROLE_NAME:
                continue
            text = row["text"].strip()
            if not (args.min_target_chars <= len(text) <= args.max_target_chars) or looks_degenerate(text):
                stats["dropped_target_quality"] += 1
                continue
            lang = language_class(text)
            if args.lang != "all" and lang != args.lang:
                stats["dropped_language"] += 1
                continue
            context = []
            chars = 0
            for prev in reversed(rows[max(0, i - args.max_context_turns):i]):
                if prev["speaker_role"] not in ROLE_NAME or looks_degenerate(prev["text"]):
                    continue
                block = turn_block(prev)[: args.max_context_chars_per_turn]
                if chars + len(block) > args.max_context_chars:
                    break
                context.append(block)
                chars += len(block)
            context.reverse()
            # Style is learned from an exchange: need something said by the other side to respond to.
            others = [b for b in context if not b.startswith(f"[{ROLE_NAME[role]}]")]
            if not others:
                stats["dropped_no_counterpart"] += 1
                continue
            key = hashlib.md5((text[:120] + "|".join(context[-1:])).encode()).hexdigest()
            if key in seen:
                stats["dropped_duplicate"] += 1
                continue
            seen.add(key)
            user = "Hearing so far:\n" + "\n".join(context) + f"\n\nContinue as the {ROLE_NAME[role]}."
            examples[split].append({
                "messages": [
                    {"role": "system", "content": SYSTEM[role]},
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": text},
                ],
                "meta": {"video_id": video_id, "turn_index": row["turn_index"], "role": role, "lang": lang},
            })
            stats[f"{split}_{role}_{lang}"] += 1
    return examples, stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["all", "en", "ur", "mixed"], default="all")
    parser.add_argument("--eval-fraction", type=float, default=0.12, help="share of hearings held out for eval")
    parser.add_argument("--max-context-turns", type=int, default=6)
    parser.add_argument("--max-context-chars", type=int, default=2400)
    parser.add_argument("--max-context-chars-per-turn", type=int, default=700)
    parser.add_argument("--min-target-chars", type=int, default=40)
    parser.add_argument("--max-target-chars", type=int, default=900)
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args()

    hearings = load_hearings()
    if not hearings:
        raise SystemExit("corpus/ is empty: run 08_auto_roles.py then 04_clean_format.py first.")
    examples, stats = build(hearings, args)
    args.out.mkdir(parents=True, exist_ok=True)
    for split, rows in examples.items():
        with (args.out / f"{split}.jsonl").open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = {
        "hearings": len(hearings),
        "train": len(examples["train"]), "eval": len(examples["eval"]),
        "eval_hearings": sorted({e["meta"]["video_id"] for e in examples["eval"]}),
        "counts": dict(sorted(stats.items())),
        "args": {k: (str(v) if isinstance(v, pathlib.Path) else v) for k, v in vars(args).items()},
    }
    (args.out / "stats.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("hearings", "train", "eval")}), dict(sorted(stats.items())))


if __name__ == "__main__":
    main()
