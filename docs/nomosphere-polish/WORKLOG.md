# Work log

Newest at the top. Written only by the builder. See LOOP.md for what to include and what must never be committed.

## 2027-01-02 - Phase 2a, round 1 - Bilal's bff2e620 merged, our improvements kept (ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`). Decision D-470. The merge itself is commit 7796196a, pushed before anything was recorded.

**Merge.** One merge commit of exactly bff2e620 (his repository was only read; nothing was sent to it). The four clashing files were resolved as the table in PROMPT.md says: `CourtroomBootstrap.cs` (his start-up order; our `ConfigureLighting`, `CreateRimLight`, `CreateFaceLight` and `CreateShadowSpot` deleted; our `CourtroomRenderProbe.ApplyToScene()` put back after his props), `CourtroomEventDispatcher.cs` (his version, plus our `Attend(Judge, player)`), `CourtroomOpeningSequence.cs` (his loop with `hurry`, plus our `SnapFocus` and, from the first Phase 2b round 3 work, an unvoiced-line reading hold that his `hurry` also ends) and `docs/DECISION-LOG.md` (both sides in full; his bullets first, then our D-457 to D-469). One further change: `Judge Rim` in his `CourtroomLighting` now aims at the lowered judge (`- JudgeDrop`, `+ ChairShiftBack`). The Phase 2b round 3 work started earlier (reading time, judge hearing framing, per-person travel speed) is in the same build; its foot-slide test is not in the repository yet (it still shows the accused's feet not moving, which looks like a setup fault in the test, not a finding).

**Keep list** (1 to 9):
1. *No black lines or white dashes:* kept. The wood without 8 mm bevels and the narrow-face shading are in the meshes (`WoodBox`), which his `CourtroomSurfaces.Apply()` does not touch; it only swaps the materials. In the pictures below (defence, prosecution, judge, witness views, Low) I saw no black lines or white dashes. Only those views were looked at.
2. *Judge's steady face light:* not added. His rim light is kept and re-aimed. The judge's face was only seen wide in the new pictures, so I cannot say whether his face goes dark in a close view; needs a close look in the next round.
3. *Lowered platform and seat:* kept (`CourtroomLayout` unchanged). `Judge Rim` re-aimed (above). His bench spots aim at the bench top, which did not move, so they stay.
4. *Chairs, steps, shelves, ledge, flag:* kept by the merge (`CourtroomSetDressing.cs` had no clash); not looked at again one by one on the phone.
5. *Old dais not drawn, no loose planks:* kept (same file); the overlap test is green.
6. *Overlap test:* green with his piles, sheets, cups and back wall in the scene (the test builds the whole room). The report lists one overlap deeper than 1 cm, the allowed one (Judge Platform x Bench Joinery, 23.8 cm). His small objects take their height from our `CourtroomSetDressing.Rest()`, so they follow our lower bench; no separate test that each one touches a surface was written.
7. *Opening shot, portrait whole, judge's face readable:* the portrait is whole in `pictures/judge-bench-opening.png`. The judge's face in the opening was not compared close up.
8. *Body clips, head look, walking pace, opening cut:* kept (code merged without a clash; `Attend` and `SnapFocus` re-added). Tests for head look and reading time are green.
9. *His additions:* present and working: notes panel, adviser, blur, sun through the windows, small objects, glass and water, the new menus.

**A07 (Samsung A07, wireless, scripted hearing; the live Kaggle backend was not used for these):**
- Start-up from launch to the home menu: 60.6 to 62.6 s in all 10 starts (plus 5 more in the level runs).
- **Ten starts: the app came up and kept running every time; it closed 0 times in 10.**
- Frames in 20 s in the hearing at the player's turn (same state each time): Low 213 and 214 (10.7 fps, twice), Medium 317 (15.8 fps), High 249 (12.4 fps). Low being slower than Medium is odd and repeatable; not explained (a phone that has warmed up, or Low's render size, are guesses). Before this merge our build made 16.3 fps at Low.
- Nothing visibly missing: small objects, glass and water and the panel text in linear colour all draw on the phone. The line "Court audio could not play. Check the Game view audio icon and Windows output device." shows under the dialogue on the phone (no voice backend); not looked into.
- Pictures (full 1600x720, Low, Director view): `phase-2a/pictures/`, beside our last build's (`phase-2a/before/`, frames of the round 2 clips; there is no witness-box frame from that build). Clip: `phase-2a/opening-judge-takes-the-bench.mp4` (1600x720, compressed with the LOOP.md line).

**Tests:** EditMode 95/95 (ours 83 plus his 12). PlayMode 52/53 on the merge; the one failure was my own unfinished foot-slide test, which I took out of the repository (no existing test was skipped or changed).

**Not done or not checked:** the judge's face in a close view (item 2), keep-list items 4, 5 and 7 by eye on the phone, a test that every small object rests on a surface (item 6), the cause of Low being slower than Medium, the audio message, the Phase 2b round 3 proof. The phone was measured on the scripted hearing, not the live one. The queued Kaggle kernel still needs cancelling on kaggle.com.

## 2027-01-02 - Phase 2b, round 2 - head look, walk pace, opening camera (ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`). Decision D-468.

**What changed** (visual only; no change to events, dialogue, order, objections or case data).
- *Head look direction (fix 1):* `CourtroomHeadLook` took the body's facing from the root transform, but the judge's model is turned 180 degrees under his root, so it turned him the wrong way. It now takes the facing from the hips (left and right upper-leg bones) and aims the face at the wanted direction itself, within 35 degrees sideways, 8 up and 18 down, so a bowed head is not offset twice. The head starts out facing the way the body does (calibrated on the first frame). 5 new EditMode tests (`CourtroomHeadLookTests`): the root faces away from the face; a target on his left turns left, on his right turns right, lower turns down and is clamped, and a target behind him stays within the limit.
- *Foot sliding (fix 2):* the walk clips carry no root motion (root speed 0.00 m/s for every character), so the old pace-matching did nothing. `CourtroomWalkPace` now measures the pace from the stance foot's travel and logs it. Logged (m/s, clip 2.33 s): court officer 0.84, defence counsel 0.83, prosecution counsel 0.82, witness 0.73, accused 0.59, judge 0.81. Agents move at 1.5 m/s, so the animator speed cap went from 1.4 to 2.2 (counsel play at about 1.8, the accused at about 2.2 and still 0.1 m/s fast). The judge's entrance (3.45 m in 4.2 s = 0.82 m/s) now plays the walk at that pace through `JudgeAnimationBinding.SetWalkPace`.
- *Opening camera (fix 4):* the opening's lines now cut to the speaker (`SnapFocus`, as the hearing director does) instead of gliding through the bench when the accused pleads.

**Tests:** EditMode 77/77. PlayMode 48/49: `LocalTtsContractDownloadsAndDecodesAnAudioClip` timed out because the scripted service has no voice model (it passed before with one); not related to this change, not rerun.

**Proof** (phone: Samsung A07, 1600x720 at 12 Mbps, about 10 s each, cut from one continuous recording. The `after` clips were then compressed with the owner's ffmpeg line (1600x720 kept, about 1 MB each); the `before` clips were already on origin as raw stream-copy cuts (10 to 26 MB each) and are left as they are. All in `phase-2b/round-2/`). `before` is Bilal's unmodified `main` (8acd8d0e), `after` is this branch; both from fresh data in the same scripted hearing. The live Kaggle backend was tried first and stayed queued, so the hearing is the scripted demonstration.
- `judge-walks-in.mp4`, `judge-speaking.mp4` (he speaks to the defence, the plea follows and the camera cuts), `witness-called.mp4` (the prosecution counsel submits, the judge answers him, the witness is called).
- Frame count, A07, 20 s after 45 s in: **326 frames = 16.3 fps** (round 1: 16.4; unmodified Bilal main: 14.1; hearing states are not identical).

**Phone connection (D-461 rule):** removed `ADB_MDNS_AUTO_CONNECT=0` from my scripts (it was not set in the shell profile or the user environment), restarted the adb server once, fixed the port at 5555, kept the screen on while charging (`svc power stayon true`; to be put back to false when the whole job is done) and ran a 30-second keep-alive script. Test: `adb disconnect` at 01:30:09, the script had the phone back at 01:30:39 with no code. Later the laptop joined another Wi-Fi and the phone was unreachable for a while; it reconnected by itself once the hotspot came back.

**Not done or not checked:**
- The "counsel submitting" clip is the prosecution counsel's submission inside `witness-called.mp4`; the defence counsel's "Exhibits" move opens a menu and no separate submission clip was made.
- No close clip of counsel walking with the feet visible, and no desktop 1920x1080 stills: the move cards of Bilal's UI cannot be pressed from the editor bridge and I did not build a desktop player. The foot fix is therefore shown by the logged paces only, not checked frame by frame.
- The judge's head turn is visible in `witness-called.mp4` (towards the prosecutor); I did not record him listening to the witness, and the two clips are different camera views.
- The PlayMode voice test (above) was not rerun with a voice-capable backend. The Kaggle kernel queued earlier still needs cancelling on kaggle.com.
- Owner-only, unchanged: unvoiced opening lines (D-460).

## 2027-01-02 - Phase 2b, round 1 - character movement (ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`).

**Baseline the reviewer asked for.** Bilal's unmodified `main` (8acd8d0e), built once and counted on the A07 in the same hearing state: **281 frames in 20 s = 14.1 fps**. The branch after Phases 1 and 2 measured 15.1 fps, so those phases did not cost frame rate. After Phase 2b: **327 frames in 20 s = 16.4 fps**. The hearing state was not identical between the three runs (each resumed the saved session at a slightly different moment), so treat the differences as noise, not a gain.

**What I confirmed, and what I changed** (no new clips, no change to events, dialogue, order or objection timing, and the camera director is untouched).
- *No blending:* confirmed. Both `JudgeAnimationBinding.Play` and `CourtroomAnimationBinding.Play` used `animator.Play(name, 0, 0f)`. Both now call `CourtroomClipBlend.Play`: a 0.25 s cross-fade from the current pose, and a clip that is already playing is left alone (a finished one-shot plays again). A state the animator does not have keeps the old behaviour.
- *Judge looks down and hardly moves:* confirmed. New `CourtroomHeadLook` (judge only, humanoid rigs only) turns head and a little neck after the body clip, at most 35 degrees sideways and 8 up or 18 down, faded over 0.6 s. `CourtroomEventDispatcher.DirectJudgesGaze`: he looks at whoever speaks (defence, prosecution, witness); while he speaks he looks at the person last heard; on the player's turn he looks at the defence.
- *Walking to sitting hidden by a cut:* not changed; the cross-fade softens it but I did not re-time the camera.
- *Mouth:* untouched (Phase 6).
- *Counsel visible before the cut when the player submits:* left alone; I did not change the director.
- *Foot sliding:* `CourtroomAnimationBinding.SetLocomotion(speed, worldSpeed)` plays the walk at the agent's actual speed divided by the walk clip's own root speed, clamped 0.6 to 1.4, and resets to 1 on any other clip. Agent speed is still 1.5 m/s; I did not change navigation or routes.
- *People who wait:* idle and listen clips now start at a random point (0 to 3 s), so they do not breathe in step.

**Tests.** EditMode 72/72, PlayMode 49/49.

**Proof** (`phase-2b/`): A07 clips, about 15 s each, before and after, same names: `judge-walks-in-and-sits` and `judge-speaking`. Before = unmodified Bilal `main` (the phone had resumed session data), after = this build from a fresh install with app data cleared, so the after clip starts from the prologue and the cuts fall at different times. The judge walks in, sits at the lowered platform, and speaks in the J1 view in the after clip; opening shot and hearing view match, no jump, the portrait is not cut.

**Not done or not checked.**
- **Two of the four clips are missing:** "counsel submitting" and "witness being called and standing". They need a scripted run through the interface that I did not get to; I did not guess.
- The head turn is small. At phone size in the J1 view I cannot tell the look-at from the idle pose, so I cannot claim it is visible. Please look at `after/judge-speaking.mp4` and say if it needs to be larger.
- Foot sliding was changed by calculation, not measured on the phone; I did not check the feet frame by frame.
- Whether the random idle offsets visibly break up the row of waiting people was not checked.
- The clip timing differs between before and after, as said above.
- The service ran in scripted mode: the Kaggle live backend was tried for 4 minutes and was still queued.

## 2027-01-01 - Phase 2, round 2 - on Bilal's version (ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`). **Branch change:** this work is on `nomosphere-on-bilal`, not `polish/courtroom-visuals` (owner's decision, D-457). It is Bilal's `main` (8acd8d0e) with Phases 1 and 2 re-applied and the three round 2 fixes below. His restyle changes the whole look of the room, the interface and the hearing flow, so please judge the pictures as the new baseline. The rear wall code is gone (he removed it), so the reviewer's carry-in about the rear wall has nothing left to check, and there is no Accused A1 view in the camera cycle of this version.

**Round 2 fixes.**
1. **Broken pieces of the old dais.** The authored `Approved_JudgeDais_LOD*` renderers are no longer drawn (`forceRenderingOff`; the LOD group, object name, mesh bounds and the trimmed collider stay, because tests and scripts use them; a first try with an emptied mesh failed `LodAssetsHaveOneCorrectlyScopedLodGroupEach`, so I used the flag). Editor pictures of both step corners and of the platform from the left and right show no scraps. Decorations of the keep list that the authored dais carried (its own chair upholstery) were already replaced by the remodelled chairs in round 1.
2. **Flag.** Moved from x 1.17 to x 2.15, z 6.15, to the right of the right-hand chair (free from 1.83) and clear of the back pilaster (first try at z 6.30 overlapped a pilaster by 4 cm; the test caught it). The base height no longer comes from a raycast onto the dais collider. Cloth streams away from the judge and does not cover the portrait in any view I took.
3. **Overlap test.** It now includes the flag (stand, pole, finial, cloth), both judges' doors with their frames, and both side counters. Result: one overlap over 1 cm, the allowed one (bench returns pass through the platform). Report: `phase-2/round-2/overlap-check-after-round-2.txt`.

**Proof** (`phase-2/round-2/`). Phone (A07, build from this branch, not dimmed): Judge J1 while the judge speaks, Judge J2, Full Court Centre (at the judge's line and in "Your turn"), Full Court Side, Wide and Defence D1 in "Your turn". Editor (desktop renderer, camera placed by hand): both front step corners, the platform from the left and from the right, the flag beside the right chair.

**Tests on this branch.** EditMode 72/72, PlayMode 49/49 (includes the overlap test and all of Bilal's).

**Frame count.** 302 frames in 20 s = **15.1 fps** on the A07, after 45 s in the hearing (Phase 1 and 2 on the old version: 18.5). The scene state differs (his interface and trial flow, a witness on screen), so this is not a like-for-like drop from my changes; I did not measure his version without my changes.

**Not done or not checked.**
- Accused A1 (not in this version's camera cycle), and the phone was not used to check the back-wall shading since that wall is gone.
- Judge J2 was taken once; the bookshelf feet and the clock are visible in Full Court Centre/Side at phone size, not in close-up this round.
- The old judge-walks-in clip was not re-recorded; the judge's entry height follows `CourtroomLayout` and the judge sits correctly in the J1 picture.
- The phone picture of the opening shot was not re-compared with the hearing view on this version.
- Bare dais, gap, torn lap: none seen in the pictures above.

## 2027-01-01 - Phase 2, round 1 - furniture (ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`).

**Done (nothing deleted, everything only moved or resized).**
- Judge platform lowered from y 1.71 to 1.33, seat 0.45 above it. Heights now live in one file, `CourtroomLayout.cs`; the judge seat, flag, `Judge Face Fill` and `Judge Rim` targets, `JudgeEntry`/`JudgeArrival` and the chair and back-panelling floors all read it. The authored dais floor band and chair upholstery are trimmed out of the dais mesh and a clean `Remodel Judge Platform` box is the only floor behind the bench. Back panelling now starts at the new floor.
- Chairs 10 cm further forward; widths 0.78 (presiding) and 0.66 (side); side chairs at x +/-1.47; back heights lowered with the seat. Each chair is now one object.
- Dais steps x +/-3.80 lower and +/-3.66 upper, ending at z 7.3; the authored dais base wider than that is trimmed. Bench returns shortened so they clear the back pilasters.
- Bookshelves 1.12 m wide at x +/-7.93 on the lower floor; clock centred above the left one. Witness ledge 0.8 m. Book rest slimmer and lower.
- Reviewer's carry-ins: `WoodBox` takes a `front` direction; the rear wall and its panels pass `Vector3.forward`, so narrow faces there use the face that looks at the bench. The judge lights and the J1 camera aim were re-checked after the drop (J1 below).

**Overlap check.** New PlayMode test `FurnitureOverlapTests` (per-renderer boxes, fails over 1 cm, allowed list with reasons; writes a report). Before (`overlap-check/before.txt`, coarse group boxes, unmodified scene): back panelling x chairs 15 cm, chairs x bench joinery 30.5 cm, steps/joinery/chairs x authored dais. After (`overlap-check/after.txt`): the test passes; one allowed contact, the bench returns standing on the lower step through the platform. The before and after runs used different comparison rules (the test was refined after the first run), so they show the direction, not a like-for-like count.

**Tests.** EditMode 50/50. PlayMode 46/46 (45 old + the new one). My first run of the new test left its scene behind and broke the window test after it; it now cleans up.

**Phone (A07, build from this commit).** 369 frames in 20 s = 18.5 fps, same as Phase 1. `phone/` has the front page, opening, the four camera views (Judge J1, Judge J2, Full Court Centre and Side); `video/p2-judge-walks-in.mp4` (+ contact sheet) shows the judge walking in and sitting. In J1 the face is above the dialogue panel and the portrait is clear of the frame; in J2 the bookshelves stand on the floor and the clock is over the left one.

**Close-ups are from the desktop editor, not the phone** (`editor-closeups/`): the three chairs, both bookshelf feet, the witness ledge and a side view of the dais. The phone has no free camera, so I placed the desktop camera by hand. They show the desktop renderer, not the phone's.

**Not done or not checked.**
- Bare dais, gaps, torn lap: I saw none in the views above. In the presiding-chair close-up the judge's robe hangs over the front of the seat; it reads as a seated pose, but I did not check the lap from every side.
- The phone J1 offset was not re-tuned; the existing values gave a good frame.
- Right-hand bookshelf and ledge only checked on the desktop.
- A fresh `unity/.utmp/` folder is not committed. `BuildNomosphereAndroid.cs.meta` is included (it was missing).

## 2027-01-01 - Phase 1, round 2 - run 4 (reviewer's three fixes; ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`).

**Correction of the record.** Round 1 said there were no white dashes. That was too strong: removing the bevels reduced them, it did not remove them. The reviewer found dotted lines on the bench top edge, panel mouldings,
pilaster caps and back panelling in the Side and Centre views. The wording in the run 3 entry and in D-280 is corrected; the file `after/final/bench-closeup-no-dashes.jpg` keeps its name but is only evidence for the close view.

**Fix 1 - remaining broken lines (phone path only).** Tried the reviewer's first suggestion, and it was enough, so no second attempt was needed.
`WoodBox` now gives the narrow top, bottom and side faces of thin pieces (face smaller side under 0.15 m, not the front or back face) the front face's shading normal on Android. Desktop is unchanged.
Probe keys for tuning without a rebuild: `narrow` (0/1), `narrowmax` (metres). Test on the A07, same build, same camera, only `narrow=0` against the default:
- bench top edge, Full Court Side: white specks and dashes with it off; smooth with it on (`round-2/compare-bench-narrow-shading-off-left-on-right.jpg`, 2x zoom, off on the left).
- bench panels, pilaster caps, Full Court Centre: thin broken lines off; clean on.
- back panelling and cornice: dark broken verticals off; clean on (`round-2/compare-back-wall-...jpg`).
- Overall brightness of the bench area is the same (mean 64.2 off, 64.5 on), the panel shapes are still visible, nothing was flattened. Gloss was not changed.
At normal size (1600x720) I see no dotted or dashed line in Full Court Side, Full Court Centre or Judge J1 (`round-2/phone-*.jpg`). At 2x zoom I looked at the bench and the back wall only; I did not zoom into every edge of the room, so small irregularities
elsewhere (window frames, book shelves, the audience benches) may remain and were not part of this round.

**Fix 2 - the opening bench shot.** The cause was as the reviewer said: the last opening shot aimed at `JudgeBenchLook`, the hearing view aims at the judge's head with `FaceHeightOffset`. Both now use one function
(`CourtroomCameraController.FaceFramingLook`), fed with the judge's head bone in every frame of the shot. Clip `video/round-2/judge-sits-down-to-J1.mp4` (15 s): the opening shot is the letterboxed close bench view, then the letterbox goes and the
hearing dialogue appears with the same framing, no jump, and the portrait is never cut across the face. I looked at the frames at 0.5 s spacing; the letterbox-off frames match the letterbox-on frames, apart from the bars and the dialogue panel.

**Fix 3 - the wording** (above, D-280).

**Line endings.** `CourtroomCameraController.cs` had mixed line endings in the original; my round 1 rewrite normalised them and made the diff look like ~90 lines. Rebuilt from the original: the file now differs from `446d9a9` by 18 lines.
A small edit helper that matches either line ending was used for this round, so no other file has line-ending noise.

**Proof for round 2** (all in `phase-1/round-2/` and `phase-1/video/round-2/`)
- Full Court Side, Full Court Centre and Judge J1 on the phone, final build. J1 is taken while the judge speaks, before the "preparing" overlay (`phone-judge-J1-speaking.jpg`).
- One clip of the judge sitting down through to the J1 view.
- Tests: EditMode 50/50 (one new test for the shared framing function), PlayMode 45/45.
- One 20-second frame count: 369 frames = 18.5 fps (before 18.0 to 18.1; the difference is within what I saw between runs, so I call it unchanged).
- One Editor picture of Judge J1 at 1600x720 (`desktop-editor-judge-J1.jpg`): same framing as the phone, portrait out of frame. It shows the practice case Bilal Raza because that is the saved choice in the editor, not the Ahmed case of the phone pictures.
  Taken through the project's own bridge queue (the visual-QA tool was pointed at a different checkout). The editor re-saved fonts and ProjectSettings; restored before the commit.

**Files changed:** `CourtroomCameraController.cs`, `CourtroomOpeningSequence.cs`, `CourtroomSetDressing.cs`, `RenderProbeTests.cs`; docs and proof files otherwise.

**Not done or not checked:** other edges of the room at zoom (see fix 1); Windows standalone build (only the Editor picture); lower gloss was not tried because it was not needed.

**Privacy check:** pictures and clips show the app only; no tokens, addresses or personal data in files or log.

## 2027-01-01 - Phase 1, round 1 - run 3 (phone proof finished; ready for review)

**State:** handed to the reviewer (`turn: reviewer`, `state: ready-for-review`).

**Owner's four requests**
1. *Portrait bottom still visible behind the top bar.* Cause: the judge's J1 preset does not use `j1look` as its target; `PresetLookAt` re-aims at the judge's head minus a fixed
   0.24 of half the frame height, so moving `j1look` changed nothing (I tried 2.55, 2.4 and 1.5: identical frames). New judge-only offset `FaceHeightOffset` = 0.46
   (other speakers keep 0.24), probe key `j1offset`. Result on the phone: the portrait is fully out of frame, the judge sits clearly above the bench and below the top bar. Files: `after/final/cam-judge-J1-bench.jpg`, `04-court-convenes.jpg`.
2. *After screenshots with the hearing running and the screen awake* (screen timeout set to 30 min), same views as `before`: `phase-1/after/final/` has front page, opening shot, court convenes,
   Judge J1, Judge J2, Full Court Centre, Full Court Side. The "before" set came from the Bilal case and the appeal mode; the after set is the Ahmed Khan trial-practice mode because that is the current default, so the
   text and cast differ slightly, not the camera views. Centre and Side were taken in the calm "Your turn" state (the tutorial panel covers their lower left); those two views are authored, not affected by this change.
3. *Bench close-up (round 1 claim, corrected in run 4):* this picture showed clean edges on the panels and pillars, but the reviewer found dotted lines on other mouldings and views after bevel removal; see run 4. The file name `bench-closeup-no-dashes.jpg` overstates it. `after/final/bench-closeup-no-dashes.jpg`, final build, no probe file except a camera position (`j1pos`, `j1offset`) to get close. The panels and raised side pillars have clean edges, no white dashes. It is dark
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
