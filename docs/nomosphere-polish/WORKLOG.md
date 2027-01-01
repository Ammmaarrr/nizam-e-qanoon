# Work log

Newest at the top. Written only by the builder. See LOOP.md for what to include and what must never be committed.

## 2027-01-01 - Phase 1, round 1 - run 3 (phone proof finished; ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`).

**Owner's four requests**
1. *Portrait bottom still visible behind the top bar.* Cause: the judge's J1 preset does not use `j1look` as its target; `PresetLookAt` re-aims at the judge's head minus a fixed
   0.24 of half the frame height, so moving `j1look` changed nothing (I tried 2.55, 2.4 and 1.5: identical frames). New judge-only offset `FaceHeightOffset` = 0.46
   (other speakers keep 0.24), probe key `j1offset`. Result on the phone: the portrait is fully out of frame, the judge sits clearly above the bench and below the top bar. Files: `after/final/cam-judge-J1-bench.jpg`, `04-court-convenes.jpg`.
2. *After screenshots with the hearing running and the screen awake* (screen timeout set to 30 min), same views as `before`: `phase-1/after/final/` has front page, opening shot, court convenes,
   Judge J1, Judge J2, Full Court Centre, Full Court Side. The "before" set came from the Bilal case and the appeal mode; the after set is the Ahmed Khan trial-practice mode because that is the current default, so the
   text and cast differ slightly, not the camera views. Centre and Side were taken in the calm "Your turn" state (the tutorial panel covers their lower left); those two views are authored, not affected by this change.
3. *Bench close-up to prove the dashes are gone:* `after/final/bench-closeup-no-dashes.jpg`, final build, no probe file except a camera position (`j1pos`, `j1offset`) to get close. The panels and raised side pillars have clean edges, no white dashes. It is dark
   because the camera is close and low; I did not add light for it.
4. *Judge clips re-recorded* in `phase-1/video/after/` (1280x576, 15 s, 4.4 to 4.5 MB): `01-court-convenes-walk-in.mp4`, `02-judge-takes-bench-and-sits.mp4`, `03-judge-seated-speaks-opening-j1.mp4`.
   What they show: the judge walks behind the bench and sits; then, in the new J1 framing, he sits with his head bowed and the mouth still while the bench line plays, then the title card and the cut to counsel. Still wrong in them:
   the mouth never moves (Phase 6), the seat pose sinks him low into the chair and the lap is hidden by the book rests, the first 2 s of clip 01 are the front page.
   **Not re-recorded:** the old clips 02a, 03, 04 (judge idle / speaks after a submission / submit from Full Court Centre). In today's default flow a submission leads to a witness-examination turn, the judge never appears on the J1 camera, and my taps
   on the keyboard and Case File were unreliable, so the clips did not show the judge. The "before" versions of these stay in `phase-1/video/`. The opening sequence is the only time the J1 camera is reliably on the judge.

**Frame rate (second run, final build):** 361 frames in 20 s = 18.0 fps. Same as before Phase 1 (18.1 and 15.0) and the first after run (18.0). No change.

**Tests on the final build:** EditMode 49/49, PlayMode 45/45. Restored the files Unity re-saves (Judge/animation assets, ProjectSettings, fonts) before committing.

**Setup notes.** The phone was connected over wireless debugging through a laptop hotspot (USB and the shared Wi-Fi both failed). I set `ADB_MDNS_AUTO_CONNECT=0` so adb does not list the phone twice. Courtroom service ran in scripted mode.

**Files changed this run:** `CourtroomCameraController.cs` (judge `FaceHeightOffset`, probe `j1offset`); docs and proof files only otherwise.

**Not done or not checked:** the old 02a/03/04 submission clips (see 4); no witness or counsel-standing clip (same reasons as run 1); no desktop (Windows/Editor) screenshot, so I did not check that the judge's 0.46 offset also looks right in the desktop aspect ratio.

**Privacy check:** pictures and clips show the app only. No tokens, addresses or personal data in the files or in this log.

## 2027-01-01 - Phase 1, round 1 - run 2 (code done; phone proof partly missing)

**State:** `turn: builder`, `state: work`. Not handed over yet: see "Not done or not checked".

**Findings A to I.** Confirmed from the code in this run: B (Gamma colour space with HDR grading mode), I.1 (judge platform y 1.71, seat y 2.10, bench top y 2.015),
C's suspects exist (deferred set in code, SMAA High, AO on, no clip planes set). Not yet measured against the FBX geometry: A and I.2 to I.5. They belong to Phases 2 and 3.

**Finding C: cause found on the A07 (one switch at a time, same camera, screenshots in `phase-1/probe/`).**
A build with a diagnostic file (`nq_render_probe.txt` in the app's files folder; absent file = no change) let me flip one suspect per run:
| Switch | White dashes along the bench and panelling |
|---|---|
| baseline | yes |
| ambient occlusion off | still there |
| SMAA off | still there |
| near 0.5 / far 300 | still there |
| all post-processing off | still there |
| shadows off | still there |
| hide authored dais renderers | still there |
| hide the remodelled bench | gone (authored bench underneath is clean) |
| forward instead of deferred | cannot judge: the room goes almost black (per-pixel light limit) |
| normal map off only / gloss 0.3 only | still there |
| **bevel 0 on the wood boxes** | **mostly gone** |
| bevel 0 + normal map off + gloss 0.3 | cleanest |
Cause: `WoodBox` builds 8 mm bevelled edges so joinery "catches light". On the A07 (1600x720, deferred, so no MSAA) each bevel strip is thinner than a pixel and
breaks into white dashes. The desktop capture is higher resolution, which is why it looked clean there. It is not z-fighting with the authored model, not depth precision, not AO or SMAA.
**Fix:** `CourtroomRenderProbe.MobileQuality` (true on Android, or `mobile=1`); `WoodBox` builds with no bevel on that path (and skips the bevel strips and corner caps). Desktop unchanged.

**Torn robe (D).** Looked at the judge in the J1 close view on the phone (`phase-1/after/`). A lighter, ragged patch is still visible around the lap and hands. I did not find a separate cause (no z-fighting
visible, pose is the seated sculpt clip), so I treat it as baked into the mesh and leave it for Phase 2, as PROMPT.md says. Not confirmed by a hidden-object test.

**Face light.** `Judge Face Fill`: one soft spot, no shadows, 46 degrees, from (0, 3.5, 2.9) at the judge's face, intensity 1.2 (tested 0 / 0.8 / 1.6 via the probe file; 1.6 also washed out the chair back).
Effect is modest but the face is clearer with the head bowed.

**J1 camera (E).** Moved from (0, 2.6, 0.9) looking at (0, 2.25, 5.95) to (0, 2.5, 2.75) looking at (0, 2.8, 5.95). The judge fills the middle of the frame, his face is above the dialogue panel, the portrait is fully out of frame
(no longer cut by the top bar). Tested (0, 2.45, 3.3) too: face fine, but the body is cut off by the panel, so not used. Default field of view unchanged. The opening sequence's last shot uses the same values (shared properties).
The old position is kept by `j1pos` / `j1look` in the probe file for comparison. The "after" pictures were taken with the old camera, the new camera, and face light off/1.6.

**Important side finding (not fixed, not in scope): a fresh project cache breaks the judge.** `CreateJudgePrefab` rebuilds `Judge.controller` whenever the judge model is imported. In a fresh checkout's first import it
produced a controller with 0 animation states (the committed one has 16). Every APK I built from this fresh worktree before I noticed showed the judge as a head above the bench. After restoring the committed
controller, prefab, animations and material from git, the next builds kept 16 states and the judge shows normally. Anyone building from a fresh clone needs the same restore. I did not change the postprocessor.

**Other setup notes.** The disk holding the repo ran out of space during a build; I moved this worktree's regenerable Unity cache (`Library`) to another drive and linked it back. Nothing else was touched.

**Tests.** Baseline (before changes): EditMode 46/46, PlayMode 45/45. After: EditMode 49/49 (three new tests for the probe and the J1 defaults), PlayMode 45/45 (run before the three tests were added; PlayMode code is unchanged since).

**Frame rate on the A07** (same procedure each time: relaunch, Begin Hearing, wait 45 s, count presented frames in 20 s from SurfaceFlinger timestats; the device presents at 30 Hz at best):
- before (older build of the main checkout, D-276 era): 361 frames = 18.1 fps, and 300 frames = 15.0 fps.
- after (this branch, Phase 1): 359 frames = 18.0 fps (one run). The second run did not happen because the phone went offline.
So: no measurable change; it stays well below 30 fps. Phase 1 did not make it slower or faster; the scene's cost is elsewhere (about 20 realtime lights, 55,000 triangle characters: Phases 4 and 5).
Note: these were not taken from `HardLock` but from the normal flow, so the camera view was not identical between runs; treat as rough.

**Files changed:** `CourtroomRenderProbe.cs` (new), `CourtroomBootstrap.cs`, `CourtroomCameraController.cs`, `CourtroomOpeningSequence.cs`, `CourtroomSceneFinish.cs`, `CourtroomSetDressing.cs`, `RenderProbeTests.cs` (new).

**Not done or not checked (phone went offline; resolved in run 3 above):**
- A second "after" frame-rate run.
- Final "after" screenshots of the build with the baked defaults in the same views as the "before" set (wide centre, side, J2, front page). The pictures in `phase-1/after/` come from the probe-tuned builds, which match the baked J1 camera; the bevel-free wood was last looked at on the phone in the probe tests, not again in the final build's wide views.
- The mobile path was confirmed only through the `bevel=0` probe test, not yet by a capture of the final build's bench on the phone.
- Movement clips were not re-recorded (no animation code changed; the judge's light and camera changed, so the J1 clips would differ).

## 2027-01-01 - Phase 1, round 1 - run 1 (before-record only; no code changed yet)

**State:** `turn: builder`, `state: work`. This run only made the "before" record (screenshots and movement videos).
The fixes, the cause tests for finding C, the tests and the frame times are NOT done yet and will follow in later runs.

**Setup.** Branch `polish/courtroom-visuals` checked out from `origin/polish/courtroom-visuals` (446d9a9). The working tree
was clean apart from re-saves that the Unity editor itself made when I opened the project to take screenshots; I discarded
those (line endings, Android icon entries in ProjectSettings) before switching branches. Nobody else's changes were lost.
Phone: Samsung A07, build from the D-277 state (the installed APK predates this branch; no code of this branch is on the phone).
Backend for the clips: scripted mode (`NQ_LLM_MODE=scripted`), so the bench's words are scripted, not live AI.

**Screenshots (before)** are in `phase-1/before/`: front page, opening shot, court convenes, and the four camera views the app
cycles through (Judge J1 Bench, Judge J2 From Counsel, Full Court Centre, Full Court Side). The app has no other camera view,
so the public gallery/audience benches are only visible at the edges of the two Full Court views.

**Movement clips (before)** are in `phase-1/video/`: 1280x576, 15 s each, 3.6 to 4.5 MB, recorded with `adb screenrecord`, app only.
I looked at frames of every clip at 1 to 2 s spacing, so anything shorter than that may be missed.

1. `01-court-convenes-walk-in.mp4` - started at the tap on Begin Hearing.
   - First ~2 s are still the front page.
   - The cast is already in place when the room appears: the clerk stands at the front left, both counsel are at their desks,
     the accused and others are seated. I did not see anyone walk in from the door in this window.
   - Only real movement: at the end a small, dark figure crosses behind the bench towards the judge's chair (far from camera,
     hard to read), while the "Court! All rise" and "The Hon'ble Judge takes the bench" captions play.
   - Camera cuts abruptly between three set-ups; the title card sits on top of the clerk and the counsel table.
2. `02a-judge-idle-listening.mp4` - judge seated, waiting for the player ("Your turn"), Judge J1 Bench camera.
   - Only a slight head/torso sway; arms stay low on the desk. Robe shows no tear at this camera distance but the lap is hidden
     by the book rest and the bench edge.
3. `03-judge-speaks-after-submission.mp4` - player submits; the judge speaks the bench question.
   - Whole clip is the Judge J1 Bench camera. The judge's head and shoulders move a little, but the mouth never moves
     (no face bones, finding H). No hand gesture is visible. The audio-driven talking cue is only the "Court speaking" header.
4. `04-counsel-submits-camera-cuts-to-judge.mp4` - submit pressed from the Full Court Centre camera.
   - About 2 s after Submit the camera cuts to the Judge J1 Bench view and stays there while the bench replies.
   - So the player's counsel (and the State counsel) are never shown standing or arguing in the normal flow: there is no
     shot in which their movement can be judged. This is a finding, not fixed (camera logic is not in Phase 1 scope except J1).

**Not possible / not recorded**
- Counsel standing and arguing: see 4. Not recordable without changing the camera or locking it (`HardLock`), which I did not do
  in this "before" record.
- Witness: "Switch to Trial Practice" from the front page did not start. The button stayed in its pressed look and the page did
  not change for more than 30 s, so no witness clip exists. Likely a hearing-mode switch problem, outside this task; not investigated.

**Not done or not checked in this run:** confirming findings A to I, the baseline EditMode and PlayMode test totals,
frame times, the cause test for finding C, any fix.

**Privacy check:** clips and pictures show the app only; no notification or personal data was visible in the frames I looked at.
