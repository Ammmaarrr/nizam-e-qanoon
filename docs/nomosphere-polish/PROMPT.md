# Nomosphere visual polish: the task

How the work is handed back and forth is in LOOP.md. Read that first.

Polish the visuals of the Nomosphere Unity courtroom so it looks good on the Samsung A07. Visuals only: no changes to the backend, legal content, case data, hearing logic or Urdu wording. What Bilal changed in those himself comes in with his update, as he wrote it.

`target.jpg` in this folder shows our current build above a Blender mock-up of the same room, for the wide view and for the bench view.

KEEP everything `CourtroomSetDressing.cs` adds: the panelled back wall, Quaid portrait, flag, clock, law-report shelves, framed motto and verse, bilingual sign, rostrum, case bundles, the record-book stacks at both ends of the bench (missing from the mock-up by mistake), writing mats, reader and ceiling fans. Nothing may be removed or replaced with the authored model underneath. If a change would lose one of these, hand over to the owner (LOOP.md).

CHANGE only the light, the furniture positions and sizes listed in Phase 2, and the faults listed below. The mock-up is a guide, not a pixel target: where its wood colour differs from ours, ours wins.

## Start here
1. Work only on the branch `nomosphere-on-bilal`, which starts from Bilal's `main` at 8acd8d0e and takes in his bff2e620 in Phase 2a (owner's decisions, D-457 and D-469; it replaces `polish/courtroom-visuals`). Never commit to `ammar-integration` or `safe/nomosphere-working-2027-01-01`.
2. If the working tree has uncommitted changes that are not yours, do not switch branches. Hand over to the owner.
3. Read CLAUDE.md, docs/NOMOSPHERE-INTEGRATION.md, unity/README.md, unity/PERFORMANCE.md, and the D-266 to D-278 entries in docs/DECISION-LOG.md.
4. Look at every image in docs/nomosphere-overview/. They are the "before" pictures.
5. Run the EditMode and PlayMode tests and write down the result before changing anything.

## Findings from a code review
Confirm each one yourself before acting on it. If one is wrong, write that in WORKLOG.md and skip it.

- A. No sunlight can enter. In `CourtroomModern.fbx`, `SideWall_1` and `SideWall_-1` are solid slabs (x = 10.9 to 11.1 on each side). The `ExteriorPhotoBackdrop_*` planes sit right in front of them at x = 10.89, so the windows are photos on a closed wall. The comment in `ConfigureLighting()` blames the ceiling, but the walls block the sun too.
- B. `m_ActiveColorSpace: 0` means Gamma, but `CourtroomSceneFinish.cs` uses `GradingMode.HighDefinitionRange`, which is meant for Linear.
- C. The phone screenshots show broken black lines and white dashes along panel edges. The 8 December editor capture does not show them. The cause is not known. Suspects: the remodelled panels sitting only 1 to 3 cm in front of the authored surfaces, ambient occlusion, SMAA, deferred rendering on this GPU, or depth precision (no script sets the camera near or far clip).
- D. In 03, 05 and 06 the judge's robe has torn, jagged patches at the lap. A comment on `BookRest()` says the Tripo mesh tears at the knees, and the tall book rest was added to hide it. His face changes from well lit to nearly black between shots because there is no steady light on it.
- E. In the "Judge J1 - Bench" view the judge is small, and the top bar covers the portrait's face.
- F. The room is built at runtime by `CourtroomBootstrap`, so nothing can be lightmapped. About 20 realtime lights do all the work.
- G. Main characters are about 55,000 triangles each (our budget is 15,000). Each counsel desk is 110,000 at LOD0.
- H. Characters have 65 body bones, no face bones and no blend shapes, so mouths cannot move.
- I. Furniture sizes and overlaps, measured by rebuilding `CourtroomSetDressing.cs` against the FBX (Unity metres):
  1. The judge sits too high. His platform is at y 1.71 and his seat at y 2.10, but the bench top is only at y 2.015, so the seat is higher than the desk. This is also why his torn lap is visible.
  2. The three judges' chairs (backs to z 6.50, crests to z 6.52) cut into the dado rail and pilasters of the back panelling (from z 6.47).
  3. The remodelled dais steps (x up to 4.58, back to z 7.82) run about 20 cm into both judges' door frames (from z 7.61) and about 26 cm into the left side counter `JudgeSideCounterBase_-1` (x -4.95 to -3.89).
  4. Each bookshelf (x 6.46 to 8.44) straddles the edge of the raised side deck (ends at x 7.32, 15 cm high), so its inner half is sunk into the deck.
  5. The witness ledge cap (z 0.88 to 2.12) is longer than the witness box (z 1.01 to 1.89), so both ends hang in the air.

## Work in phases
Do ONE phase, hand it over for review (LOOP.md), and start the next one only when STATUS.md says so.

### Phase 1: clean image on the phone (C, D, E)
- Find the real cause of C by switching off one suspect at a time: AO, SMAA, deferred versus forward, then clip planes, then hiding the authored dais behind the remodelled bench. Capture each test on the A07. Report which one caused it before you fix it.
- Add a mobile quality path for Android. Keep the desktop look unchanged.
- Look into the torn robe (overlapping surfaces, z-fighting, skinning in the seated pose). If it is baked into the mesh, leave it: Phase 2 should hide it.
- Add one soft, shadowless light that keeps the judge's face readable at every head angle.
- Move the J1 camera closer so the judge is clearly the subject (about (0, 2.5, 2.75) worked in the mock-up, after Phase 2). Keep his face above the dialogue panel, and keep the portrait either fully visible or fully out of frame, never cut by the top bar. Do not change the default field of view (tests pin 38.89, 52 and 28).

### Phase 2: furniture positions and sizes (I)
Keep every object. Only move or resize it. Values that worked in the mock-up, as a starting point:
- Lower the judge's platform from y 1.71 to about 1.33, with the seat about 0.45 above it. Build a clean platform surface at the new height and trim the authored dais floor that would stick up through it. Extend the back panelling down to meet it.
- Update everything that uses 1.71: `JudgeSeat` and the flag position in `CourtroomBootstrap.cs`, `JudgeEntry` and `JudgeArrival` in `CourtroomOpeningSequence.cs`, the chair trim, panelling and `JudgeChair` in `CourtroomSetDressing.cs`, and any test that checks it. Check that the judge still walks in and sits correctly.
- Chairs: move about 10 cm forward so they clear the panelling. Widths about 0.78 for the presiding chair and 0.66 for the side chairs, with the side chairs centred in their wall bays (x about +/-1.47).
- With the judge lower, the bench hides most of his lap, so try a slimmer book rest. In the mock-up a little of the lap still showed, so adjust the height or the rest until no torn part is visible.
- Dais steps: about x +/-3.80 (lower) and +/-3.66 (upper), ending near z 7.3, so they clear the doors and the side counter.
- Bookshelves: about 1.12 wide at x +/-7.93, standing fully on the lower floor between the deck and the wall pilaster. Keep the clock centred above the left one.
- Witness ledge: shorten to about 0.8 so it stays within the box.
- Add an automatic check that lists any furniture pieces overlapping by more than 1 cm, with an allowed list for deliberate contacts. Run it before and after.

### Phase 2a: bring in Bilal's latest version, and keep everything we have improved (the owner's decision on 2 January 2027, D-469)
Do this **before** Phase 2b round 3. If you have already started round 3, commit it and merge afterwards.

**Merge, do not rebase and do not copy files over.**
- `git fetch https://github.com/bilalahmadsheikh/nizam-e-qanoon main`, check that the commit you get contains `bff2e620`, and merge exactly **bff2e620** into `nomosphere-on-bilal` with one merge commit. Newer commits wait for a later round. This is the one merge that is allowed here. Nothing goes to his repository.
- The new objects are about 11 MB, so the push may take a few minutes. Record no video until the merge is pushed.
- His service, app, corpus and retrieval files come in exactly as they are. Our side only touches `unity/` and the polish documents.

**The four files that clash** (tried in review; everything else merges by itself, but read the results):
| File | What to do |
|---|---|
| `CourtroomBootstrap.cs` | Take his start-up order (`CourtroomSurfaces`, `CourtroomLighting`, `CourtroomProps`, `arrival`) and delete our old `ConfigureLighting` with its helpers. Put back our `CourtroomRenderProbe.ApplyToScene()` after his props are built. |
| `CourtroomEventDispatcher.cs` | Take his version, which works for either counsel or the Judge as the player, and add our `Attend` call so that the Court looks at whoever is speaking (`player`, not always the defence). |
| `CourtroomOpeningSequence.cs` | Take his loop with `hurry`, and add our `SnapFocus(line.camera)` after the line is dispatched. |
| `docs/DECISION-LOG.md` | Keep both sides in full. Ours are now D-457 to D-469, so no number is used twice. |

**Keep list: our improvements. Every one of them must still be there after the merge.** Go through the list one by one and write "kept", "his version is better, because..." or "lost, and put back" for each:
1. No broken black lines or white dashes on the phone: wood without the 8 mm bevels, narrow-face shading, and the other Phase 1 fixes. His `CourtroomSurfaces.Apply()` swaps our wood materials for his shader, so this is the one most likely to come back.
2. The judge's steady face light. His `CourtroomLighting` has a judge rim but no face light. Look first, and add ours there if his face goes dark in any view.
3. The lowered judge's platform and seat (`CourtroomLayout`). His lights, such as `Judge Rim` and the bench spots, still aim at the old height, so subtract `JudgeDrop` and add `ChairShiftBack` where they aim at the judge.
4. Chairs clear of the panelling, steps clear of the doors, bookshelves on the floor, the shorter witness ledge, and the flag not inside a chair.
5. The old dais not drawn, and no loose planks.
6. The overlap test. His new piles, sheets, cups and back wall must be added to it. Small objects must lie on a surface, not float or sink, because our bench is lower than the one he placed them on.
7. The opening shot with the Quaid portrait whole, and the judge close enough to read his face.
8. Body clips that blend, people who do not move in step, the judge looking at the person he speaks to, walking at the clip's own pace, and the camera cutting in the opening.
9. Everything on the KEEP list at the top of this file, and everything Bilal added to the room.

**Then look at it on the A07.** He has only seen it on an emulator, so nobody knows yet how it runs on a real phone.
- His Low, Medium and High levels: frame count over 20 seconds in the hearing for each, and the start-up time.
- Phone pictures of the usual four views at the level the phone chooses by itself, beside our last ones.
- His log says that the app closed once in about six starts on the emulator. Start it ten times and write down what happens.
- Check on the phone that nothing is missing: small objects, glass and water, and text on the panels in linear colour.
- All tests of both sides, EditMode and PlayMode. Explain every test that fails. Do not loosen any.

If his look and ours disagree, his is the base and ours is added. If keeping one of ours would undo something he did on purpose, do not choose: list it under "question" for the owner.

Proof: the keep list with its answers, the overlap report, the four views before and after, the frame counts, start-up times, the ten starts and test totals. One short clip of the opening is enough.

After approval the order is: 2b round 3 (the newest list in REVIEW.md for 2b still applies), 2c, 2d, 2e, 2f, 3, 4, 5, 6.

### Phase 2b: character movement (asked for by the owner on 1 January 2027)
Updated for `nomosphere-on-bilal`. Use only the animation clips already in the project. If a new clip is needed, hand over to the owner with the source and licence. Do not change what anyone says, the hearing logic, the order of events, or how objections work (since D-429 of Bilal's log they may be made at any moment).

Bilal's version already has a camera director that cuts to the speaker and holds while the voice speaks, counsel who walk to the well and the rostrum, and reaction cuts (D-410, D-414). **Keep all of that.** Improve how the bodies move inside it; do not write a second camera system.

First record the clips listed under "Proof" on the current build. Then confirm each of these, and skip any that is already fine, saying so in WORKLOG.md:
- `JudgeAnimationBinding.Play` and `CourtroomAnimationBinding.Play` start body clips with `animator.Play(name, 0, 0f)`, which has no blending, so poses can snap.
- The judge looks down and hardly moves while he speaks.
- The change from walking to sitting is hidden by a camera cut.
- The mouth never moves. That stays in Phase 6.

Tasks:
- Cross-fade between body clips (about 0.2 to 0.3 s) and do not restart a clip that is already playing. Check that sitting and standing still end in the right place.
- While the judge speaks, he lifts his head and looks towards the person he is addressing, with small gestures from the existing clips. While he listens, he looks at the speaker. Small head movements only, no fast turns.
- When the player submits, counsel should be seen starting to speak before the cut to the next speaker. If the director already does this, leave it alone. It must not delay the backend call or the reply.
- Match walking speed to the walk clip so feet do not slide, for the judge and for counsel. Nobody may walk through furniture or stop in a walking pose.
- People who are waiting should breathe and shift slightly, and not all in step.

Proof: A07 clips of about 15 s each, before and after, with the same names: the judge walking in and sitting, the judge speaking, counsel submitting, and the witness being called and standing. If a clip cannot be recorded, say which one and why. Also test totals and one 20-second frame count.

### Phase 2c: nobody stands or sits inside solid furniture (asked for by the owner on 2 January 2027)
Do this after Phase 2b and before Phase 3. Picture of the fault: `phase-2c/witness-now.jpg`.

**The fault.** The witness stand is a solid block, and both the witness and her chair are sunk into it. Measured in `CourtroomModern.fbx` and the code (Unity metres):
- `WitnessStandBase` is one solid box: x 2.97 to 7.03, y 0.02 to 1.22, z 1.01 to 1.89. `WitnessStandTop` is a slab over it: y 1.22 to 1.37, z 0.99 to 1.65.
- The witness's feet are at y 0.72 at (3.70, 1.50), so she is about 65 cm deep in the wood.
- `WitnessChair_*` has its legs from y 0.22 and its seat at about y 0.84, so the chair is buried too. Only its back shows above the slab.

**The fix.** Turn the block into a real, hollow witness box:
- Panelled sides with a rail on top, a floor inside that she can stand on, and an opening with a step on the side away from the gallery. Build it from `WoodBox` pieces in the same wood and with the same panels as now, and stop drawing the solid base and slab. Keep the outside looking the same from the gallery.
- Floor height about y 0.22 to 0.35. The chair's legs already end at y 0.22, so the chair was made for a floor there. Put the chair on the floor.
- The inside needs about 0.9 to 1.0 m of depth. There is free space behind the box up to about z 2.6, before the side counter.
- The rail should reach between her waist and chest, about 1.0 to 1.1 m above the floor. Lower the reading ledge and the microphone to match, so they do not hide her face.
- Update what depends on her height: `WitnessStand`, `WitnessSeat`, `Witness Spot`, `Witness Rim`, the witness cameras, and the walkable area.
- When she is called, she must walk in through the opening and turn to the microphone. `CloseEnough` may settle a person up to 2.5 m from the mark, which would look like a jump through the wood. Do not let that be seen.

**Check everyone else the same way.** Extend `FurnitureOverlapTests`, or add a test beside it: for every person in each place they stand or sit, no part of the body may be inside solid furniture by more than 2 cm, apart from a seated person touching the seat and backrest. Include the judge, both counsel (desk, well and rostrum), the accused, the police officer, the clerk, the witness (standing and seated) and the gallery. The furniture list must include the witness box, the counsel desks, the clerk's desk, the rostrum, the railings and the pews. Write the list before and after, and fix what it finds by moving the person or the furniture. Report anything you leave.

**Torn clothes (asked for by the owner on 2 January 2027).** Picture: `phase-2c/witness-clothes-before-after.jpg`.

Cause, measured in Blender on the `*Rigged.fbx` files: the meshes are cut along their seams, and the two sides of a cut often follow different bones. Standing still there is no gap. As soon as the body moves, the cut opens and the cloth looks torn.

| Model | Vertex pairs at a cut | Opened by more than 1 mm in a small test pose | Widest gap |
|---|---|---|---|
| Witness | 5,957 | 2,299 | 199 mm |
| Judge | 5,175 | 1,463 | 104 mm |

The defence lawyer, prosecutor and accused are cut in the same way. The police officer is not. This is very likely the cause of the judge's torn lap too, which Phase 1 took for a fault baked into the mesh.

Fix, tested in Blender (no pair opened by more than 1 mm afterwards, in the same pose):
- When the model is imported, find the vertices on open edges that share a position (within 0.0005 of the model's height). Give each such group one shared set of bone weights, the average of the group, kept to 4 bones, and one shared position. Leave UVs, normals, triangles and the FBX files as they are.
- **Sharing the weights is not enough on its own.** It closes the cuts, but the cloth beside them then stretches into streaks. In a walking pose the number of badly stretched edges went up: witness 94 to 217, judge 50 to 78, defence lawyer 0 to 26. So after sharing, also smooth the weights over neighbouring vertices (10 to 40 light passes, leaving the fingers alone). That brought the lawyer back to 0 and cut the longest streak on the witness from 20 to 7 cm and on the judge from 7 to 4 cm. Some stretching stays where the robe and the shawl follow the legs. Picture: `phase-2c/stretch-check.jpg`.
- **Keep the arms of the judge, the witness and the defence lawyer locked** (`CourtroomSculptedArms`). Their hands were modelled joined together. Even 15 degrees of arm movement pulls the fingers into spikes, and no weight fix cures that. Give them no gesture that moves the arms, and check that the blending from Phase 2b does not move them for a moment either. Feet were fine in every pose tested.
- Do it in an import step for the rigged characters, not at run time. Do not rebuild the prefabs or animator controllers: a fresh rebuild left `Judge.controller` with no states before (D-280).
- A few real holes remain, for example at the back of the shawl. Use the double-sided shader that the judge already has for the other cut characters, so that a hole shows cloth and not the room.
- White specks along seams may also come from the texture's unused background bleeding in at a distance. Check this after the fix. If it is so, pad the texture edges.
- Add a test that poses each character in the clips the game really uses (stand, walk, sit, speak, listen) and fails if a pair opens by more than 1 mm. Also report every edge that grows to more than 3 times its length, by body part, before and after. The fix must not make that number worse.
- Phase 2e gives these three characters separate hands. Remaking these three characters with their arms apart would cure it properly. That needs new models, so it is the owner's decision and not part of this phase.

**Burnt-looking clothes and dirty hands (asked for by the owner on 2 January 2027).** Picture: `phase-2c/painted-marks-before-after.jpg`.

Cause: the marks are painted into the base colour textures (`<Name>Rigged_BaseColor.png`). The same marks show with no lighting at all, so no light or shader change will remove them.
- Witness: brown blotches over the beige kameez and shalwar, and pale brown flecks along the shawl's border, which read as scorch marks.
- Defence lawyer: dark purple-black smears between the fingers and at the cuffs, and skin colour spilled on the edge of the sleeve.

Fix, tried on copies in Blender and good enough to follow:
- Work only inside the area of the texture that this character's own triangles use. Each texture is a sheet shared by several people, and the witness uses 13.5% of hers, the lawyer 8.1% of his.
- Beige cloth: replace the large soft colour changes with their local average (Gaussian of about 14 px at 2048, counted only over beige cloth) and keep about 80% of the fine weave. Leave out the skin of her forearms, which my test wrongly included, and keep the embroidery at the neck.
- Hands (the defence lawyer's own hands are replaced in Phase 2e, so leave hers alone; use this only for other characters that need it): where a pixel is much darker than the skin around it (below about 86% of the local average), lift it towards about 84% of that average. This leaves a soft shadow between the fingers instead of a black smear.
- My test did not touch the shawl's border or the spilled skin colour on the sleeve. Do both: calm the flecks so the border reads as a woven pattern, and give the sleeve edge the suit's colour.
- Save the result as new files and point the `*RiggedHero` materials at them. Keep the original textures. Commit the script that makes them, so it can be run again.
- Look at the judge, the prosecutor, the accused and the police officer in the same way and report what you find. Clean only what shows in the game's own views.
- `<Name>_BaseColor.png` (4096) has the same layout and is a little sharper, but it has the same marks. Do not switch to it here: it costs four times the memory. Packing each person's own part into a smaller texture belongs to Phase 5.

**Proof.** Phone: Witness W1, Judge J2 and Full Court Centre, before and after. One clip of the witness being called, walking in and standing, and one of her sitting. Close desktop frames of her shawl and of the judge's lap, before and after, in the same pose. The same for the witness's kameez and the defence lawyer's hands. Desktop close-ups of the box from the front, the back and above. The before and after lists, test totals and one 20-second frame count.

### Phase 2d: less boxy furniture (the owner's remark on 2 January 2027)
**Since Phase 2a:** Bilal's surfaces already give the wood variation and wear, and he added small objects and rounder rail balls. Keep that and skip what it covers. What is left here is shape: rounded edges that the phone can show, shaped tops, chairs and rostrum.

The room's added pieces are plain boxes with one even wood. Phase 1 also took the 8 mm rounded edges off on the phone, because they were thinner than a pixel and broke into white dashes. That was right for the dashes, but it left the phone version with perfectly sharp corners.

Work on what the cameras see closest, in this order: book rest, bench top and its front edge, judges' chairs, rostrum, witness box rail and reading ledge, counsel desks, bookshelves, case bundles.
- **Rounded edges big enough for the phone.** Use 2 to 3 cm on large pieces (bench top, chair crests and arms, rostrum top, rails) with two or three smooth steps, so they are wider than a pixel in the normal views. Keep small mouldings as Phase 1 left them. If a white dash comes back, that edge is still too thin: make it wider or leave it sharp.
- **Real shapes instead of slabs.** Give tops an overhang and a shaped front edge, chairs a slightly curved back and padded, buttoned upholstery, and the rostrum a base and a cap. Build them in code as now. No downloads without the owner.
- **Wood that is not perfectly even.** Slight colour differences between boards, darker corners and joints, a little wear and shine where hands rest. Put the darkening into vertex colours or a texture, which costs the phone almost nothing.
- **Less repetition.** Vary the height, lean and depth of the books and turn the bundles a little.
- Keep the same sizes, positions and decorations, and run the overlap tests again. Count the triangles added and the frame rate. If it costs more than 1 fps, say so and cut the least visible part.

Proof: the usual four phone views before and after, desktop close-ups at 1920x1080 or larger of each reworked piece, test totals, triangles added and one 20-second frame count.

### Phase 2e: separate hands for the defence lawyer, the witness and the judge (asked for by the owner on 2 January 2027)
Picture of the test: `phase-2e/separate-hands-test.jpg`.

**The fault.** These three were modelled with both hands melted into one lump. No texture or weight fix can part them. The prosecutor, the accused and the police officer have clean, separate hands with fingers.

**The fix, tried in Blender on the defence lawyer.** Cut off the joined hands at the cuffs and give her a pair of separate hands from another of our own characters. No new models and no downloads.
- Donor: `PoliceOfficerRigged.fbx`. Each of his hands is one clean patch of about 2,450 triangles below the sleeve, with open fingers. Her joined hands are one patch of 3,548 triangles, x -0.062 to 0.077 and z 0.533 to 0.617 of her height.
- Size: 0.86 of the officer's hand suited her. Use a similar size for the witness and about 1.0 for the judge.
- Pose: one hand resting over the other in front of the body, with a small gap or a light touch and no fingers inside each other. That keeps the calm look they have now. Show a second pose too, with the hands slightly apart.
- Skin: match the colour to the character's own face and wrists. Give the hands their own small texture cut from the donor's, so nothing else in the shared sheet changes. The judge keeps his white cuffs.
- **The wrist is the hard part, and my test did not finish it.** From the side a gap shows between the left wrist and the cuff. Add a short forearm that runs up inside the sleeve along the line from elbow to wrist, and close or double-side the cuff. Trim the ragged edge where skin met sleeve. Check from the front, both sides and above.
- Weights: each hand follows its own hand and finger bones. In the present rigs of the lawyer and the witness both hand bones sit at almost the same point, so place the wrist and finger bones correctly for the new hands.
- Save as new files with a repeatable script, and keep the originals. Do not rebuild the prefabs or the animator controllers (D-280).

**What may move afterwards.** The sleeves are still joined to the body in all three models: I found no height at which the arms come away from the body as separate pieces. So keep the shoulders and elbows locked, and allow small movements of the wrists and fingers only. If you find a clean way to cut the sleeves free, write it down as a proposal and do not build it.

**Check that it really is fixed.** Add a test that the left and right hand share no triangles and no vertices, and that in every clip the game uses no edge in the hands grows to more than 1.5 times its length. If one character cannot be done well, leave that one as it is and say so.

Proof: desktop close-ups at 1920x1080 or larger of both hands from the front, both sides and above, for each of the three, before and after. Phone: Judge J2, Witness W1 and counsel at the rostrum, and one clip of counsel speaking.

### Phase 2f: fast on every phone, best on good phones (asked for by the owner on 2 January 2027)
**Since Phase 2a:** build on Bilal's `CourtroomQuality` (Low, Medium, High, kept as the player's choice). Do not write a second system. What is missing is the part the owner asked for: every phone starts on Low today, whatever it can do. Add the automatic choice, the correction from real frame times, and a "Best" level only if High leaves room for it. Use his names for the levels in the table below.

The game runs at about 14 to 18 frames a second on the Samsung A07 and uses the same settings on every phone. It should run smoothly on a weak phone, and use what a strong phone can do, by itself.

**1. Measure first.** Use the switches in `CourtroomRenderProbe` (`shadows`, `ao`, `smaa`, `postfx`, `deferred`, `hide`, `lodbias`) and add one for the drawing resolution. On the A07, in the same hearing state, count 20 seconds with one thing off at a time and write a table: what each costs in milliseconds, and whether the processor or the graphics chip is the limit. Also find out why the phone never showed more than 30 frames a second, as the worklog notes. Cut the dearest things first. Do not guess.

**2. Make it cheaper for everybody, with no visible change.** For example: lights that reach nothing, shadows on objects that cast none worth seeing, work repeated every frame, rows of furniture that can be drawn together, skinned people who are off screen.

**3. Quality levels that choose themselves.**
- Four levels: Low, Medium, High and Best. Put them in one place (one class or asset), not spread through the code. `MobileQuality` stays for the mouldings.
- First guess at start-up from the phone's memory, graphics chip, processor cores and screen. Do not keep a list of phone models.
- Then correct it from real frame times while the game runs. First change the drawing resolution in small steps (not below 70%), and only then the level. Go down after about 3 slow seconds and up only after about 20 good ones, so it never flickers between two looks. Change a level only at a camera cut, never in the middle of a shot.
- If the phone gets hot and slows down, step down quietly.
- Remember the result for the next start. Log the chosen level, the resolution and the frame rate, and no device identifiers.

| | Low | Medium | High | Best |
|---|---|---|---|---|
| Aim (frames a second) | steady 30 | 30 to 45 | 60 | 60, or the screen's own rate if it holds |
| Drawing resolution | 70 to 85% | 85 to 100% | 100% | 100% |
| Shadows | judge and speaker only, or soft blobs | one light, soft | main lights, soft | all, high |
| Corner shading (AO) | off | off or half | on | on |
| Edge smoothing | fast | fast | SMAA | SMAA high |
| Extra fill lights | fewest | some | all | all |
| Textures | half size for what is far away | full | full | full |

The table is a starting point. Your measurements decide the final values.

- Every level keeps the same room, furniture, decorations, people, words and timing. Text on screen always stays at full resolution.
- Settings get one row: **Automatic** (the default), Smooth, Balanced, Best looking.
- Movement and timers must not depend on the frame rate. Check walking, the camera, the objection window and the reading time at 30, 60 and 120.

**4. Goal and honesty.** On the A07: at least 28 frames a second on average in the hearing, with no second under 24. If that cannot be reached before the baked light of Phase 4, say what was reached and what still costs the most. There is only one test phone, so the High and Best levels can be forced on and looked at on the PC, but their speed on a strong phone is **not proven** until somebody runs it on one. Write it that way.

Proof: the cost table, the frame count at each level on the A07, a 10-minute run with the frame rate and level every 10 seconds, the usual four phone views at Low and at the level chosen automatically beside the old look, desktop pictures of all four levels, and tests for choosing, stepping down, stepping up and not flickering.

### Phase 3: daylight and colour (A, B)
**Since Phase 2a this is mostly done by Bilal** (sun through cut window openings, linear colour, new lights and grade, his D-430). Do not rebuild it and do not make the separate wall FBX. What is left is a check on the phone: sun patches visible, faces readable, panels and Urdu text clear, and no light that costs time and shows nothing. Use the points below only as a checklist.

- Cut real openings for the six windows. Do not re-export the 39 MB `CourtroomModern.fbx`. Make a small separate FBX with only the two side walls cut open, load it the way `CourtroomWindowReveals` is loaded, and hide the two original walls. Note that the environment root is scaled (-1, 1, -1).
- `CourtroomWallFinish.cs` looks for the names `SideWall_-1` and `SideWall_1`. Keep it working.
- Stop the `ExteriorPhotoBackdrop_*` and `ExteriorForegroundSlice_*` planes from casting shadows, but keep them visible through the windows.
- Aim the key light so sun patches land on the floor of the well and on one side of the bench panelling. In Blender, a light travelling in Unity direction (-0.80, -0.50, 0.42) did this.
- Switch to Linear colour space, then retune light intensities, exposure and material colours. Remove any fill light that is no longer needed.
- Linear also changes two other things, so check them: textures built in code that hold data, such as `CreateCurtainNormal()`, must be created as linear; and semi-transparent UI panels will look different, so compare every screen with the "before" pictures.

### Phase 4: baked lighting (F)
- First write a short plan in `phase-4-plan.md` in this folder: how the static room becomes a saved scene, which objects stay dynamic, what happens to the runtime set dressing and the NavMesh, the expected APK size increase, and the risks. Then hand over to the owner. Build nothing until the owner approves.

### Phase 5: weight (G)
- Reduce the characters and desks towards the budgets in unity/PERFORMANCE.md. Keep faces and hands as detailed as possible. Keep the original files. Check that rigs and animations still work.

### Phase 6: mouth movement (H)
- Add a simple jaw-open shape to the judge first and drive it from the loudness of the voice audio. Extend it to the other speakers only after the judge is approved in review.

## Proof needed after every phase
- Before and after screenshots from the same camera views, taken from the real app on the A07 and saved in docs/nomosphere-polish/phase-N/. Look at them yourself and list what is still wrong.
- Frame time on the A07 before and after, from the same fixed camera (`HardLock` in `CourtroomCameraController` exists for this). If a phase makes it slower, say so clearly.
- Full test results. Never delete or loosen a test to make it pass.
- A new entry in docs/DECISION-LOG.md, using the next free D-number.
- If the phone is not connected, say "not checked on the phone". Do not guess.

## Rules
- Make the smallest change that works. Do not move to URP or upgrade Unity.
- Do not download new models or textures. If one is needed, hand over to the owner with the source and licence.
- Commit and push only to `nomosphere-on-bilal`. Never force-push or push to any other branch. Never merge, apart from Bilal's bff2e620 in Phase 2a.

Begin with "Start here", confirm findings A to I, then do Phase 1 only.
