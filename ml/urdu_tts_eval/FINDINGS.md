# Urdu speech for the courtroom: MMS-TTS test (2026-10-04)

Piper, the courtroom's TTS, has no Urdu voice, so Urdu lines are text-only. This tested Meta MMS-TTS
(`facebook/mms-tts-urd-script_arabic`, VITS, CC-BY-NC 4.0) on the laptop CPU with eight courtroom lines
(`mms_urdu_test.py`; audio in `samples/`, numbers in `samples/results.json`).

## Results
- Runs on CPU: about real time (0.7 to 1.8 s of synthesis per second of speech); model load 35 s. Reads Urdu
  script directly (no romanisation).
- Intelligibility, checked by transcribing each clip back with Whisper `small` (character difference, 0 = identical;
  Whisper's own Urdu errors are included): mean 0.13. Short, common sentences 0.06 (court rise, counsel invitation,
  judgment), argument/witness/legal reference 0.12 to 0.13.
- Numerals fail ("247/2026" heard as nonsense): numbers must be written in words before synthesis.
- Proper nouns and rarer words are weaker ("احمد خان" heard as "اہنق خان", "سرکار" as "سکا").
- The model drops `۔ ، !`, the izafat zer `ِ` and `/` silently: no pauses at sentence ends unless text is split
  into sentences and joined with short silences.

## Open
- A native speaker must listen to `samples/` and judge naturalness and pronunciation (not measurable here).
- If accepted: add it to the simulation service's `/voice/tts` for Urdu, with sentence splitting (pauses) and
  numbers-to-words; keep it labelled as synthetic speech. Non-commercial licence only.
