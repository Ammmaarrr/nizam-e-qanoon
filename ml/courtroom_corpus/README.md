# Courtroom argument/decision corpus pipeline

Builds a speaker-labelled text corpus from real Pakistani superior-court hearing
recordings, for fine-tuning the judge/advocate dialogue style used in
`simulation/` and `unity/` — separate from `ml/training/train_lora.py`, which
trains the statute-QA model and expects a different `{context, question,
answer}` schema.

## Before running this against real recordings

- The Supreme Court of Pakistan livestreams for public transparency
  (`youtube.com/@SCPProceedings`). That is not the same as a license to
  bulk-download and train on. **Ask the Court's registrar/IT office for
  official recordings or transcripts first** — if they provide them directly,
  skip this pipeline's download step entirely and feed their files into
  `02_transcribe.py`.
- Only point `01_download_audio.py` at specific hearing URLs you've chosen,
  not a whole-channel scrape.
- These are Supreme Court hearings (often constitutional/appellate-bench),
  not Lahore High Court criminal-appeal proceedings — the register and
  procedure may differ from what `ahmed_appeal` needs. Treat this as a style
  corpus, not a procedural template, until a legal reviewer confirms it fits.
- `04_clean_format.py` cannot tell you which speaker is a judge vs. counsel —
  it needs a per-hearing roster you fill in by hand (see that script).

## Pipeline

```
01_download_audio.py   <youtube-url> ...      -> raw/<video_id>.m4a
02_transcribe.py       raw/*.m4a               -> transcripts/<video_id>.json   (timed text, faster-whisper)
03_diarize.py          raw/*.m4a               -> diarization/<video_id>.json   (speaker turns, pyannote.audio)
04_clean_format.py     transcripts/ + diarization/ + roster.yaml
                                               -> corpus/<video_id>.jsonl       (cleaned, role-labelled turns)
```

Run in order; each stage only needs the previous stage's output directory.

## Setup

```bat
cd D:\fyp\ml\courtroom_corpus
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

`pyannote.audio` needs a free Hugging Face token, set as `HF_TOKEN`, with
access accepted on **all three** of these gated model pages (the pipeline
pulls in the third one as a runtime dependency, not just the two you'd
expect from the pipeline name):

- <https://huggingface.co/pyannote/speaker-diarization-3.1>
- <https://huggingface.co/pyannote/segmentation-3.0>
- <https://huggingface.co/pyannote/speaker-diarization-community-1>

Each gated page asks for a company/university and a website — any real
affiliation and a valid URL (GitHub, LinkedIn, institution homepage) is fine;
it's just pyannote's own contact-list form, unrelated to the pipeline itself.

### FFmpeg: two different builds are needed, for two different tools

- `01_download_audio.py` (via `yt-dlp`) just needs `ffmpeg`/`ffprobe` on
  `PATH` — any build works, including the plain static one from
  `winget install Gyan.FFmpeg`.
- `03_diarize.py` (via `pyannote.audio`'s `torchcodec` audio backend) needs
  the **shared** build specifically (separate `avcodec`/`avformat`/`avutil`
  DLLs, not statically linked into the exe). Static-only FFmpeg on `PATH`
  fails with `RuntimeError: Could not load libtorchcodec`. Install
  `winget install Gyan.FFmpeg.Shared` (or download
  `ffmpeg-<version>-full_build-shared.zip` directly if winget stalls) and put
  its `bin/` directory on `PATH` before running `03_diarize.py`.

### pyannote.audio 4.x API notes

If you're following older pyannote.audio examples online, two things changed
in 4.0.7 (the version `requirements.txt` currently pulls):

- `Pipeline.from_pretrained(..., token=...)`, not `use_auth_token=...`.
- `pipeline(audio_path)` returns a `DiarizeOutput` wrapper, not an
  `Annotation` directly — get the actual annotation via
  `output.speaker_diarization`, then call `.itertracks(yield_label=True)` on
  that.

## Output schema (`corpus/<video_id>.jsonl`)

```json
{
  "video_id": "abc123",
  "case_context": "26th Amendment challenge, full bench",
  "speaker_role": "counsel_petitioner",
  "speaker_label": "SPEAKER_02",
  "turn_index": 14,
  "start": 812.4,
  "end": 838.1,
  "language": "en",
  "text": "My Lord, the submission is that ..."
}
```

`speaker_role` is only as correct as the roster you provide in
`04_clean_format.py` — it is never inferred automatically.

## Kaggle GPU run (full playlist, 2026-10-04)

The team decided to process the whole @SCPProceedings playlist (73 hearings, 175 h; `playlist_survey.json`)
one video at a time on a free Kaggle GPU, instead of the laptop CPU. Tooling in `kaggle/`:

- `kaggle/courtroom_corpus_gpu.py`: the GPU job. Whisper `large-v3` on two T4s (same 20 s windows and
  per-window language detection as `02_transcribe.py`, limited to en/ur/ar because Whisper drifted to Bengali
  on Urdu speech) + pyannote `speaker-diarization-3.1` (as `03_diarize.py`). Pyannote's gated models come from
  the private Kaggle dataset `nq-courtroom-models`, so no Hugging Face token is needed in the cloud.
- `kaggle/run_batches.py`: downloads each hearing on the laptop (YouTube blocks Kaggle's servers), shrinks it
  to 16 kHz mono Opus, uploads batches as the private dataset `nq-courtroom-audio`, runs the job, collects the
  results and records every hearing in `kaggle_out/ledger.json`. Restartable; finished hearings are skipped.
- Output: `kaggle_out/transcripts/<id>.json` and `kaggle_out/diarization/<id>.json`, same format as
  `transcripts/` and `diarization/`. Result: 73/73 hearings, 175 h of audio, 108,681 transcript segments,
  95,606 speaker turns, about 8x real time on 2 x T4.
- Known limits: English legal terms spoken inside Urdu are written in Urdu script; speaker roles still need
  the per-hearing roster in `04_clean_format.py` (never inferred).
