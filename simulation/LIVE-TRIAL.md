# The live trial: three parts to play, five witnesses, no clock (D-429)

What changed on 28 December 2026. `EXAMINATION-AND-OBJECTIONS.md` still sets out the law of examination, the witness's
account and how a judgment is weighed; where the two differ, this file is the current one.

## The court never stops for the player

There is no objection window. The player's objections (or the Judge's rulings) stand on screen for the whole hearing and
may be pressed at any moment: while the question is being put, while it is being answered, or after.

What a late objection can still do is the law's own distinction (`J-LATE`, and Article 137 of the Qanun-e-Shahadat Order):

| When | Objection to the form of the question (leading, argumentative) | Evidence the law shuts out (hearsay, opinion, inadmissible) |
|---|---|---|
| Before the answer is in | Ruled on; if sustained the witness does not answer | The same |
| After the answer | `too_late`: waived | Ruled on; if sustained the answer is `struck` from the record |

One case is accepted as it is: an objection pressed in the instant after the client has told the service to go on is
ruled as a late one.

## Who the player is

| Part | What the player does |
|---|---|
| Defence counsel | Cross-examines the State's witnesses, objects, may call a witness, sums up |
| State counsel | Examines the State's witnesses in chief and again after the cross, cross-examines the defence witness, sums up |
| The Judge | Hears two AI counsel, rules on their objections, may disallow a question or strike an answer, puts the circumstances to the accused under s.342, asks questions, and pronounces judgment on the points chosen. A High Court review then says whether it can stand |

Opposing counsel objects as the level and the drawn seniority allow (`TAKES`, `IDLE` in `trial_flow.py`). Counsel and the
bench speak from checked lines where the file has them, so a planned question needs no model and comes at once.

## Lengths, witnesses and what varies

| Length | State's witnesses | Defence witness |
|---|---|---|
| Short | PW-1, the neighbour | none |
| Medium | PW-1, PW-4, the investigating officer | DW-1, a pharmacist, if called |
| Long | PW-1, PW-2, the complainant, PW-3, the medical officer, PW-4 | DW-1, if called |

Each hearing draws one value for each variable in `cases/ahmed_appeal/trial/cast.yaml` from its session id: how and when
the FIR was lodged, how the knife was recovered, whether the CCTV was examined, how senior State counsel is, how patient
the Judge is, how composed PW-1 is, and what the defence witness can produce. The case file tells the player the drawn
facts before court sits. The order of the trial is the Code's: State evidence (s.265-F), the accused examined (s.342),
the defence asked for its evidence, summing up in the order of s.265-G, judgment (s.265-H).

## The law on screen, and hints

`legal/build_courtroom_law.py` reads 73 provisions and 23 judgment paragraphs from the corpus, as at a date, into
`legal/evidence/courtroom_law.yaml` with their record ids. When anyone names one of them the service sends its card and
the client opens it at the right, over nothing that is playing. A provision outside that file is read from the corpus on
request (`GET /sessions/law?ref=PPC-497`). No text or number in a card is typed by hand or by a model (INV-1).

Hints (`GET /sessions/{id}/hints`) come from `trial/hints.yaml`, chosen by part, stage, witness, the drawn variables and
what is already on the record; each names its laws by id. "Ask the adviser" (`POST /sessions/{id}/strategy`) puts the same
packet to the model for advice on this record; with no model it says the adviser is unavailable and shows nothing in its
place (D-364). A hint says what the law allows; it does not tell the player what to do.

## Is it fair?

`evaluation/trial_balance.py` plays whole hearings against the scripted court. 16 games for each part, length and level:

| Part | Careful player | Idle player |
|---|---|---|
| Defence, wins | 81-100% | 0% |
| State counsel, wins | 56-100% | 0-6% |
| The Judge, judgment upheld | 100% | 0% |

These are scripted players; no person has been measured yet.

## Playing it

The bar at the foot right holds the objections (F1 to F7) or the rulings (F1 to F4). V changes the view (director, third
person, first person), C the shot, N the counsel's notes, B the law last named. The part and the length are chosen on the
case file's first page; `POST /sessions {difficulty, role, length}` starts a hearing without the client.
