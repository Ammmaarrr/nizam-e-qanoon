# Completion audit

Audit date: 2026-08-18

This audit compares the current worktree with the complete Aim 10 objective. A passing local test is not treated as evidence for a human-review or native-build requirement.

## Definition of done

| Requirement | Status | Current evidence | Missing evidence |
|---|---|---|---|
| Windows application completes the appeal end to end | **Verified locally** | `courtroom_app/test/widget_test.dart` completes both user-side five-round paths, calls State counsel only for an appellant user, orders it before the appellant's round-four rebuttal, obtains a scorecard, and passes. `flutter analyze` is clean. The native runner was configured and built with installed MSVC+CMake/Ninja, bundled with Flutter assets, and remained alive during a five-second launch check. | Flutter CLI still rejects the cancelled Visual Studio registration, so the normal `flutter build windows` command remains unavailable; this does not invalidate the direct native build evidence. |
| Every displayed authority traces to the approved packet | **Gate pending** | `service/app/packet.py` rejects unknown markers and free-form citations, canonicalizes only approved reporter citations and packet-owned aliases, and derives response citations from the packet. Packet-boundary tests pass. | `reviewer_signoff.md` still says `PENDING`; the packet is not yet legally approved. |
| Opposing counsel never cross-examines the student as a witness | **Verified locally** | The UI has five appellate rounds without objections or witness examination. The live model selects an enum-constrained packet argument and the server renders a submission containing no question. The full-flow Flutter test records one State submission before the appellant's round-four rebuttal only. |
| Model failure is visible and never silently substituted | **Verified locally** | `test_live_failure_is_visible_and_never_scripted` proves an Ollama failure returns HTTP 503 without scripted text. Flutter preserves the transcript and exposes an error/Retry path; its partial-round retry test passes without duplicating State counsel. |
| `judge_v0` and `judge_v1` are frozen and reproducible | **Verified locally** | `evaluation/FREEZE_MANIFEST.json` pins prompt, config, packet, model, and digest hashes. Each final JSONL contains five successful identical requests. Both versions retained one cold variant followed by four byte-identical warmed responses. `verify.py` checks the manifest and retained artifacts. |
| Held-out responses blindly reviewed by two legal raters | **Incomplete hard gate** | The 16 held-out probes, blind exporter, frozen rubric, rating template, and analysis script exist. The runner enforces legal approval. | No held-out run, two completed independent rating sheets, or adjudication record exists. Held-out execution is intentionally prohibited until legal approval. |
| Sycophancy and rigidity reported together | **Incomplete hard gate** | Both metrics and denominators are predeclared in `METHODOLOGY.md` and `evaluation/rubric.yaml`; `RESULTS.md` contains the final table structure. | Values remain `pending` until blinded held-out ratings and adjudication exist. |
| Feedback cites exact transcript moments and approved sources | **Gate pending** | The scorecard endpoint rejects non-verbatim student quotations and references outside the packet/closed record. The final live Ollama smoke artifact contains an exact student quote and `SC-NAVEED-2021`. | Legal packet approval remains pending; final live-session evidence cannot satisfy “approved sources” before that gate. |
| Final framing is educational research, not legal advice or institutional validation | **Verified locally** | The app and `README.md`, `METHODOLOGY.md`, `RESULTS.md`, and `LIMITATIONS.md` use the required framing and disclaimers. |

## Four-week workstream audit

### Week 1

- Prototype snapshots, active Flutter app, assets, Windows scaffold, and Android scaffold are present. The OneDrive source was not modified.
- Root ignore rules cover `.env`, virtual environments, local model storage, and voice/model artifacts; the temporary Google key occurs only in ignored `service/.env`.
- The appellate scenario, terminology, five rounds, fixed packet, exact Ollama digest, and truthful FastAPI health/readiness endpoints are implemented.
- Legal reviewer approval remains incomplete. The direct MSVC+CMake/Ninja native Windows build and launch check are complete; only the normal `flutter build windows` CLI path remains unavailable until the cancelled Visual Studio registration is repaired.

### Week 2

- Typed Ollama, Google-temporary, and explicitly labelled scripted clients are implemented without automatic fallback.
- Every judge request includes the case, side, round, record, issues, burdens, transcript, packet version, and prompt version. State counsel uses a smaller closed selector payload and displays only packet-authored counterarguments, preventing free-form factual or legal invention.
- Live errors remain errors; Flutter uses bounded requests, a visible degraded state, and Retry.
- Scorecard output requires an exact transcript quote, issue, explanation, closed reference, and concrete improvement.
- Frozen `judge_v0` provenance and five retained runs are present.

### Week 3

- The adaptation and non-comparability to the U.S. study are documented.
- Eight development and sixteen held-out matched probes exist across all four categories and both conditions.
- Sycophancy, rigidity, unsupported-authority, agreement, and kappa calculations are predeclared.
- Development runs and every retry/failure are retained. Held-out responses have not been inspected.

### Week 4

- `judge_v1` implements the standing-burden mechanism and has frozen provenance plus five retained runs.
- The blind-export, two-rater template, adjudication fields, and analysis program are ready.
- The formative user instrument and four-mode demonstration runbook are ready.
- Legal sign-off, held-out generation/rating/adjudication, participant recruitment/data collection, and full demonstration rehearsal remain external work.

## Refreshed commands

```text
python -m pytest service/tests -q        23 passed
python verify.py                         passed
flutter analyze                          no issues
flutter test                             11 passed
python evaluation/run_live_smoke.py      7/7 live Ollama HTTP calls passed; State precedes rebuttal
flutter build windows                    Flutter CLI unavailable: cancelled Visual Studio registration
MSVC+CMake/Ninja Windows build           passed; bundled runner launched successfully
flutter build apk --debug                passed; `app-debug.apk` produced
```

The Android build is not part of the Windows definition of done. The malformed partial NDK directories were quarantined in place, Gradle installed a valid side-by-side NDK, and the debug APK build passed. The app omits Flutter's broken pinned 26.x NDK version under an explicit `ponytail:` ceiling comment until that archive installs cleanly.

## Actions required to finish

1. A Pakistani law faculty member or practising criminal lawyer completes `legal/cases/ahmed_appeal/reviewer_signoff.md` and approves or corrects the packet.
2. Re-freeze hashes if the reviewer requires any correction; otherwise run both frozen versions on the held-out set over HTTP.
3. Produce a blinded export, collect two independent legal rating sheets, adjudicate disagreements, run `evaluation/analyze_ratings.py`, and transfer the results into `RESULTS.md`.
4. Recruit the scoped formative participants, retain consent/identity material outside the repository, and add only an anonymized summary.
5. Optionally repair the cancelled Visual Studio installation from an elevated Administrator PowerShell using the exact command in `README.md`; the installer rejected this non-elevated session with exit code 5007. The direct MSVC+CMake/Ninja build already verifies the Windows runner, but repair restores the normal Flutter CLI workflow.

No held-out labels, legal approval, participant observations, or native-build success may be invented or inferred from the passing local tests.
