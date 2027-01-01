# Reviews

Newest at the top. Written only by the reviewer.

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
