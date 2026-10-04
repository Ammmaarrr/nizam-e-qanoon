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

## ElevenLabs comparison (2026-10-05)

User feedback on MMS-TTS: understandable but accented, "like a Pashto speaker struggling with Urdu." Tested
ElevenLabs (`eleven_multilingual_v2`, user's own creator-plan account; key read at runtime from their
HACKAT project `.env`, never committed) on the same eight lines, numerals spelled out as words this time
(`elevenlabs_urdu_test.py`; audio in `samples_elevenlabs/`, numbers in `samples_elevenlabs/results.json`).

| | MMS-TTS | ElevenLabs |
|---|---|---|
| Mean Whisper round-trip character difference | 0.13 | **0.05** |
| Numerals as digits ("247/2026") | fails, nonsense | not tested (spelled out instead, see below) |
| Numerals spelled out as words | not tested | 0.05, correct |
| Speed on CPU | ~real time, local | ~1.5 s per line, cloud API |
| Cost | free (CC-BY-NC 4.0) | user's existing paid account; 538 characters used this test |
| Accent (user's own ears) | noticeably non-native | pending user/native-speaker listen on `samples_elevenlabs/` |

Whisper round-trip alone does not capture accent, so the deciding factor is still a listen to
`samples_elevenlabs/*.mp3`. Numbers must still be spelled out as words for either engine; ElevenLabs was
only tested with words.

## Open
- Listen to `samples_elevenlabs/*.mp3` (or have a native speaker) and compare to `samples/*.wav` (MMS) for
  accent and naturalness — this is what the character-difference numbers above cannot show.
- If ElevenLabs is accepted: the simulation's `/voice/tts` would need a per-request ElevenLabs call (not
  bundled, unlike Piper/MMS), a real API key in `simulation/service/.env` (never the repo), a numbers-to-words
  step, and usage tracked against the one-month creator-plan quota.
