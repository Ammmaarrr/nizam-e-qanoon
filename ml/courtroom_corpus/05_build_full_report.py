"""Build a complete transcript and a speaker-attributed cleaned version for one
video.

Speakers are shown as Person1, Person2, ... (in order of first appearance)
rather than raw SPEAKER_00/SPEAKER_01 labels, each paired with a role. The
role only ever comes from a human-filled roster.yaml entry for this video --
if there isn't one (or it doesn't cover a given speaker), the role is shown
as "role unconfirmed", never guessed, because identifying a voice requires
actually listening to the audio, which nothing in this pipeline does.

Usage:
    python 05_build_full_report.py <video_id>

Writes:
    reports/<video_id>_full_transcript.txt        -- every segment, chronological, no speaker labels
    reports/<video_id>_by_speaker.txt              -- cleaned, merged, "PersonN -> role: text" per turn
"""
import difflib
import json
import pathlib
import re
import sys

import yaml

HERE = pathlib.Path(__file__).parent
TRANSCRIPTS_DIR = HERE / "transcripts"
DIARIZATION_DIR = HERE / "diarization"
OUT_DIR = HERE / "reports"
ROSTER_PATH = HERE / "roster.yaml"

MIN_CHARS = 25
FILLER_ONLY = re.compile(
    r"^\s*(yes|no|my lord|yes my lord|your lordship|okay|alright|thank you)[\.\!\s]*$",
    re.IGNORECASE,
)
DUPLICATE_SIMILARITY_THRESHOLD = 0.92
RECENT_HISTORY_SIZE = 4


def is_near_duplicate(text: str, previous_text: str | None) -> bool:
    if not previous_text:
        return False
    ratio = difflib.SequenceMatcher(None, text.lower(), previous_text.lower()).ratio()
    return ratio >= DUPLICATE_SIMILARITY_THRESHOLD


def assign_speaker(segment: dict, turns: list[dict]) -> str | None:
    seg_mid = (segment["start"] + segment["end"]) / 2
    best_turn = None
    best_overlap = 0.0
    for turn in turns:
        overlap = min(segment["end"], turn["end"]) - max(segment["start"], turn["start"])
        if overlap > best_overlap:
            best_overlap = overlap
            best_turn = turn
    if best_turn is not None:
        return best_turn["speaker_label"]
    for turn in turns:
        if turn["start"] <= seg_mid <= turn["end"]:
            return turn["speaker_label"]
    return None


def format_timestamp(seconds: float) -> str:
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def load_roles(video_id: str) -> dict:
    if not ROSTER_PATH.exists():
        return {}
    roster = yaml.safe_load(ROSTER_PATH.read_text(encoding="utf-8")) or {}
    entry = roster.get(video_id, {})
    return entry.get("speakers", {})


def build(video_id: str) -> None:
    transcript = json.loads((TRANSCRIPTS_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    diarization = json.loads((DIARIZATION_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    roles = load_roles(video_id)
    OUT_DIR.mkdir(exist_ok=True)

    # -- Full transcript, chronological, no speaker labels (raw ASR output). --
    full_lines = []
    for segment in transcript["segments"]:
        full_lines.append(f"[{format_timestamp(segment['start'])}] {segment['text'].strip()}")
    full_path = OUT_DIR / f"{video_id}_full_transcript.txt"
    full_path.write_text("\n".join(full_lines), encoding="utf-8")
    print(f"Wrote {full_path} ({len(full_lines)} segments)")

    # -- Speaker-attributed, cleaned (dedup + filler + merge), no role guessing. --
    assigned = []
    for segment in transcript["segments"]:
        speaker_label = assign_speaker(segment, diarization["turns"])
        assigned.append({
            "start": segment["start"],
            "end": segment["end"],
            "text": segment["text"],
            "speaker_label": speaker_label or "UNASSIGNED",
        })

    merged: list[dict] = []
    recent_by_speaker: dict[str, list[str]] = {}
    for row in assigned:
        text = row["text"].strip()
        recent = recent_by_speaker.setdefault(row["speaker_label"], [])
        if any(is_near_duplicate(text, seen) for seen in recent):
            continue
        recent.append(text)
        del recent[:-RECENT_HISTORY_SIZE]
        if merged and merged[-1]["speaker_label"] == row["speaker_label"]:
            merged[-1]["end"] = row["end"]
            merged[-1]["text"] += " " + row["text"]
        else:
            merged.append(dict(row))

    cleaned = []
    last_text_by_speaker: dict[str, str] = {}
    for row in merged:
        text = row["text"].strip()
        if len(text) < MIN_CHARS:
            continue
        if FILLER_ONLY.match(text):
            continue
        if is_near_duplicate(text, last_text_by_speaker.get(row["speaker_label"])):
            continue
        last_text_by_speaker[row["speaker_label"]] = text
        cleaned.append({**row, "text": text})

    # Person1, Person2, ... assigned in order of first appearance -- stable,
    # readable IDs, but still not an identity claim: same anonymous speaker
    # as SPEAKER_NN, just renamed for legibility.
    person_number: dict[str, int] = {}
    for row in cleaned:
        person_number.setdefault(row["speaker_label"], len(person_number) + 1)

    by_speaker_lines = []
    for row in cleaned:
        person = f"Person{person_number[row['speaker_label']]}"
        role = roles.get(row["speaker_label"], "role unconfirmed")
        by_speaker_lines.append(
            f"[{format_timestamp(row['start'])}-{format_timestamp(row['end'])}] "
            f"{person} -> {role}: {row['text']}"
        )
    by_speaker_path = OUT_DIR / f"{video_id}_by_speaker.txt"
    by_speaker_path.write_text("\n\n".join(by_speaker_lines), encoding="utf-8")
    print(f"Wrote {by_speaker_path} ({len(cleaned)} cleaned turns, {len(person_number)} speakers)")
    if not roles:
        print(f"No roster.yaml entry for '{video_id}' -- every role shown as 'role unconfirmed'. "
              f"Add one to roster.yaml (see roster.example.yaml) after actually listening to each Person's clips.")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "bX1J4523-KI")
