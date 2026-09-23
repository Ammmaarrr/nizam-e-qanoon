"""Build a PDF report covering the @SCPProceedings playlist survey and the
courtroom-corpus pipeline used to process it.

Usage:
    python 06_build_pdf_report.py
"""
import json
import pathlib

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, ListFlowable, ListItem,
)

HERE = pathlib.Path(__file__).parent
PLAYLIST_PATH = HERE / "playlist_survey.json"
OUT_PATH = HERE / "reports" / "playlist_and_pipeline_report.pdf"

CASE_NAMED_KEYWORDS = ("v ", " v. ", "Const.P.", "Reference No.")


def format_duration(seconds) -> str:
    if not seconds:
        return "-"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def is_case_named(title: str) -> bool:
    return any(keyword in title for keyword in CASE_NAMED_KEYWORDS)


def build_report() -> None:
    entries = json.loads(PLAYLIST_PATH.read_text(encoding="utf-8"))
    OUT_PATH.parent.mkdir(exist_ok=True)

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallCell", fontSize=7.5, leading=9))
    styles.add(ParagraphStyle(name="Small", fontSize=9, leading=12))

    story = []

    # -- Title --
    story.append(Paragraph("Courtroom Corpus Pipeline", styles["Title"]))
    story.append(Paragraph("Playlist Survey &amp; Processing Report", styles["Heading2"]))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph(
        "Channel surveyed: <b>youtube.com/@SCPProceedings</b> (Supreme Court of Pakistan). "
        "This report covers what was found on the channel's public stream archive, and the "
        "pipeline built to turn a hearing recording into a speaker-attributed text corpus.",
        styles["Small"],
    ))
    story.append(Spacer(1, 0.6 * cm))

    # -- Executive summary --
    story.append(Paragraph("Executive Summary", styles["Heading2"]))
    total_duration = sum(e.get("duration") or 0 for e in entries)
    case_named = [e for e in entries if is_case_named(e["title"])]
    story.append(ListFlowable([
        ListItem(Paragraph(f"<b>{len(entries)}</b> videos found on the channel's streams tab, "
                            f"spanning December 2023 to October 2025.", styles["Small"])),
        ListItem(Paragraph(f"Combined runtime across all videos: approximately "
                            f"<b>{total_duration / 3600:.0f} hours</b>.", styles["Small"])),
        ListItem(Paragraph(f"<b>{len(case_named)}</b> videos carry an actual case name/reference "
                            f"in the title (e.g. \"Const.P.76/2018: ...\") rather than a generic "
                            f"\"Live Proceedings\" label -- these are the strongest candidates for "
                            f"real argument/decision content.", styles["Small"])),
        ListItem(Paragraph("One video (25-10-2024, id bX1J4523-KI) was fully processed as a "
                            "pipeline validation run. It turned out to be a Chief Justice farewell "
                            "ceremony (Quran recitation, tribute speech, retirement address) rather "
                            "than a case hearing -- useful for proving the pipeline works, but not "
                            "for the argument-style corpus goal.", styles["Small"])),
    ], bulletType="bullet"))
    story.append(Spacer(1, 0.5 * cm))

    # -- Pipeline section --
    story.append(Paragraph("Pipeline", styles["Heading2"]))
    story.append(Paragraph(
        "Five stages, each a standalone script under <font face='Courier'>ml/courtroom_corpus/</font>:",
        styles["Small"],
    ))
    pipeline_stages = [
        ("01_download_audio.py", "Downloads audio from an explicitly-chosen hearing URL via yt-dlp. "
         "Takes specific URLs only, never a channel/playlist scrape, so acquisition scope stays a "
         "deliberate choice."),
        ("02_transcribe.py", "Transcribes with faster-whisper. Processes the file in 20-second "
         "windows, each with independent language re-detection -- fixes a real bug found during "
         "testing where a single global language tag (detected once from the first ~30s) forced "
         "an Arabic Quran recitation to be decoded as Urdu, producing nonsense text and repeated "
         "hallucination loops. Per-window detection now correctly separates Arabic, Urdu, and "
         "English within one file."),
        ("03_diarize.py", "Speaker diarization with pyannote.audio (3.1 pipeline). Outputs only "
         "anonymous speaker turns (SPEAKER_00, SPEAKER_01, ...) -- there is no way to infer a "
         "speaker's real identity from voice alone, so role/identity is never guessed here."),
        ("04_clean_format.py / 05_build_full_report.py", "Merge transcript + diarization by time "
         "overlap, drop segments with no roster entry, merge consecutive same-speaker segments, "
         "and de-duplicate near-identical repeats (both immediately-adjacent and within a short "
         "recent-history window per speaker, to catch hallucination loops that aren't strictly "
         "back-to-back). Output is formatted as <font face='Courier'>PersonN -&gt; role: text</font> "
         "-- PersonN is a stable renamed ID, and role only ever comes from a human-filled "
         "roster.yaml, shown as \"role unconfirmed\" otherwise. Nothing infers a role automatically."),
    ]
    rows = [[Paragraph(f"<b>{name}</b>", styles["Small"]), Paragraph(desc, styles["Small"])]
            for name, desc in pipeline_stages]
    pipeline_table = Table(rows, colWidths=[4.3 * cm, 12.2 * cm])
    pipeline_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.HexColor("#dddddd")),
    ]))
    story.append(pipeline_table)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(
        "Real engineering issues hit and fixed along the way: Hugging Face's \"Xet\" storage "
        "backend serving inconsistent bytes across parallel range-requests (corrupted a model "
        "file that downloaded to the exact right size); the pyannote.audio 4.x audio backend "
        "(torchcodec) requiring the shared-DLL FFmpeg build specifically, not the static build; "
        "an IPv4-only workaround for a network where IPv6 addresses resolve but don't connect; "
        "and a pyannote.audio API change (<font face='Courier'>token=</font> instead of "
        "<font face='Courier'>use_auth_token=</font>, and a new "
        "<font face='Courier'>DiarizeOutput</font> wrapper around the returned annotation).",
        styles["Small"],
    ))
    story.append(PageBreak())

    # -- Full playlist table --
    story.append(Paragraph("Playlist Survey -- All Videos", styles["Heading2"]))
    story.append(Paragraph(
        "Rows with a real case name/reference are highlighted -- these are the recommended "
        "starting points for building an actual argument/decision corpus.",
        styles["Small"],
    ))
    story.append(Spacer(1, 0.3 * cm))

    header = [Paragraph("<b>#</b>", styles["SmallCell"]), Paragraph("<b>Title</b>", styles["SmallCell"]),
              Paragraph("<b>Duration</b>", styles["SmallCell"]), Paragraph("<b>Video ID</b>", styles["SmallCell"])]
    table_data = [header]
    highlight_rows = []
    for index, entry in enumerate(entries, start=1):
        table_data.append([
            Paragraph(str(index), styles["SmallCell"]),
            Paragraph(entry["title"], styles["SmallCell"]),
            Paragraph(format_duration(entry.get("duration")), styles["SmallCell"]),
            Paragraph(entry["id"], styles["SmallCell"]),
        ])
        if is_case_named(entry["title"]):
            highlight_rows.append(index)

    playlist_table = Table(table_data, colWidths=[1 * cm, 10.5 * cm, 2.2 * cm, 2.8 * cm], repeatRows=1)
    table_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b2b40")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dddddd")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for row_index in highlight_rows:
        table_style.append(("BACKGROUND", (0, row_index), (-1, row_index), colors.HexColor("#fff3cd")))
    playlist_table.setStyle(TableStyle(table_style))
    story.append(playlist_table)

    doc = SimpleDocTemplate(str(OUT_PATH), pagesize=A4,
                             leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                             topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    doc.build(story)
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    build_report()
