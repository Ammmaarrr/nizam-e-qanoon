# Verification status

Last checked: 2026-08-18.

## Passed

- `python -m pytest service/tests -q`: 23 tests passed.
- `python verify.py`: packet, probe cardinality, scope cuts, assets, and platform-scaffolding checks passed.
- `flutter analyze` from `courtroom_app`: no issues.
- `flutter test` from `courtroom_app`: 11 tests passed, covering the five-round appellant and State-side paths, State-before-rebuttal ordering, pre-rebuttal Retry, response-schema failures, scorecard mapping, and readiness failure visibility.
- `flutter build apk --debug` from `courtroom_app`: passed after Gradle installed a valid NDK; `build/app/outputs/flutter-apk/app-debug.apk` was produced.
- Native Windows fallback: CMake/Ninja configured and built `runner/courtroom_app.exe` using the installed MSVC 19.43 compiler, then installed the Flutter engine DLL, ICU data, and assets. A five-second launch check passed. This is a real native build path, not a scripted substitute.
- Google AI Studio readiness: `gemini-3.6-flash` reported ready in temporary development mode.
- Live Google judge request: HTTP contract, structured response, packet citation, provider metadata, and visible live mode passed.
- Live Google scorecard: exact student transcript quotations and closed authority/record references passed.
- Scripted five-round black-box HTTP flow: passed with the required `SCRIPTED DEMONSTRATION - NOT LIVE AI` label.
- Ollama: `qwen3:4b` is installed under `D:\ollama-models`; a basic generation passed; frozen digest is `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.
- Frozen-request development check: five successful identical requests per judge version are retained. Both versions produced one cold variant followed by four byte-identical warmed responses. Prompt/config/packet hashes and dirty-worktree disclosure are recorded per row.
- Live Ollama full-session smoke: all five judge turns, the round-four State turn, and the scorecard returned HTTP 200 at the frozen digest. The retained artifact has seven calls and 11 transcript turns; its packet-rendered, non-interrogative State submission is turn 6 and precedes the appellant's rebuttal at turn 7. It also contains an exact student quote and a closed packet reference. It is explicitly development-only and not baseline-eligible.
- State grounding boundary: Ollama selects one enum-constrained argument ID; the server displays only the corresponding packet-authored submission and citations. Two earlier free-form State grounding failures are retained rather than overwritten.
- Held-out gate integrity: the probe runner delegates reviewer approval to the shared strict parser; the blank `Yes / No` template is rejected and cannot write a held-out artifact.
- Source rescue: the OneDrive source hashes were unchanged after copying, and the read-only legacy snapshots are retained under `prototype/`.

## External gates still open

- Legal packet approval is pending in `legal/cases/ahmed_appeal/reviewer_signoff.md`. Baseline and held-out evaluation must not proceed before approval.
- Two independent legally trained ratings, adjudication, agreement, Cohen's kappa, and final v0/v1 metrics are pending.
- Formative evaluation with approximately five target users and one faculty member or practitioner is pending.
- Flutter CLI still reports the cancelled Visual Studio 2022 installation as incomplete, so `flutter build windows` itself remains unavailable. The installed MSVC compiler and CMake/Ninja successfully built and launched the same Windows runner directly; completing the installer remains recommended to restore the normal Flutter CLI path.

No pending result is replaced by fabricated data. The implementation is an educational research prototype, not legal advice or a validated examination tool.
