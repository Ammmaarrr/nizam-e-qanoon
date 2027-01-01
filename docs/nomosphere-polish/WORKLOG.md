# Work log

Newest at the top. Written only by the builder. See LOOP.md for what to include and what must never be committed.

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
