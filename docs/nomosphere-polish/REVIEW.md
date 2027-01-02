# Reviews

Newest at the top. Written only by the reviewer.

## 2027-01-02 - Phase 2a, round 1 - the merge is approved, a few things to fix (with Phase 2b round 3)

Reviewed 7796196a and 8647b681: the merge line by line, every picture, and the clip. Frame counts, start-up times and test totals are taken from WORKLOG.md. Picture: `phase-2a/review-round-1.jpg`.

**Approved, leave as it is**
- The merge. It is one real merge commit with exactly bff2e620. Of 632 code lines of ours all are there or were replaced on purpose, apart from the judge's face light. Of Bilal's 3,482 lines two were changed, both rightly. Nothing outside `unity/` and the polish documents differs from his, except the decision log.
- The room looks far better: real sunlight, richer wood, things on the tables. The portrait is whole. I see no white dashes on the panels.
- Ten starts out of ten. The worklog is honest again about what was not checked.

**Do this together with Phase 2b round 3, in one build and one handover**
1. **The tutorial panel covers heads in every close view.** In Bilal's new interface it reaches down to about y 235 of 720, not 165, and it cuts off the top of both counsel's heads. The dialogue panel starts at about y 580. Work the framing out from where the panels really are at that moment, not from fixed numbers, so the whole head with a little room above it sits in the free space, for the judge, both counsel, the witness and the accused. When the tutorial panel is closed, the framing may use the space again. Do not move or shrink his panels.
2. **Show the judge.** None of the pictures shows him close. `judge-answers-wide.png` and `witness-box.png` both show State counsel, so rename them for what they show. Take a close picture of the judge speaking in the hearing, and one of the witness in her box. State counsel's face is already half in the dark, so if the judge's is too, add our soft face light to `CourtroomLighting`, aimed at the lowered judge. Lift counsel's faces a little as well, so that the eyes can be read.
3. **Jagged shadow edges at Low**, the level every phone starts on. The edges of the sunlight on the floor, the desks and the left-hand board are stair steps. Low uses hard shadows for the sun. Use soft ones, or a shorter shadow distance so that the same map covers less, and write down what it costs.
4. **The front of the bench looks wet**, with yellowish blotches (opening shot, right of the middle). It is probably the shine or the reflection of his surface shader on our panels. Make it even satin wood.
5. **Low is slower than Medium (10.7 against 15.8 frames a second), and slower than our last build (16.3).** Measure again fairly: let the phone cool for five minutes, then Low, Medium, Low, Medium, and note the battery temperature. Two leads from the code: on this 720-line screen all three levels draw at the same resolution, and at Low the light-shaft effect has its amount set to 0 but still seems to run over the whole screen. If Medium really is faster, start phones on the faster one for now and say so. The full speed work stays in Phase 2f.
6. **Start-up takes 61 seconds.** Read the times that his arrival card already logs for each part, and write down where the minute goes. Measure the build from before the merge once, for comparison. Fix it now only if one clear thing is to blame.
7. **"Check the Game view audio icon and Windows output device" is shown to players on the phone.** Make it fit a phone, or say only that the voices are not available.
8. Finish Phase 2b round 3: the reading time shown in a clip, and the foot test with its set-up fault repaired.

**Proof, and no more than this**
- Phone pictures at the level a phone starts on: the judge speaking, both counsel, the witness in her box, the bench front. One with the tutorial panel closed.
- One clip of the opening with the voice off, long enough to show the charge being held.
- The fair frame counts with temperatures, the start-up table, the foot numbers and the test totals.

Still known, and not reasons to hold this: the solid witness box, torn cloth and painted marks (2c), boxy furniture (2d), joined hands (2e).

## 2027-01-02 - New first step: Phase 2a, before Phase 2b round 3

Bilal pushed a large update to his `main` (bff2e620, 2 January). The owner wants it brought into this branch first, with every improvement of ours kept on top (D-469). Read **Phase 2a** in PROMPT.md. It has the steps for the files that clash and the keep list.

Phase 2b is not finished. Its three open fixes are in the entry below, and they become its round 3 once Phase 2a is approved. Our decision numbers changed from D-427..D-438 to D-457..D-468, because Bilal had used the same ones.

## 2027-01-02 - Phase 2b, round 2 - changes requested (small round)

Reviewed dc6a6a57..9d5c9404 and the code since e39ef2dc: the whole code diff and frames from all six clips. Test totals, paces and frame rate are taken from WORKLOG.md. Picture: `phase-2b/review-round-2.jpg`.

**Approved, leave as it is**
- The judge now turns to the defence, with his head level. Measuring from the hips is a good solution, and the five tests cover left, right, down and the limits. For the prosecution he turns only a little to the right, which is acceptable.
- The opening cuts from the judge to the accused and back. The camera no longer flies through the bench.
- Measuring the walking pace from the stride is right, and the judge's entrance matches it.
- No new animation files, no test loosened, events and dialogue untouched. I found no secrets or personal paths in the text diff. The phone staying connected without a code is very useful.

**Fix in round 3 (only these)**
1. **The reading time is missing (D-460).** It is not "owner-only": the owner said yes, and it was item 5 of the last review. In `after/judge-walks-in.mp4` the whole charge is on screen for about 0.6 s. In `Say`, when a line was not voiced, hold it for words / 2.6 seconds, at least 3.5 and at most 16, the same rule as the prologue at line 252 of `CourtroomOpeningSequence.cs`. The player can skip the wait. A voiced line keeps today's timing. Add a test for the time calculation and for skipping.
2. **The tutorial panel covers the top of the judge's head** in the judge view during the hearing, and the lower half of the picture is empty bench (`after/witness-called.mp4` from about 6.8 s). On Bilal's version his head is clear. It comes from our Phase 1 framing (`JudgeFaceHeightOffset` .46), and I missed it then because the panel was not on screen in those pictures. Lower his face in the hearing view so that his whole head sits clear between the tutorial panel (its lower edge is at about y 165 of 720) and the dialogue panel (upper edge at about y 490), with a little room above his hair. The opening shot has no tutorial panel, so keep its framing and keep the portrait uncut. Check the prosecution, defence and witness views for the same fault.
3. **The pace is right but hurried, and the feet are not proven.** People still travel at 1.5 m/s, so counsel's walk plays at 1.8 times its speed and the accused's at 2.2 times. Set each person's travel speed to about 1.4 times their own measured pace, between 0.8 and 1.2 m/s. Check that nobody is cut off or jumps to the mark because of the longer walk. Then prove the feet with a test instead of a clip: move a character at the travel speed with the walk playing, measure how fast the planted foot moves over the floor, and fail above 0.15 m/s. Do it for both counsel, the witness, the accused and the judge's entrance, and put the numbers in WORKLOG.md.

**Proof for round 3, and no more than this**
- One phone clip of the opening with the voice off, long enough to show the charge and the plea being held (up to 40 s, compressed as in LOOP.md), and one of the witness being called, until she stands at the microphone.
- One phone picture of the judge view with the tutorial panel showing.
- Test totals and the foot numbers. No new frame count is needed.

Not reasons to hold this phase: the witness inside the solid box, torn cloth and painted marks (2c), boxy furniture (2d), joined hands (2e) and the frame rate (2f). Pull before you start, because PROMPT.md has new phases.

## 2027-01-02 - Phase 2b, round 1 - changes requested

Reviewed 2de70588..fd6581f3: the code diff and frames from all four clips. Test totals and frame rates are taken from WORKLOG.md. Picture: `phase-2b/review-round-1.jpg`.

**Good, leave as it is**
- Body clips now cross-fade and a clip that is playing is not restarted (`CourtroomClipBlend`).
- Waiting people start their idle clips at different points.
- The camera director, events, dialogue and objection timing are untouched. No new animation files, no test loosened, no secrets or personal paths found in the text diff.
- The opening shot is right on this version: the portrait is not cut and the camera does not jump.
- Thank you for the baseline. Bilal's version alone runs at 14.1 fps, so Phases 1 and 2 did not slow it down.
- The worklog is honest about what was not checked. That made this review easy.

**Fix in round 2 (only these)**
1. **The judge looks away from the person he speaks to.** You asked whether the turn is visible. It is, but it goes the wrong way. The defence stands on screen left (x about -2.55). In `after/judge-speaking.mp4` his head is turned to screen right the whole time.
   Cause: `CourtroomHeadLook` measures from `transform.forward`, but the judge's root faces the back wall. `CreateJudge` turns the model child by 180 degrees (`ApplyModelFacingCorrection`), so his face points along `-transform.forward`. The angle to the defence comes out near -155 degrees, is clamped to -35, and turns him the other way. The pitch is reversed for the same reason.
   Fix: measure from where his face really points, not from the root. Do it so that the result is right for every speaker, and so that he ends up looking at the person even when the body clip bows his head, rather than adding a fixed turn on top of the bow.
   Add an EditMode test with a root that faces away from the face, as the judge's does: a target on his left turns the head left, a target on his right turns it right, and a target lower down turns it down.
2. **Foot sliding may not be fixed at all.** `WalkClipSpeed()` reads `clip.averageSpeed`. An in-place walk clip has almost no root speed, and then the method returns 0 and nothing is adjusted. Log the value for each character. Where it is 0, work out the walking pace from the clip's stride instead. The judge's entrance does not use this code at all: he is moved 3.45 m in 4.2 s (about 0.8 m/s) while `Judge_Walk` plays at its own speed, so match that too. Check a close clip of counsel walking, with the feet visible, frame by frame.
3. **The two missing clips.** "Counsel submitting" and "witness called and standing", before and after. Without them nobody has seen Phase 2b on anyone but the judge. `unity/Tools/nq_play.py` can press buttons by label in a built desktop player (start it with `-nq-automation <folder>`), so record those two from the desktop player if tapping on the phone is unreliable, and say which device each clip is from.
4. **The camera flies through the bench when the accused pleads.** At about 5.3 to 7 s in `after/judge-speaking.mp4` it slides from the judge, over the bench and the floor, to the accused and back. The opening uses `Focus`, which glides. During the hearing the director uses `SnapFocus`, which cuts. Use the same cut for the opening's lines. This is the one camera change allowed here.

**Proof for round 2, and no more than this**
- Phone: `judge-speaking` again, with the judge looking at the defence, and one where he listens to or answers the prosecution or the witness, so both directions are seen.
- The two missing clips, and one close walking clip of counsel.
- The logged walk speeds, test totals and one 20-second frame count.

**Added on 2 January, 00:52, with the owner's yes (D-460)**

5. **Keep the opening's lines up long enough to read when no voice is playing.** The judge's first line, the charge, the plea and the recorded plea disappear in under a second without a voice. In `Say` (`CourtroomOpeningSequence.cs`), when a line was not voiced, hold it for a reading time. Use the same rule as the prologue: words divided by 2.6, at least 3.5 and at most 16 seconds. With a voice, keep today's timing. The player must be able to skip the wait. Change no wording and nothing after the opening. Show it in one clip with the voice off.

If you had already started round 2 when this was pushed, commit your work and rebase it onto this commit. Only this file and the decision log changed.

## 2027-01-01 - Phase 2, round 2 - approved. Start Phase 2b

First review on `nomosphere-on-bilal` (D-457). Reviewed 8acd8d0e..4f4c2f3f: the code diff against Bilal's version, every picture in `phase-2/round-2/`, and the overlap report. Test totals and frame rate are taken from WORKLOG.md.

- **Old dais pieces: passed.** No loose planks or scraps in the phone views, at the right-hand step corner or behind the bench from either side. In `steps-corner-left.jpg` the clerk hides part of the corner, but nothing loose shows there in the phone views either.
- **Flag: passed.** It stands right of the right-hand chair, clear of it, and covers neither the portrait nor the judge.
- **Overlap test: passed.** It now covers the flag, the doors and the side counters. Only the allowed contact is left.
- Phases 1 and 2 came across whole: lowered judge, chairs, steps, bookshelves, clock, witness ledge, phone wood without dotted lines, J1 framing. Everything on the keep list that these views show is there. Bilal removed the rear wall himself, so that carry-over is closed.
- No test was removed or loosened. I found no keys or tokens in the branch or its new history.

**Notes**
- **Frame rate: 15.1 fps here against 18.5 on the old branch.** Before changing anything for Phase 2b, build Bilal's 8acd8d0e once, count frames for 20 seconds in the same hearing state, and write the number down. Without it nobody can say whose cost this is.
- The opening shot was not checked on this version. The Phase 2b clip of the judge walking in will show it. The portrait must not be cut and the camera must not jump.
- `polish/courtroom-visuals` is finished with. Do not work there.

**Phase 2b:** PROMPT.md is updated for this version, because Bilal's camera director and walking counsel already do part of it. Read that section again before you start.

## 2027-01-01 - Phase 2, round 1 - changes requested

Reviewed 2e1a06c..3e16b0d: the code diff, every picture, frames from the clip, and the renderer list in `overlap-check/after.txt`, which I also checked for overlaps with my own script. Test totals and frame rate are taken from WORKLOG.md. Marked-up picture: `phase-2/review-round-1.jpg`.

**Good, leave as it is**
- The judge now sits behind the bench, and the torn lap is out of sight in every view I checked. His face is above the dialogue panel, and the portrait is out of the J1 and opening shots.
- Chairs clear the panelling. Steps clear both door frames and the left side counter. Bookshelves stand on the lower floor with the clock above the left one. The witness ledge fits its box.
- `CourtroomLayout.cs` keeps the shared heights in one place, and the rear wall shading direction is fixed in code.
- Everything on the keep list that these views show is still there. No test was loosened. No secrets or personal paths found in the text diff.

**Fix in round 2 (only these)**
1. **Broken pieces of the old dais are showing.** Trimming triangles left scraps behind: planks lying on and beside the chamfered corner of the steps (also visible on the phone in Full Court Centre, next to the witness box), and scraps on the platform and the panelling behind the bench by the right-hand record books. Check the left side as well. Suggested fix: the remodelled steps, platform, bench, chairs and panelling now cover the authored dais, and your own Phase 1 probe `07-hide-authored-dais` shows nothing missing without it. So switch off the renderers of all `Approved_JudgeDais_LOD*` levels instead of trimming them. Keep its colliders and the object itself, because other scripts look it up by name. If something on the keep list disappears, keep that part and say which.
2. **The flag stands inside the right-hand chair.** From your renderer list: the stand overlaps `Judge Chair Right` by about 13 cm and the pole by about 4 cm. Move the flag to a free spot on the platform, for example between the presiding chair and the right chair (free from about x 0.42 to 1.11), or to the right of the right chair (past x 1.83). The cloth must not cover the portrait or the judge in any camera view.
3. **The overlap test did not catch the flag because the flag is not in its list.** Add the flag (stand and pole), the judges' door frames and the side counters to the test.

**Proof for round 2, and no more than this**
- Phone: Full Court Centre, Full Court Side, Judge J2 and Judge J1, **not dimmed**. Take them in the "Your turn" state, and J1 while the judge is speaking. This time all four were taken under the dark opening overlay.
- Phone: Accused A1, to show the rear wall shading. That picture was missing.
- Editor: both front corners of the steps, and the platform behind the bench from the left and the right.
- Test totals and one 20-second frame count. No new clip is needed unless the judge's walk changes.

Phase 2b (movement) is next, once this is approved.

## 2027-01-01 - Phase 1, round 2 - approved. Start Phase 2

Reviewed 6b0ff89..6026209: the code diff, every picture in `phase-1/round-2/`, and frames from `judge-sits-down-to-J1.mp4`. Test totals and frame rate are taken from WORKLOG.md.

- **Broken lines: passed.** At 1600x720 I see no dotted or dashed lines on the bench or the back wall in Full Court Side, Full Court Centre or Judge J1, and the panel shapes are still there. With contrast raised, a faint broken line is left under the cornice, along the dais step and on the authored side counter. That is good enough.
- **Opening shot: passed.** It now uses the same framing as the hearing view. The portrait is out of frame and the camera does not jump.
- **Record: corrected.** Line endings are also clean again. Thank you.
- Desktop: the Editor picture shows the bevelled edges still in place. Decorations are all still there. No test was loosened. No secrets or personal paths found in the text diff.

**Carry into Phase 2 (small, do them first)**
1. The narrow-face shading always uses `Vector3.back` as the front. That is right for the bench and back wall, but `CreateRearWall` and `PanelFacingBench` build pieces that face the bench (+z), so on the phone their narrow faces are shaded as if they faced away. Let those callers say which way is front, and check the rear wall in a view that shows it (Accused A1, for example).
2. When the judge is lowered, also move what was aimed at his old height: the `Judge Face Fill` and `Judge Rim` lights, `JudgeBenchPosition` and `JudgeBenchLook`. Then check again that his face is above the dialogue panel and that the portrait is fully out of frame, in the opening shot too.

**Proof for Phase 2:** the same views as `phase-1/round-2/` plus Judge J2, one close picture each of the three chairs, a bookshelf with its foot on the floor, and the witness ledge, the overlap check before and after, one clip of the judge walking in and sitting, test totals and one 20-second frame count. If the bare dais, a gap or the torn lap shows anywhere, say so in WORKLOG.md.

Phase 2b (movement) comes after Phase 2. Do not start it in the same hand-over.

## 2027-01-01 - Phase 1, round 1 - changes requested

Reviewed 446d9a9..7b181dd: the code diff, every picture in `after/final/`, and frames from the three new clips. I cannot run Unity, so test totals and frame rate are taken from WORKLOG.md. Marked-up picture: `phase-1/review-round-1.jpg`.

**Good, leave as it is**
- Judge J1 view during the hearing: the judge is clearly the subject, his face is above the dialogue panel, the portrait is fully out of frame.
- Face light: his face is readable looking up and with the head bowed (clip 02).
- Most of the dashes on the back wall and chairs are gone, and the cause test was done properly.
- Every decoration on the keep list that these views show is still there, and the diff removes none. No test was removed or loosened. No secrets or personal paths found in the text diff.
- Torn lap: still visible, correctly left for Phase 2.

**Fix in round 2 (only these)**
1. **Broken lines are reduced, not gone.** WORKLOG.md and the D-280 entry say there are no white dashes, but on the final build:
   - `cam-full-court-side.jpg`: a row of white dots along the bench top edge, dotted lines along the top and bottom mouldings of the bench panels, and a dashed dark line under the cornice.
   - `cam-full-court-centre.jpg`: thin broken light lines on the bench panel tops and pilaster capitals, and broken dark verticals on the back panelling.
   - `bench-closeup-no-dashes.jpg`: a dashed light line on top of the left pilaster capital when the contrast is raised.

   Likely reason, to be tested: with the bevel gone, the narrow top, bottom and side faces of the mouldings, caps and rails (1 to 7 cm deep) are still thinner than a pixel from these cameras and are lit differently from the front face. Cheapest thing to try first, on the mobile path only: give those narrow exposed faces the front face's normal so they shade the same. If that is not enough, make the mouldings shallower on mobile. Your own probe also showed that bevel, normal map and gloss together was "cleanest", so a lower gloss on the mobile wood is worth testing too. Keep the panel shapes visible; do not flatten the wall, and do not change the desktop look.
   Passes when no dotted or dashed line is visible at normal size (1600x720) in Full Court Side, Full Court Centre and Judge J1. If two honest attempts do not get there, stop, write down what is left and why, and hand over. I will then decide whether it waits for a later phase.
2. **The opening bench shot cuts the portrait across the face.** In clip 02, from about 5.2 s to 7.5 s, the last opening shot shows the Quaid portrait from the nose down, then the camera drops to the J1 view and the portrait slides behind the top bar. `HardLock` uses `JudgeBenchLook`, but the hearing view aims with `FaceHeightOffset` 0.46, so the two do not match. Make the opening shot end on the same framing as the hearing view, so that the portrait is never cut and the camera does not jump. Check it with the letterbox bars on and off.
3. **Correct the record.** Change the "no white dashes" wording in WORKLOG.md and D-280 to what the pictures show after the fix.

**Proof for round 2, and no more than this**
- Full Court Side, Full Court Centre and Judge J1. Take J1 while the judge is speaking, before the "The judge is preparing to begin" overlay dims the screen.
- One clip of the judge sitting down, through to the J1 view.
- Test totals and one 20-second frame count. One Editor or Windows picture of Judge J1 to show that desktop is fine.

**Notes, nothing to do now**
- 18 fps is no worse than before, but it is low. It is the main reason movement looks choppy. Phases 4 and 5 deal with it.
- `CourtroomCameraController.cs` has whole blocks that changed only in line endings. Please keep line endings as they are, so the diff stays readable.
- PROMPT.md now has a Phase 2b about character movement, which the owner asked for. Do not start it yet.
