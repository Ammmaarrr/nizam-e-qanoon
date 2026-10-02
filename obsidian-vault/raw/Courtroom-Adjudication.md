---
tags:
  - simulation
  - aim10
  - design
---
# Courtroom Adjudication, Memory and User Cases (design, 2026-09-27)

Status: **all six steps built and tested** (steps 1-5 on 2026-09-28, service `d2a8480`, `fab9378`, `8fa329f`, Unity client `9d43b62`; step 6, user-built practice cases, on 2026-10-02). Built on the Ahmed appeal first, then user-built cases. See [[raw/Courtroom-Sim]], [[raw/Decisions]].

## Problem (as of 2026-09-27)
- Trial mode's "verdict" is a fixed procedural summary; it never decides the case (`service/app/trial.py`, deliberately, after free-text grading proved unreliable: `service/WITNESS_GROUNDING_FOLLOWUPS.md`).
- Appellate mode (judge_v1 study) is stateless: the client resends the raw transcript every turn; the closing round only "reserves its order".
- Nothing remembers which arguments were made, answered or conceded, or what the bench is waiting on.

## Decision engine: who decides what
1. **Legal rules decide the possible outcomes** (fixed, lawyer-reviewed, per case type). Criminal appeal: any material link not proved → acquit (s. 423(1)(b) CrPC); prejudicial trial defect → retrial; all links proved → dismiss; excessive sentence → reduce. Civil appeal: Order XLI CPC.
2. **The hearing decides each issue's status** (proved / not proved / open). An AI assessor proposes status changes, allowed only with an exact transcript quote plus a record reference or packet authority. Confidence or repetition changes nothing (the judge_v1 anti-sycophancy principle).
3. **Outcome = rules applied to issue statuses**, computed, not generated. The AI only writes the reasoned judgment and cannot change the outcome; a validator checks every issue is addressed and every citation is in the packet.
- A fine-tuned model may assess issues or give a second-opinion outcome that flags disagreements; it never decides alone.

## Case memory (the case diary, per case, on the server)
| Layer | Holds |
|---|---|
| Case record | packet facts + authorities (static) |
| Transcript | every turn of every hearing |
| Argument register | each argument: side, issue, claim, support, answered/unanswered |
| Concessions | admissions binding the conceding side |
| Bench notes | provisional view per issue, pending bench questions |

- AI turns read the memory (summary, open arguments, concessions, pending questions, last few turns), not the whole raw transcript, so small local models keep early points.
- Hearings adjourn and resume across sessions; the judge recaps at the start of each hearing.
- The verdict is computed from the full memory across all hearings; feedback cites it ("D-5 unanswered for two hearings").

## Build order
1. Server-side case diary: per-case transcript + state, multiple hearings, adjourn/resume. **Built**: `simulation/service/app/diary.py`, tests in `service/tests/test_diary_api.py` (6 tests; service suite 70 passed). API: `POST /diaries`, `GET /diaries`, `GET /diaries/{id}`, `POST /diaries/{id}/turns` (`advance: false` keeps arguing within a round), `POST /diaries/{id}/adjourn`, `POST /diaries/{id}/resume` (deterministic recap from the stored record: last submission, pending bench question/direction, adjournment note). Stored in `service/runtime/diaries/` (git-ignored). Reuses the frozen judge/State pipeline via a shared `generate_reply`; `/session/respond` is unchanged in behaviour. Not yet wired into the Unity/Flutter clients.
2. Argument register + concessions. **Built** (`simulation/service/app/register.py`, `tests/test_register.py`):
   - Each argument: id (`A-n` appellant, `S-n` State), side, issue, claim, verbatim quote, cited authorities, answered/unanswered, `method` (`model` / `heuristic` / `packet`).
   - State counsel's replies are registered from the packet argument itself (no model call); the packet's "accepts that…" sentences become State concessions.
   - Counsel's submissions: the model only groups numbered sentences and names the issue (`prompts/register_v1.txt`), so quotes are cut from counsel's own text; unknown issues are re-filed by vocabulary; skipped substantive sentences are still indexed; model failure falls back to deterministic indexing.
   - Bare "section 161" / "Article 122" resolve to the one statute authority that owns the number.
   - A submission engages the other side's open arguments on the same issue (plus ids the model names, if real, open and opposing).
   - Concessions come only from explicit phrases, with denials ("does not accept that") excluded.
   - Memory: judge and State counsel get `case_memory` (arguments with status, concessions) plus the last 24 turns; the frozen study payload is unchanged when no memory is sent.
   - Latency: on this PC one judge reply takes ~5 min and indexing ~2.5 min (qwen3:4b, mostly CPU), so the reply returns first and the turn is indexed in the background; the next submission, adjournment, resume or `GET ?wait=true` settles it first, and unindexed turns are caught up after a restart. When State counsel speaks next, counsel's turn is indexed first.
   - The resume recap lists unanswered submissions and the number of binding concessions.
3. Issue record + bench notes. **Built** (`service/app/issues.py`, `prompts/issues_v1.txt`, `tests/test_issues.py`):
   - Every packet issue starts `open`; a status changes only on an argument with verifiable support (a packet authority it cites, or ≥3 content words shared with that issue's agreed-record passage). Unsupported submissions never reach the model.
   - Direction rule: the State bears the burden, so State arguments can only move an issue to `established`, the appellant's only to `not_established`; an assessed issue is not re-opened. The model proposes, the code checks (basis ids, direction, packet-only citations) and logs every change with its basis; a failed or invalid proposal changes nothing.
   - Bench notes: each judge reply's question (or "Counsel, …" direction) becomes `Q-n` under an issue; only a later argument on that issue answers it.
   - Judge reads issue statuses and open questions and is told to aim its question at an open issue; the recap lists pending questions and decided issues.
4. Verdict. **Built** (`service/app/verdict.py`, `prompts/verdict_v1.txt`, `tests/test_verdict.py`; rules in `simulation/legal/decision_rules/`, draft pending legal review, kept **outside** the packet folder because the study fingerprints that folder):
   - `POST /diaries/{id}/verdict` after closing submissions: outcome computed by the case's rules over its material issues (Ahmed: identification, recovery, chain; any not established → acquittal under s. 423(1)(b) CrPC, else dismissal). Operative order is a fixed template.
   - Reasons: the model writes one paragraph per material issue; each must cite its basis argument ids, use packet citations only, cite no invented argument and not contradict the outcome, or it is replaced by a paragraph built from the record. Feedback is deterministic from the register (issues won/lost/unargued, unanswered submissions, concessions, unanswered bench questions). Delivered once; status `decided`.
5. Case-diary screen in the Unity app. **Built** (`unity/Assets/Scripts/CaseDiaryContracts.cs`, `CaseDiaryFormatter.cs`, `CourtroomPresentation.CaseDiary.cs`; diary support in `CourtroomSimulation.cs`, `BackendClient.cs`; tests `Assets/Tests/EditMode/CaseDiaryClientTests.cs`):
   - Case menu button "Switch to Appeal Hearing / Trial Practice" (saved in PlayerPrefs `NizamEQanoon.HearingMode`; `NQ_UNITY_MODE` still overrides).
   - Appeal hearings run on the backend diary: the case (id in PlayerPrefs `NizamEQanoon.CaseDiary`) continues across sessions, an adjourned case resumes with the recap, closing submissions trigger the verdict.
   - "Case Diary" panel: judgment, issue record, pending bench questions, both sides' submissions, concessions, hearings; buttons Adjourn / Resume / Deliver Verdict / New Case. Urdu labels added.
   - Diary requests use a 30-minute timeout (a local-model turn can take minutes).
6. User-built practice cases. **Built 2026-10-02** (`service/app/cases.py`, `drafting.py`, `static/case_builder.html`, `tests/test_user_cases.py`; Unity `CourtroomPresentation.CaseLibrary.cs`, `CaseFileFormatter.cs`, `Tests/EditMode/CaseLibraryClientTests.cs`):
   - Guided form at `http://<service>/builder` (English headings with Urdu): case, record facts (each a short name), trial finding, grounds, State position, authorities, issues (question, record passages, evidentiary limits, material yes/no), State arguments. `POST /user-cases` turns it into a packet in the Ahmed format under `service/runtime/user_cases/<id>/` (git-ignored, this machine only) and loads it before the case exists; every problem is listed at once (422).
   - Upload: `POST /user-cases/draft` reads .txt/.md/.pdf/.docx in memory (not stored) and fills the form for review. Facts are always the file's own paragraphs (the local model only picks paragraph numbers); evidentiary limits are never pre-filled (a live qwen3:4b run inverted the record in its proposed limit). With the Google provider no model is used: a client file never leaves the machine.
   - Authorities: the official catalogue (`legal/authority_catalogue.yaml`, Pakistan Code / Supreme Court URLs from the Ahmed packet) or a user-added https source on an official government host, confirmed by the user (`origin: user-confirmed`). The case type adds what its rules need (criminal appeal: CRPC-423, QSO-117-122, SC-RAJA-KHURRAM-2020).
   - Engine: each case gets its own register, assessor, verdict writer and State-argument schema (`CaseEngine`); decision rules come from the case type (`DecisionRules.for_case`), material issues from the form. Diaries carry `case_id`; deleting a case deletes its diaries. The study endpoint `/session/respond` still accepts only `ahmed_appeal`, and the Ahmed packet loads with its fixed State argument ids.
   - Label everywhere: "Unreviewed practice case built by the user: practice only, not legal advice or a prediction of any real outcome."
   - Unity: appeal home → Choose Case (list from `GET /cases`, Build a New Case opens the builder in the browser); each case keeps its own diary (PlayerPrefs `NizamEQanoon.CaseDiary.<id>`, the built-in keeps the old key); home, header, opening caption and spoken opening, Case File and Case Diary name the chosen case.
   - Live check (qwen3:4b, 2026-10-02, 25.5 min): upload draft in 271 s with verbatim facts; a five-submission appeal on a user case, judge citing only the case's authorities and record tags, State counsel answering from the case's own arguments; both material issues decided from the user's evidentiary limits; acquittal under s. 423(1)(b) CrPC. It exposed that party labels ("appellant", "complainant", "State") counted towards limit overlap, so a generic opening sentence became an issue's basis; they are now excluded (`issues.GENERIC_STEMS`, regression test).
   - Limits: one case type (criminal appeal against conviction); no reviewer workflow for user cases; Urdu wording needs native review.

## Data for realism (see `ml/courtroom_corpus/`)
- Written judgments (LHC / SC, official portals): main source to derive decision rules, train the assessor, and test the engine against real outcomes.
- SC hearing recordings (YouTube, via the corpus pipeline): speaking style of counsel and bench, as retrieved prompt examples, not fine-tuning. As of 2026-09-27 only a ceremonial video is fully processed; three real hearings are pending (RTX 4060 PC over Tailscale/SSH).

## Research boundary
The Ahmed packet and the frozen judge_v0/judge_v1 comparison stay untouched; these features are product features, not study data.
