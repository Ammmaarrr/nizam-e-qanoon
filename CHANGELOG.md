# Changelog — Nizam-e-Qanoon

Versioning: `MAJOR.MINOR.PATCH` — MAJOR = a new Aim/subsystem becomes usable end to end, MINOR = a feature slice, PATCH = fixes and measurement. Versions below map to git commits; work found only in Codex chats (no commit yet) is under **Unreleased**. Sources: `git log` (21 commits, 2026-08-16 → 2026-10-05) and a full read of the 31 Codex chats for `D:\fyp` (Aug–Sep 2026). Dates for Codex-only work are inferred from artifact names; the transcripts carry no timestamps.

To cut a release: update this file, commit, then `git tag -a vX.Y.Z -m "..." <commit>`. Tags v0.1.0, v0.4.0-v0.9.0 exist locally (not pushed).

## Unreleased

- 2026-11-06: first courtroom style fine-tune run on Kaggle (`ml/courtroom_corpus/kaggle/run_finetune.py`): Qwen3-4B QLoRA, held-out perplexity 56.6 -> 12.3, qualitative results mixed (see `finetune_compare_report.md`).
- 2026-11-06: courtroom style fine-tuning pipeline: `08_auto_roles.py` (speaker role labelling), `04_clean_format.py` reads `kaggle_out/` + auto roster, `09_build_sft.py` (3,983 chat examples; strict roles from two independent blind AI reviews, `roles_reviewed.json`), `ml/training/train_courtroom_lora.py` (QLoRA, Qwen3-4B; dry-run only, not yet trained). (Codex work not yet in a commit — verify against `git status` before tagging)
- **Unity QA bridge:** `unity-visual-qa` skill + file-queue MCP bridge (Unity, Blender, Meshy); `tools/pipeline_monitor.py` with hash-chained runtime logs; QA incident memory in the Obsidian vault (raw → wiki → output).
- **Courtroom visuals:** Blender-authored Lahore High Court room, civic-look materials/lighting, window parallax, per-asset LOD groups, shared desk mesh, texture-repetition fixes, camera presets + zoom slider, "grand room" 22 × 28 × 10.2 m, flag rebuilt, spectators/clerk, case-file UI, button tutorial.
- **Fixes:** side-wall bug (preview tool hijacked gameplay camera → `CourtroomVisualCapture.cs` now uses a temporary camera), input-lock race, desk obstacles, judge facing, initial-connection Retry, saved transcripts, appellate scorecard in Unity.
- **Tests at last report:** backend 64, Unity EditMode 36 (latest 21 in an earlier chat), PlayMode 45.
- **Known open:** stable 30 FPS at 1080p never reached (Editor ~12–24 FPS; ~25 rejected optimisation experiments logged in `BlenderProject/QA/`); no lip-sync (characters have no shape keys/jaw bones); legal packet sign-off, blinded held-out rating and user study still pending (`simulation/VERIFICATION.md`).

## 0.9.0 — 2026-10-05 · Urdu voice
- `86600b5` ElevenLabs wired as Urdu voice for `/voice/tts`; Piper stays for English.
- `de296ab` ElevenLabs vs MMS-TTS comparison (ElevenLabs more intelligible).
- `dd14b50` MMS-TTS (urd) CPU test.

## 0.8.0 — 2026-10-03/04 · Courtroom corpus
- `fc3d0ea` Full @SCPProceedings playlist transcribed + diarized on Kaggle GPU (73/73 hearings, 175 h).
- `cd6ac7a` Whisper large-v3 on two T4s + pyannote, batch loop with ledger.

## 0.7.0 — 2026-09-27 → 10-02 · Case diary and user cases (Aim 10)
- `e9976e1` Real client cases never reach a cloud model, even on free Gemini tier.
- `fdb1db6` User-built practice cases: builder, upload drafting, Unity Choose Case (step 6).
- `9d43b62` Unity Case Diary panel; appeals run on the diary (step 5).
- `8fa329f` Issue record, bench notes, rule-based verdict (steps 3–4).
- `fab9378` Argument register and concessions (step 2).
- `d2a8480` Case diary: multi-hearing memory, adjourn/resume.
- `ec7f177` Qalb review tool dropped; NLLB-200 stays the translator.

## 0.6.0 — 2026-09-24 → 09-27 · Courtroom scene overhaul
- `2282c73` Texture padding, advocate recolour, bevelled joinery, rim lights, closer speaker cameras.
- `3e8ca77`, `a46149e`, `d189319` Urdu labels, opening-of-court cinematic, judge portrait/flag.
- `6a861bf` Tripo Humanoid cast, Pakistani court dressing, bilingual UI.
- `544b05e` Courtroom hearing corpus pipeline (transcribe, diarize, translate, report).

## 0.5.0 — 2026-08-28 · Unity courtroom
- `3e2f5b2` Unity trial with local voice loop (faster-whisper + Piper), `/voice/*` routes, backend-authoritative trial mode.

## 0.4.0 — 2026-08-18 · Aim 10 simulation
- `ed3aab5` Simulation service (port 8100), evaluation harness, Flutter app; frozen `judge_v0`/`judge_v1`, closed authority packet, Ollama + scripted modes. Android and Windows builds worked.

## 0.1.0 — 2026-08-16 · Scaffolding
- `eb5eb8c` Initial commit: backend, mobile, ml, data scaffolding.

(0.2–0.3 left unused: the repo had no intermediate releases.)
