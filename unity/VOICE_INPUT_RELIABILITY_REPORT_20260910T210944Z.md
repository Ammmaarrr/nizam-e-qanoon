# QA — Voice & input reliability (courtroom simulation)

**Date:** 2026-09-10 (stamp `20260910T210944Z`) · Sonnet 5 · parallel to Codex.

## 1. Isolation & baseline

| | |
|---|---|
| Worktree | `D:/fyp-worktrees/voice-input` |
| Branch | `qa/voice-input` (off `3e2f5b2`) |
| Baseline | commit `3e2f5b2` **+ working-tree overlay of the main checkout's uncommitted voice/input files, captured 2026-09-10T21:09:44Z** — `CourtroomVoiceController.cs`, `CourtroomAudioManager.cs`, `VoiceContracts.cs`, `CourtroomPresentation.cs`, `CourtroomEventDispatcher.cs`, `CourtroomTrialController.cs`, `unity/Assets/Tests/**`, and `simulation/service/**` (so `pytest` runs against current code). The committed `3e2f5b2` copies are stale and were **not** used as the baseline. |
| Main checkout | not modified. No services restarted. Unity editor not touched; its lock not removed. Nothing merged. `.env` not modified. |
| Line endings | Codex's working copy of `CourtroomVoiceController.cs` has mixed CRLF/LF (CRLF added into an LF file). The patch below and the worktree copy are LF-normalised so the semantic diff is readable — **match your file's convention when integrating.** |

## 2. Existing fixes confirmed present (not duplicated)

Traced in `CourtroomVoiceController.cs` + `CourtroomEventDispatcherTests.cs`:

| Prior fix | Where | Test |
|---|---|---|
| queue-wide speaking state (no per-line unlock) | `SpeakQueued` owns `IsNpcSpeaking` | `QueuedVoiceFailuresKeepInputLockedUntilEveryLineFinishes` |
| stale transcript vs typing / turn change | `Transcribe` checks `transcriptionRequest`, `DraftRevision`, `IsPlayerTurn` | `DelayedTranscriptionPreservesEditedDraftAndCompletedTurn` |
| recording clip cleanup / owned-mic stop | `ReleaseRecording` in `OnDestroy` + `EndRecording` `finally` | `RecordingClipIsReleasedOnCleanupAndSceneObjectDestruction` |
| turn-loss / disable cancels recording | `Update` `!IsPlayerTurn` branch, `OnDisable` | `RecordingStopsWhenTurnEndsOrControllerIsDisabled` |
| recording duration limit & early interruption | `ObserveRecording` / `EndRecording(samples)` | `RecordingCompletionPreservesFullAndInterruptedAudio` |
| playback timing at pitch / paused time | `while (audioManager.IsVoicePlaying)` | `VoiceWaitsForPlaybackAtChangedPitchWithPausedGameTime` |
| downloaded speech-clip ownership | `activeSpeechClip` + `ReleaseSpeechClip` | `DestroyedVoiceControllerReleasesItsSpeechClip` |
| UI/world click blocking, keyboard panel nav | `CourtroomPresentation` nav (`Navigation.Mode.Explicit`, Tab) | `KeyboardFocusStaysInPanelsAndRestoresMenuSelection` |
| server STT/TTS: disabled/oversize/empty/malformed | `simulation/service/app/voice.py` | `test_api.py::test_voice_*` (6 pass, run here) |

## 3. Failure cases investigated (Step 3)

| Case | Finding |
|---|---|
| Mic permission denied / no device | Desktop (Windows target) has **no** permission gate (`#if UNITY_ANDROID…` excludes standalone) — acceptable (OS-level). `Microphone.devices` empty → clear status. **Defect B:** `Microphone.Start` was unguarded — throws `ArgumentException` if the device disappears between the `devices` query and the call; the coroutine then dies silently with a stale status. |
| Recording interrupted / duration limit | Covered by `ObserveRecording`/`RecordingCompletion…`. No new defect. |
| Typing while transcription pending | Covered — `DraftRevision` guard. `input.onValueChanged` bumps `DraftRevision`. No new defect. |
| Turn change / scene exit / disable **during recording** | Covered (`Update`, `OnDisable`→`ReleaseRecording`). |
| Turn change / scene exit / disable **during NPC playback** | **Defect A (serious).** `OnDisable` did **not** stop court speech: it left `IsNpcSpeaking` stuck `true` (coroutine killed before it clears it on `SetActive(false)`), the `AudioSource` still playing (it lives on the shared `CourtroomAudioManager`, not this GameObject), `activeSpeechClip` leaked, and `npcSpeechQueue` retained events. On re-enable `IsPlayerTurn` stays `false` forever — the player can never take their turn. `OnDestroy` handled destroy; disable/deactivate was not handled. |
| Empty transcription | Handled end-to-end: server returns `{"text":""}` / 422; client maps to "No speech detected" + type fallback. |
| Service timeout / unavailable | `UnityWebRequest.timeout = config.timeoutSeconds`; `stt == null` → "not configured"; failure → "could not reach the service". Handled. **Follow-up D** below. |
| Repeated Speak clicks / overlapping speech | `BeginRecordingWhenPermitted` re-checks `IsRecording` right before `Microphone.Start`; coroutines run sequentially so a double-click cannot open two devices. NPC speech is serialised by `npcSpeechQueue` + the `IsNpcSpeaking` gate. No defect. |
| Keyboard access to Speak / Submit / cancel / retry | `CourtroomPresentation` wires `voice.onClick`→`ToggleRecording` (Speak) and `submit.onClick`; both are `Button`s inside the keyboard-nav scope (`Navigation.Mode.Explicit`, Tab/Shift+Tab, Esc). Cancel = press Speak again (Stop); retry = press Speak again. No separate controls, no defect — physical Tab-reachability is on the checklist. |

## 4. Fixes made (isolated worktree)

`unity/Assets/Scripts/CourtroomVoiceController.cs` — 7 small hunks (`unity/VOICE_INPUT_FIX.patch`):

**Defect A — abandon court speech on disable/deactivate**
- new `StopNpcSpeech()`: clears `npcSpeechQueue`, `ReleaseSpeechClip()` (stops the shared voice channel + destroys the clip), `IsNpcSpeaking = false`, stops the interaction stopwatch.
- `OnDisable` and `OnDestroy` both call it (`OnDestroy` previously called only `ReleaseSpeechClip`).
- `OnCourtroomEvent`: ignore court speech events while `!isActiveAndEnabled` (was: enqueue + `StartCoroutine` on a disabled behaviour).
- `SpeakQueued`: loop while `isActiveAndEnabled && queue.Count > 0` (was: `queue.Count > 0`).
- `Speak`: after the TTS await, `if (!isActiveAndEnabled) { ReleaseSpeechClip(); yield break; }` before playback.

**Defect B — guard `Microphone.Start`**
- `try { Microphone.Start(...) } catch (Exception e) { recording = null; Diagnostics = … }`; `if (!IsRecording) microphone = null;`. The existing status line already shows "Could not start the microphone…" when `!IsRecording`.

No UI redesign, no rendering change, no backend/provider/scoring change.

## 5. Regression tests added

`unity/Assets/Tests/PlayMode/CourtroomVoiceReliabilityTests.cs` (+ `.meta`), PlayMode, synthetic audio only:

- **`DisablingControllerDuringCourtSpeechStopsAudioAndClearsSpeakingState`** — dispatch a `JudgeSpeak`, wait until `IsNpcSpeaking && audioManager.IsVoicePlaying`, set `voice.enabled = false`; assert `IsNpcSpeaking == false`, `IsVoicePlaying == false`, `npcSpeechQueue` empty, synthesis clip destroyed, and `IsPlayerTurn == true` after re-enable.
- **`CourtSpeechEventsWhileDisabledAreIgnoredWithoutError`** — with `voice.enabled = false`, dispatching a court line does not queue speech and does not throw.

Defect B is **not unit-testable** — `UnityEngine.Microphone` is a non-mockable static API; the existing suite only ever drives the post-`Microphone.Start` path via reflection. It is on the physical checklist.

## 6. Verification

**Run here (isolated):**
- `python -m pytest simulation/service/tests/test_api.py -k "voice or monitor"` → **6 passed** (server STT/TTS contract, disabled/oversize/empty, monitor voice events).
- C# reviewed by hand; brace-balanced; changes follow existing patterns (`isActiveAndEnabled` guards, `ReleaseSpeechClip` reuse). No Unity compiler available outside the editor.

**Pending — needs the Unity editor (in use by Codex); do not open a second instance:**

Run PlayMode: `NizamEQanoon.Unity.PlayModeTests`
- new: `CourtroomVoiceReliabilityTests.DisablingControllerDuringCourtSpeechStopsAudioAndClearsSpeakingState`
- new: `CourtroomVoiceReliabilityTests.CourtSpeechEventsWhileDisabledAreIgnoredWithoutError`
- regression (must stay green): `QueuedVoiceFailuresKeepInputLockedUntilEveryLineFinishes`, `DelayedTranscriptionPreservesEditedDraftAndCompletedTurn`, `RecordingStopsWhenTurnEndsOrControllerIsDisabled`, `RecordingCompletionPreservesFullAndInterruptedAudio`, `RecordingClipIsReleasedOnCleanupAndSceneObjectDestruction`, `VoiceWaitsForPlaybackAtChangedPitchWithPausedGameTime`, `DestroyedVoiceControllerReleasesItsSpeechClip`, `KeyboardFocusStaysInPanelsAndRestoresMenuSelection`

Run EditMode: `NizamEQanoon.Unity.EditModeTests` — `VoiceConfigTests` (no change expected).

Procedure: from repo root, `git apply --ignore-whitespace unity/VOICE_INPUT_FIX.patch` (plain
`git apply` fails only on the CRLF/LF mismatch — the hunks are correct; or copy the worktree's
`CourtroomVoiceController.cs`). Let Unity import `CourtroomVoiceReliabilityTests.cs`, then
Test Runner → PlayMode → run the list above. Expect prior count + 2.

## 7. Follow-ups (not fixed — need contract change or bigger scope)

- **D (highest impact): `config.timeoutSeconds` is overloaded.** It is the max recording length **and** the STT/TTS `UnityWebRequest.timeout`. A full-length recording (default 20 s) then gets ≤20 s to transcribe; with a cold Whisper model (~5.8 s load, per `VOICE_TEST_SET.md`) a long utterance can exceed it and surface as "could not reach the service" though nothing failed. Fix: split `VoiceConfig` into `recordingSeconds` and `requestTimeoutSeconds` (+ `VoiceConfig.json`, `NQ_UNITY_*` env, `VoiceConfigTests`). Deferred because it changes the config contract Codex may be editing.
- **C: stale status on a late-transcript turn change.** `Transcribe` drops a late transcript on `!IsPlayerTurn` but sets only `Diagnostics`; the user-facing status stays "Transcribing your submission?". One line: also `presentation.SetVoiceStatus("The court's turn changed before transcription finished. You can type your response.")` on that sub-branch. Low risk; left out to keep this pass minimal.
- **Server bad-audio mapping:** a small non-empty non-WAV body makes `voice.py` `transcribe` raise → HTTP 503 "Speech recognition is unavailable" (reads as connectivity). Consider mapping decode failures to 422 like the empty case.

## 8. Physical acceptance checklist (hardware — for a human, not automatable)

Configure server STT/TTS, launch the simulation, reach a player turn.

1. **Mic present, happy path:** press **Speak**, talk ≥1 s, press **Stop & transcribe**; transcript appears, review, **Submit**; judge reply + camera + animation + subtitle + TTS play in order.
2. **No mic / unplugged:** with no microphone (or unplug it just before pressing Speak), press **Speak** → status reads "No microphone was found…" or "Could not start the microphone…"; typing still works; app does not hang.
3. **Permission denied (Windows Settings → Privacy → Microphone off):** press **Speak** → a player-facing message, text fallback intact, no stuck "Transcribing…".
4. **Disconnect network during transcription:** press Speak, talk, Stop; pull network → status "could not reach the service"; retry after reconnect works.
5. **Turn changes mid-recording / mid-playback:** start recording, then let the court take the turn (or toggle the voice HUD off) → recording cancels with a message; if court audio was playing it stops, and your turn is available afterwards (this is Defect A).
6. **Repeated Speak:** click Speak/Stop rapidly several times → only one recording session, no overlapping audio, no console errors.
7. **Speaker/output:** confirm judge/witness/lawyer lines are audible on the Windows output device; toggling **Voice volume** in Settings takes effect.
8. **Keyboard only (no mouse):** Tab/Shift+Tab reaches **Speak**, **Stop & transcribe**, the draft field, and **Submit** inside the hearing panel; Enter/Space activates the focused control; Esc closes the panel; focus stays trapped in the open panel.
9. **Urdu / Roman Urdu / Pakistani English:** out of scope here — see `unity/VOICE_TEST_SET.md` (still `pending microphone trial`).

## 9. Handover

- Branch `qa/voice-input` @ `D:/fyp-worktrees/voice-input`.
- Reviewable: `unity/VOICE_INPUT_FIX.patch` (7 hunks vs Codex's current `CourtroomVoiceController.cs`, LF-normalised) + `unity/Assets/Tests/PlayMode/CourtroomVoiceReliabilityTests.cs` (whole new file) + `.meta`.
- Commits on the branch below (baseline snapshot + fix + tests + this report).
- **Not merged. Game rating not raised. Overall goal not marked complete.** Unity test execution pending (editor in use).
