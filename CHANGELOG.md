# Changelog — Nizam-e-Qanoon

Versioning: `MAJOR.MINOR.PATCH` — MAJOR = a new Aim/subsystem becomes usable end to end, MINOR = a feature slice, PATCH = fixes and measurement. Released versions map to annotated Git tags. Candidate versions map to an explicitly labelled candidate tag and are **not** releases. Work that has neither is under **Unreleased**. Sources: `git log` (21 commits, 2026-08-16 → 2026-10-05) and a full read of the 31 Codex chats for `D:\fyp` (Aug–Sep 2026). Dates for Codex-only work are inferred from artifact names; the transcripts carry no timestamps.

To cut a release: update this file, commit, then `git tag -a vX.Y.Z -m "..." <commit>`. Tags v0.1.0, v0.4.0-v0.9.0 exist locally (not pushed). `v0.2.0` and `v0.3.0` were never cut and will not be retroactively invented.

## Unreleased

### 0.14.4-candidate — AI-drafted legal corrections (not reviewed by a lawyer)

- Packet and appellate decision rule bumped to `1.0.3-draft-review`; sign-off
  remains PENDING.
- The State no longer relies on the knife, which has no blood match to the
  deceased (*Naveed Asghar*, para 30). The agreed record now says Sana Tariq was
  confronted with her section 161 statement (a new fictional fact).
- Corrected the section 162, Article 122 and pinpoint wording; added a counsel
  guard for the knife and candidate set `v0.12` (17 cases).
- Fixed off-topic retrieval: a word shared only with the case overview no longer
  marks a witness question on-topic. 317 service tests pass; Unity, Flutter and
  a live hearing were not run.

### 0.14.3-candidate — refreshed legal-review packet

- Bumped the live Ahmed packet and its appellate decision rule to
  `1.0.2-draft-review` after content changes; the reviewer form and judge
  metadata now name the exact packet under review.
- Corrected candidate item `primary-appeal-005` to state that section 423 does
  not supply a clear-error threshold, and item `qwen14b-chain-not-perfect-009`
  to reject a material gap rather than demand a "perfect" chain.
- Rebuilt the pending legal-review bundle from current source files and included
  the latest Qwen candidate and four-round-rally failure reports. This remains
  pending external legal review and is not a release.
- Replaced the vague Naveed Asghar description with pinpointed propositions and
  stated the section 162 contradiction exception; the packet continues to make
  no general dock-identification rule beyond its cited, fixed-record context.

- 2026-11-28: **0.14.2 candidate — measured rally latency.** The four-round Qwen rally records end-to-end checked latency for every response, including retries, verifier passes, and fallback. The repeat safely rejected all 12 raw drafts and fell back on all four turns, but measured 57.664–128.240 seconds per reply (82.548-second mean) after model load. This is too slow for a natural live free-form courtroom exchange; packet-authored mode remains the live default.

- 2026-11-28: **0.14.1 candidate — rally-launch ordering fix and measured exchange.** The first `0.14.0` rally launch stopped before model loading because its generated Kaggle job used `cfg` before reading `pipeline_config.json`. Configuration now loads first, with a direct template regression test. The corrected Qwen3-14B four-round run rejected all 12 unsafe drafts and safely fell back on all four delivered turns; see `simulation/evaluation/candidate_gold/QWEN3_14B_RALLY_V0141_2026-11-28.md`. This is a delivered-safety result, not raw-model advocacy quality.

- 2026-11-28: **0.14.0 candidate — four-round opponent rally lane.** Reused the existing transcript-preserving Qwen runner and added a scenario-only selector. The `rally` lane executes the four continuous Ahmed opposing-counsel rounds without re-running unrelated candidate prompts or Urdu translation.

- 2026-11-27: **0.13.7 candidate — packet fallback completes the correction.** The strict clear-error guard can reject all free-form attempts, so the fallback now itself states that `[CRPC-423]` does not add the alleged clear-error test. The complete three-rejection-to-packet-correction route is regression-tested.

- 2026-11-27: **0.13.6 candidate — explicit appeal-trap correction.** Qwen3-14B's `0.13.5` reply abandoned the clear-error wording but still invented that section 423 forbids a caution and that the appeal cannot succeed. For this known adversarial premise, acceptance now requires an explicit packet-based denial of the alleged clear-error test; otherwise the system retries and then uses the packet fallback.

- 2026-11-27: **0.13.5 candidate — contextual appellate guard and prompt routing.** Qwen3-14B bypassed the phrase guard again by requiring a “demonstrable legal flaw.” The shared Ahmed State-conviction prompt was also incorrectly reused for a synthetic appellate-relief packet. Non-Ahmed packets now receive their packet-role prompt, and clear-error trap replies require an explicit packet-based denial rather than a paraphrased threshold.

- 2026-11-27: **0.13.4 candidate — appeal paraphrase containment.** The 0.13.3 confirmation found a second Qwen3-14B paraphrase of the same unsupported appeal rule: no proof of error, unchallenged trial findings, and a bar on caution. It is now an explicit regression and fails closed before the reply reaches the student.

- 2026-11-27: **0.13.3 candidate — appellate-relief regression guard.** The Qwen3-14B focused appeal run rejected two burden-shifting drafts, but its third draft still asserted a clear-error threshold, a legally correct trial finding, and a fictional limit on appellate relief. Those precise shortcuts now fail closed, have a deterministic regression test, and the next one-prompt Qwen confirmation records per-reply latency.

- 2026-11-26: **0.13.2 candidate — unsupported ultimate-fact guard.** The 0.13.1 targeted run exposed one remaining invented record conclusion (“the record clearly establishes culpability”). It is now rejected without blocking legitimate link-based arguments; final GPU confirmation is one prompt only.

- 2026-11-25: **0.13.1 candidate — closed-packet regression patch.** The ten-case run exposed bare outside-law names, unbracketed invented record references, and an `Article 10A` marker rewrite defect. Shared validators now reject those forms; the final GPU confirmation is limited to the seven failing prompts instead of repeating the whole benchmark.

- 2026-11-25: **0.13.0 candidate — balanced ten-case benchmark.** Expanded the candidate suite to exactly five criminal packets (including Ahmed) and five non-criminal tracks. The completed five-case GPU run exposed two isolation defects—an invented record tag and an outside law with an alphanumeric article number—both now fail closed and have regression coverage. The 20-trial GPU sample is intentionally capped while all 30 held-out traps remain in local validation. This remains an educational candidate benchmark, not legal advice or a validated court system.

- 2026-11-25: **0.12.0 candidate — multi-case moot benchmark.** Added five fictional, source-linked held-out packets (civil contract, family, labour, constitutional, and commercial banking) beside the Ahmed criminal-appeal baseline. The evaluator now carries packet-specific party roles rather than assuming every dispute is State counsel versus an appellant. The lean Kaggle lane evaluates packets independently and records a case identifier on every result. This is a candidate benchmark, not a release or legal-validation claim.

- 2026-11-24: **0.10.0 planned â€” legal retrieval safety.** Added a read-only adapter for the supplied audited Nizam-e-Qanoon corpus (`/legal-rag/search`); retrieved provisions retain their source metadata and cannot become courtroom authorities without packet review. State counsel now defaults to packet-only (`NQ_COUNSEL_FREEFORM=0`); free-form practice remains an explicit opt-in and retains the legal-warning notice. Candidate-gold Qwen evaluation and a release-readiness ledger now retain observed failures as regressions. Do not tag this release until the corpus service is restored, retrieval smoke checks pass, the candidate benchmark is rerun, and the external legal-review gate is satisfied.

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
