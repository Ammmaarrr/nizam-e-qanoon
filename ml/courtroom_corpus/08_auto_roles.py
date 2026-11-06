"""Guess each diarized speaker's courtroom role from how they talk, per hearing.

04_clean_format.py needs a roster (speaker -> role) and never infers one. Hand-writing 73 rosters is
the bottleneck, so this proposes one from language cues, writes it with the evidence, and leaves the
final call to a human spot-check.

Roles written: judge, counsel, registrar_officer, unknown.
  * judge    -- the bench: addresses "learned counsel", asks pointed questions ("which provision",
                "where is", "what is the basis"), directs ("proceed", "show me"), Urdu: وکیل صاحب, آپ بتائیں.
  * counsel  -- argues up to the bench: "my lord", "your lordship", "I submit", "it is submitted",
                "the petitioner/respondent", Urdu: مائی لارڈ, جناب عالی, میری گزارش.
  * registrar_officer -- calls cases / court notices, speaks very little.
  * unknown  -- too little speech or no clear margin; 04_clean_format.py drops these.

Usage:
    python 08_auto_roles.py                  # reads kaggle_out/, writes roster_auto.yaml + roles_report.md
    python 08_auto_roles.py --min-seconds 90 --margin 1.5

04_clean_format.py merges roster_auto.yaml under the hand-written roster.yaml (hand entries win).
Segment text has no word timestamps, so a speaker is the diarized turn that overlaps a segment most.
"""
import argparse
import bisect
import collections
import json
import pathlib
import re

import yaml

HERE = pathlib.Path(__file__).parent
SRC = HERE / "kaggle_out"
OUT_ROSTER = HERE / "roster_auto.yaml"
OUT_REPORT = HERE / "roles_report.md"

COUNSEL_CUES = [
    r"\bmy lords?\b", r"\byour lordships?\b", r"\blordships?\b", r"\bi submit\b", r"\bit is submitted\b",
    r"\bmy submission\b", r"\bmy client\b", r"\bthe petitioners?\b", r"\bthe respondents?\b",
    r"\bwith (?:great )?respect\b", r"\bi (?:would )?(?:like to )?(?:refer|rely|draw)\b", r"\bi am obliged\b",
    r"\bi will (?:come|go) to\b", r"\bas i was saying\b", r"\bsir\b", r"\bi (?:have|had) filed\b",
    r"لارڈ", r"لارڈشپ", r"لارڈ شپ", r"جناب عالی", r"میری گزارش", r"میں عرض",
    r"عرض کر", r"میرے موکل", r"ہمارا موقف", r"میرا موقف", r"استدعا", r"آپ کی عدالت",
]
JUDGE_CUES = [
    r"\blearned counsel\b", r"\blearned (?:attorney|advocate)\b", r"\bmr\.? [a-z]+\b", r"\bshow me\b",
    r"\bwhich (?:provision|section|article|judgment|case|paragraph)\b", r"\bwhere (?:is|does|did)\b",
    r"\bwhat is (?:the|your)\b", r"\bwhat (?:do|does) you\b", r"\bproceed\b", r"\bread (?:it|that|out)\b",
    r"\bwe (?:are|have|will|would|want|need)\b", r"\bwhy (?:did|do|should|would|are)\b", r"\bhow (?:can|could|do)\b",
    r"\bpoint out\b", r"\bplease (?:read|show|tell|come)\b", r"\bsit down\b", r"\byou (?:have|haven't|need|must)\b",
    r"وکیل صاحب", r"مسٹر", r"آپ بتائیں", r"آپ بتا", r"دکھائیں", r"دکھا", r"کون سی", r"کون سا", r"کہاں ہے",
    r"کہاں لکھا", r"آگے بڑھیں", r"پڑھیں", r"پڑھ کر", r"ہم نے", r"ہمیں بتائیں", r"آپ نے", r"بتائیے",
    r"سمجھائیں", r"کیا آپ", r"بیٹھ", r"ہمارے سامنے",
]
REGISTRAR_CUES = [
    r"\bcase no\b", r"\bcourt (?:no|number)\b", r"\bnext case\b", r"\bcall(?:ing)? the case\b", r"\bcause list\b",
    r"\badjourned\b", r"\bcourt is (?:now )?adjourned\b", r"\bcourt (?:rises|will rise)\b", r"\bbe seated\b",
    r"\brise\b", r"\bsilence\b",
    r"کیس نمبر", r"کورٹ نمبر", r"اگلا کیس", r"عدالت برخاست", r"خاموش", r"کھڑے ہو", r"آواز لگا",
]
_COUNSEL = [re.compile(p, re.IGNORECASE) for p in COUNSEL_CUES]
_JUDGE = [re.compile(p, re.IGNORECASE) for p in JUDGE_CUES]
_REGISTRAR = [re.compile(p, re.IGNORECASE) for p in REGISTRAR_CUES]
QUESTION = re.compile(r"\?|؟|\b(?:what|why|how|which|where|whether)\b|کیا |کیوں|کیسے|کہاں|کون ", re.IGNORECASE)

# Whisper hallucinates the same short sentence over silence; repeated text is not speech.
HALLUCINATION_MAX_REPEATS = 2
MIN_SEGMENT_CHARS = 12


def hits(patterns, text):
    return sum(len(p.findall(text)) for p in patterns)


def mean_run_seconds(turns, gap=3.0):
    """Average length of an uninterrupted run per speaker (consecutive turns closer than `gap` merge).
    Counsel argue in long runs; the bench interjects in short ones."""
    runs = collections.defaultdict(list)
    cur_label, cur_start, cur_end = None, 0.0, 0.0
    for turn in turns:
        if turn["speaker_label"] == cur_label and turn["start"] - cur_end <= gap:
            cur_end = max(cur_end, turn["end"])
            continue
        if cur_label is not None:
            runs[cur_label].append(cur_end - cur_start)
        cur_label, cur_start, cur_end = turn["speaker_label"], turn["start"], turn["end"]
    if cur_label is not None:
        runs[cur_label].append(cur_end - cur_start)
    return {label: sum(v) / len(v) for label, v in runs.items()}


def assign(segment, turns, starts=None):
    """Speaker whose diarized turn overlaps the segment most. `turns` sorted by start; `starts` (their start
    times) makes the lookup logarithmic. Turns can be long, so back up before the segment start."""
    best, best_overlap = None, 0.0
    first = max(0, bisect.bisect_left(starts, segment["start"] - 120.0)) if starts is not None else 0
    for turn in turns[first:]:
        if turn["start"] > segment["end"]:
            break
        overlap = min(segment["end"], turn["end"]) - max(segment["start"], turn["start"])
        if overlap > best_overlap:
            best, best_overlap = turn["speaker_label"], overlap
    return best


def profile_hearing(video_id, min_seconds, margin):
    transcript = json.loads((SRC / "transcripts" / f"{video_id}.json").read_text(encoding="utf-8"))
    turns = sorted(json.loads((SRC / "diarization" / f"{video_id}.json").read_text(encoding="utf-8"))["turns"],
                   key=lambda t: t["start"])
    segments = transcript["segments"]
    starts = [t["start"] for t in turns]
    repeats = collections.Counter(s["text"].strip() for s in segments)
    run_len = mean_run_seconds(turns)
    seconds = collections.Counter()
    for turn in turns:
        seconds[turn["speaker_label"]] += turn["end"] - turn["start"]

    stats = collections.defaultdict(lambda: dict(words=0, counsel=0, judge=0, registrar=0, questions=0, segs=0,
                                                 first=None, long_segs=0))
    for segment in segments:
        text = segment["text"].strip()
        if len(text) < MIN_SEGMENT_CHARS or repeats[text] > HALLUCINATION_MAX_REPEATS:
            continue
        speaker = assign(segment, turns, starts)
        if speaker is None:
            continue
        s = stats[speaker]
        s["segs"] += 1
        s["words"] += len(text.split())
        s["counsel"] += hits(_COUNSEL, text)
        s["judge"] += hits(_JUDGE, text)
        s["registrar"] += hits(_REGISTRAR, text)
        s["questions"] += 1 if QUESTION.search(text) else 0
        s["long_segs"] += 1 if len(text.split()) >= 40 else 0
        if s["first"] is None:
            s["first"] = segment["start"]

    roles, evidence = {}, {}
    for label in sorted(seconds):
        s = stats.get(label)
        if not s or s["words"] < 40 or seconds[label] < min_seconds:
            # registrar-style speakers are short; keep them only if the cues are unambiguous
            if s and s["registrar"] >= 2 and s["registrar"] > s["judge"] + s["counsel"]:
                roles[label] = "registrar_officer"
            else:
                roles[label] = "unknown"
            evidence[label] = dict(seconds=round(seconds[label]), **(s or {}))
            continue
        per100 = 100.0 / max(s["words"], 1)
        c = s["counsel"] * per100
        j = s["judge"] * per100
        q = s["questions"] / max(s["segs"], 1)
        # Questions are bench behaviour; long uninterrupted submissions are counsel behaviour.
        j_score = j + 4.0 * q
        c_score = c + 3.0 * (s["long_segs"] / max(s["segs"], 1)) + 0.12 * min(run_len.get(label, 0.0), 25.0)
        evidence[label] = dict(seconds=round(seconds[label]), words=s["words"], counsel=round(c, 2),
                               judge=round(j, 2), question_rate=round(q, 2), run_s=round(run_len.get(label, 0.0), 1), long_rate=round(s["long_segs"] / max(s["segs"], 1), 2),
                               j_score=round(j_score, 2), c_score=round(c_score, 2), registrar=s["registrar"])
        if s["registrar"] >= 3 and s["registrar"] * per100 > max(c, j):
            roles[label] = "registrar_officer"
        elif c_score >= j_score * margin and c > 0.3:
            roles[label] = "counsel"
        elif j_score >= c_score * margin and (j > 0.3 or q > 0.25):
            roles[label] = "judge"
        else:
            roles[label] = "unknown"
    return roles, evidence, int(sum(seconds.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-seconds", type=float, default=45.0, help="ignore speakers who talk less than this")
    parser.add_argument("--margin", type=float, default=1.3, help="winning score must beat the other by this ratio")
    args = parser.parse_args()

    roster, report, totals = {}, ["# Auto role report", "", "Heuristic labels; spot-check before trusting. "
                                  "Edit `roster.yaml` to override any hearing (hand entries win).", ""], collections.Counter()
    for path in sorted((SRC / "transcripts").glob("*.json")):
        video_id = path.stem
        if not (SRC / "diarization" / f"{video_id}.json").exists():
            continue
        roles, evidence, speech = profile_hearing(video_id, args.min_seconds, args.margin)
        labelled = sum(1 for r in roles.values() if r in ("judge", "counsel"))
        roster[video_id] = {
            "case_context": "Supreme Court of Pakistan live proceedings (SCPProceedings)",
            "speakers": roles,
        }
        for role in roles.values():
            totals[role] += 1
        report.append(f"## {video_id} ({speech // 60} min of speech)")
        for label, role in roles.items():
            report.append(f"- {label}: **{role}** {evidence[label]}")
        report.append("")
        if not labelled:
            report.append("_no judge/counsel found: the hearing contributes nothing to the corpus_\n")
    OUT_ROSTER.write_text(yaml.safe_dump(roster, sort_keys=True, allow_unicode=True), encoding="utf-8")
    OUT_REPORT.write_text("\n".join(report), encoding="utf-8")
    print(f"Wrote {OUT_ROSTER} and {OUT_REPORT}")
    print("Speaker roles:", dict(totals))


if __name__ == "__main__":
    main()
