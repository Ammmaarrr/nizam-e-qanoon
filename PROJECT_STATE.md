# PROJECT_STATE — read this first in any new chat

Snapshot built 2026-11-06 from: git history, all 31 Codex chats for this repo, the Claude memory notes, VS Code Copilot chats and the vault. Update the **Left off / Next** sections at the end of each working session; append to `CHANGELOG.md` for releases. Full raw chat archive: `D:\chat-archive\` (outside the repo; contains secrets, never commit it).

## Scope
User owns **Aim 10 only**: the virtual courtroom (`simulation/` service on :8100, `unity/` 3D client, courtroom-side ML in `ml/courtroom_corpus`, `ml/urdu_*`). Corpus, RAG backend, mobile app and statute-QA LoRA belong to teammates. Compute: this laptop + free cloud (Kaggle/Colab). See `CLAUDE.md` and the memory notes in `C:\Users\PC\.claude\projects\d--fyp\memory\`.

## Version
Latest release in `CHANGELOG.md`: **0.9.0** (commit `86600b5`, 2026-10-05, branch `Ammar`). Local tags v0.1.0, v0.4.0-v0.9.0 exist (not pushed). Substantial work is **uncommitted** (see below).

## Where you left off
- **Last Claude work (2–5 Oct 2026):** user-built practice cases (builder, upload drafting, Unity Choose Case); real-client-case guard (never to a cloud model); full @SCPProceedings hearing corpus transcribed + diarized on Kaggle (73/73 hearings, 175 h); Urdu TTS comparison; **ElevenLabs wired as the Urdu voice for `/voice/tts`**, Piper for English; 173 tests passing at that commit.
- **Last Codex work (to 28 Sep 2026):** Unity courtroom visual/UI/perf passes: Blender courtroom, civic-look, window parallax, LODs, camera presets + zoom, grand room (22 × 28 × 10.2 m), flag, spectators/clerk, Retry + saved transcripts, appellate scorecard, case-file UI, button tutorial. Last reported tests: backend 64, Unity EditMode 36, PlayMode 45 (45/45 on 28 Sep).
- **Not done / unresolved:**
  - Stable **30 FPS at 1080p never reached** (Editor roughly 12–24 FPS; ~25 optimisation experiments rejected, log in `BlenderProject/QA/quality-improvement-progress-20260907.md`). HDR/tonemapping is the dominant post-processing cost (accepted). Standalone-build profiling never authorised/verified.
  - **No lip-sync** (characters have no shape keys or jaw bones).
  - Unity **audio unconfirmed** on the user's machine (needs a physical Volume Mixer check).
  - Research gates still pending (`simulation/VERIFICATION.md`): legal-packet reviewer sign-off, blinded held-out v0/v1 rating (kappa), ~5-person formative evaluation.
  - Codex decided to **align Unity with the appellate flow** instead of trial mode; no code was changed for that yet.
  - Uncommitted: much of `unity/`, `BlenderProject/`, `tools/` (pipeline monitor, unity-visual-qa bridge), `obsidian-vault/` restructure, plus teammates' edits in `backend/` and `mobile/` that show as modified on this branch.

## Next plan (assembled from recorded open items — no single plan document existed)
1. **Secure and commit:** rotate the Google AI Studio key that appears in a Codex chat; review `git status`, commit the Unity/tools/vault work in logical commits; tag `v0.1.0`–`v0.9.0` per `CHANGELOG.md`.
2. **Unity performance:** authored LODs / merged desk mesh / material atlas in Blender, then a permitted standalone-build profile; target stable 30 FPS.
3. **Unity ↔ appellate flow:** make appeal mode the default hearing and wire the case diary scorecard into it.
4. **Voice:** confirm Unity audio playback; decide whether Urdu lines go through ElevenLabs only (needs `NQ_ELEVENLABS_API_KEY`, 503 otherwise); native-speaker review of Urdu labels.
5. **Courtroom corpus -> ML (in progress, 2026-11-06):** speaker roles auto-labelled (`ml/courtroom_corpus/08_auto_roles.py`), corpus rebuilt (7,474 turns) and 3,983 chat examples (strict roles: two blind AI reviews agree at confidence >=2, heuristic does not contradict, then a legal-conventions review by Claude on 40 speakers: 35/35; no human lawyer) written to `ml/data/courtroom/`; trainer `ml/training/train_courtroom_lora.py` dry-run verified. **First Kaggle fine-tune DONE (2026-11-06):** held-out perplexity 56.6 -> 12.3, adapter in `ml/models/courtroom_style/adapter` (git-ignored); style is closer to real hearings but replies are noisy/short/repetitive (see `ml/courtroom_corpus/finetune_compare_report.md`). Served in Ollama as `nq-courtroom-style` (see README, `ml/training/lora_to_gguf.py`). **Probe read-through on GPU (2026-11-07): the plain Qwen3-4B is the better judge; the tuned adapter wanders, yields and invents authorities, so it is NOT used by the simulation** (see README, `probe_style_report_v1.md`). A second run (`v2_all`: all languages, LR 5e-5) was launched on Kaggle. **Opposing-lawyer test (13 awkward scenarios, `counsel_report_v1.md`): grounded plain Qwen3-4B is a usable State counsel, the adapter fails everywhere.** **AI lawyer solved by grounding, not fine-tuning: `simulation/service/app/counsel.py` + `POST /session/counsel` (retrieve/alert/generate/check/retry/fallback), 0 fabricated authorities on the 13 scenarios.** **Next:** use the corpus as style examples for the grounded `judge_v1` prompt, or retrain with case-packet-grounded prompts. Style only; rules decide verdicts. Urdu-script turns are noisy (see README).
6. **Research gates:** get the legal reviewer sign-off, then run the held-out v0/v1 evaluation and the user study.

## Where the history lives
| What | Where |
|---|---|
| Releases | `CHANGELOG.md`, git log |
| Codex chats (raw) | `C:\Users\PC\.codex\sessions\2026\…`, index in `state_5.sqlite` |
| Codex digests | `D:\chat-archive\codex-digests\` |
| Copilot chats (Aug–Sep) | `D:\chat-archive\readable\` |
| Claude memory/plans | `D:\chat-archive\claude-memory-plans\` |
| Other projects' Claude chats (genai-assignment, hand-cricket, msf, waevsync) | `D:\chat-archive\claude-projects\` — none concern this project |
| Lost for good | Claude Code sessions before ~7 Oct 2026 for this repo (auto-deleted after 30 days). Retention is now set to 36500 days in `~/.claude/settings.json`. Forensic recovery tried 2026-11-06 and failed: raw free-space carve of C: (13.28 GB, 0 chat lines; NVMe SSD with TRIM zeroes freed blocks) and the only restore point/shadow copy (05:39 on 6 Nov) postdates the deletion. Tools kept in `D:\chat-archive\recover\`. |
