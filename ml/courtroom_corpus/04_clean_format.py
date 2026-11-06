"""Merge transcript + diarization, apply the hand-written roster, and clean.

Cleaning steps applied, in order:
  1. Assign each transcript segment to whichever diarized speaker turn
     overlaps it most.
  2. Drop segments with no roster entry for that speaker (unknown role).
  3. Merge consecutive segments from the same speaker into one turn.
  4. Strip filler-only turns (single interjections like "yes my lord",
     court-reporter noise, near-empty text).
  5. Deduplicate turns whose text is a near-repeat of the previous turn from
     the same speaker (common with reporters echoing back for the record).
  6. Drop turns shorter than MIN_CHARS -- too short to carry argument style.

Usage:
    python 04_clean_format.py

Reads roster.yaml (see roster.example.yaml) plus transcripts/ and
diarization/, writes corpus/<video_id>.jsonl.
"""
import difflib
import json
import pathlib
import re

import yaml

HERE = pathlib.Path(__file__).parent
import os

# The full 73-hearing playlist lives in kaggle_out/; the early local pilot is in transcripts/.
_SOURCE = HERE / "kaggle_out" if (HERE / "kaggle_out" / "transcripts").exists() and not os.environ.get("NQ_PILOT") else HERE
TRANSCRIPTS_DIR = _SOURCE / "transcripts"
DIARIZATION_DIR = _SOURCE / "diarization"
OUT_DIR = HERE / "corpus"
ROSTER_PATH = HERE / "roster.yaml"
AUTO_ROSTER_PATH = HERE / "roster_auto.yaml"  # written by 08_auto_roles.py
REVIEWED_PATH = HERE / "roles_reviewed.json"  # read-through review labels (see its provenance field)

MIN_CHARS = 25
FILLER_ONLY = re.compile(
    r"^\s*(yes|no|my lord|yes my lord|your lordship|okay|alright|thank you)[\.\!\s]*$",
    re.IGNORECASE,
)
DUPLICATE_SIMILARITY_THRESHOLD = 0.92


def reviewed_roster() -> dict:
    """roles_reviewed.json: speakers read through and labelled by hand-review. Only reviewed speakers appear, so every
    unreviewed speaker (small speakers, unknown) is dropped rather than guessed; ceremonial videos are removed."""
    if not REVIEWED_PATH.exists():
        return {}
    review = json.loads(REVIEWED_PATH.read_text(encoding="utf-8"))
    roster: dict = {}
    for key, role in review["speakers"].items():
        video_id, speaker = key.split("/")
        if video_id in review.get("excluded_videos", []):
            continue
        roster.setdefault(video_id, {"case_context": "Supreme Court of Pakistan live proceedings (SCPProceedings)",
                                     "speakers": {}})["speakers"][speaker] = role
    return roster


def load_roster() -> dict:
    """Layers: roles_reviewed.json if present, else the auto roster (08_auto_roles.py); hand-written roster.yaml
    on top. A higher layer replaces a hearing's whole entry."""
    roster: dict = {}
    reviewed = reviewed_roster()
    if reviewed:
        roster.update(reviewed)  # authoritative: auto guesses are ignored once a review exists
    elif AUTO_ROSTER_PATH.exists():
        roster.update(yaml.safe_load(AUTO_ROSTER_PATH.read_text(encoding="utf-8")) or {})
    if ROSTER_PATH.exists():
        roster.update(yaml.safe_load(ROSTER_PATH.read_text(encoding="utf-8")) or {})
    if not roster:
        raise SystemExit(f"Missing {ROSTER_PATH} and {AUTO_ROSTER_PATH}. Run 08_auto_roles.py or fill in a roster.")
    return roster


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
    # Fall back to whichever turn contains the segment midpoint.
    for turn in turns:
        if turn["start"] <= seg_mid <= turn["end"]:
            return turn["speaker_label"]
    return None


def is_near_duplicate(text: str, previous_text: str | None) -> bool:
    if not previous_text:
        return False
    ratio = difflib.SequenceMatcher(None, text.lower(), previous_text.lower()).ratio()
    return ratio >= DUPLICATE_SIMILARITY_THRESHOLD


RECENT_HISTORY_SIZE = 4


def merge_consecutive(rows: list[dict]) -> list[dict]:
    """Merge same-speaker segments, dropping any segment that's a near-repeat
    of one recently seen from the same speaker -- a Whisper hallucination loop
    doesn't always repeat back-to-back (a short, distinct segment can land
    between two identical ones), so this checks a small recent window per
    speaker rather than only the single immediately-prior segment. Without
    this, repeats get glued into one turn before the turn-level dedup below
    ever has a chance to run on them individually.
    """
    merged: list[dict] = []
    recent_by_speaker: dict[str, list[str]] = {}
    for row in rows:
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
    return merged


def clean_video(video_id: str, roster_entry: dict) -> list[dict]:
    transcript_path = TRANSCRIPTS_DIR / f"{video_id}.json"
    diarization_path = DIARIZATION_DIR / f"{video_id}.json"
    if not transcript_path.exists() or not diarization_path.exists():
        print(f"Skipping {video_id}: missing transcript or diarization output.")
        return []

    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    diarization = json.loads(diarization_path.read_text(encoding="utf-8"))
    speaker_roles: dict = roster_entry.get("speakers", {})
    case_context = roster_entry.get("case_context", "")

    assigned = []
    for segment in transcript["segments"]:
        speaker_label = assign_speaker(segment, diarization["turns"])
        if speaker_label is None or speaker_label not in speaker_roles:
            continue
        role = speaker_roles[speaker_label]
        if role == "unknown":
            continue
        assigned.append({
            "start": segment["start"],
            "end": segment["end"],
            "text": segment["text"],
            "language": segment.get("language", transcript.get("detected_language", "en")),
            "speaker_label": speaker_label,
            "speaker_role": role,
        })

    merged = merge_consecutive(assigned)

    cleaned_rows = []
    last_text_by_role: dict[str, str] = {}
    for row in merged:
        text = row["text"].strip()
        if len(text) < MIN_CHARS:
            continue
        if FILLER_ONLY.match(text):
            continue
        if is_near_duplicate(text, last_text_by_role.get(row["speaker_role"])):
            continue
        last_text_by_role[row["speaker_role"]] = text
        cleaned_rows.append({**row, "text": text})

    for index, row in enumerate(cleaned_rows):
        row["video_id"] = video_id
        row["case_context"] = case_context
        row["turn_index"] = index

    return cleaned_rows


def main() -> None:
    roster = load_roster()
    OUT_DIR.mkdir(exist_ok=True)
    for stale in OUT_DIR.glob("*.jsonl"):  # generated output; drop hearings no longer in the roster
        stale.unlink()
    total_turns = 0
    for video_id, roster_entry in roster.items():
        rows = clean_video(video_id, roster_entry)
        if not rows:
            continue
        out_path = OUT_DIR / f"{video_id}.jsonl"
        with out_path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"Wrote {out_path} ({len(rows)} cleaned turns)")
        total_turns += len(rows)
    print(f"Done. {total_turns} total cleaned turns across {len(roster)} hearing(s).")


if __name__ == "__main__":
    main()
