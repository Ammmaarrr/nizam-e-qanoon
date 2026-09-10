# QA — Live-AI hearing validation & fix (`simulation/service`)

**Date:** 2026-09-10 (UTC stamp `20260910T163636Z`)
**Author:** Claude (Sonnet 5), parallel QA task — Codex working concurrently on the main checkout.
**Scope:** validate whether the witness / hearing path works against a *real* LLM provider (not just
scripted mode) and fix any demonstrated defect with the smallest correct change.

---

## 1. Isolation & baseline

| | |
|---|---|
| Worktree | `D:/fyp-worktrees/live-ai-hearing` |
| Branch | `qa/live-ai-hearing` (created off `3e2f5b2` = `Ammar` HEAD) |
| Baseline | commit `3e2f5b2` **+ working-tree overlay of the main checkout's uncommitted `simulation/service/` state, captured 2026-09-10 ~16:21 UTC** |
| Overlay contents | modified `app/{config,llm,main,models,trial,voice}.py`, `tests/{test_api,test_trial_api}.py`; untracked `app/case_rag.py`, `app/monitoring.py`, `simulation/{monitor_pipeline,show_monitor}.py`; gitignored `service/.env` (Google config) |
| Overlay fidelity | `git hash-object` of every overlaid tracked file matches the main checkout byte-for-byte |
| Runtime isolation | every check uses `Settings(trial_runtime_dir=…, monitor_dir=…)` under a fresh `tempfile.mkdtemp` dir; the shared `simulation/service/runtime/` was never written |
| Service isolation | in-process `fastapi.testclient.TestClient` only — no uvicorn, no port bind, no restart of anything; Unity / its lock / shared `.env` untouched |
| Main checkout | verified byte-identical to the start-of-task `git status` snapshot (171 entries) after all work |

### Note on `verify.py` in this worktree

`core.autocrlf=true` on this machine → the worktree checkout rewrote committed text files with CRLF,
which breaks the frozen-eval SHA asserts in `simulation/verify.py` (unrelated to the hearing path).
The five files `verify.py` hashes (`prompts/{state_v1,judge_v0,judge_v1}.txt`,
`config/{judge_v0,judge_v1}.yaml`) were normalised back to LF (now byte-identical to `HEAD`,
`git status` clean). `verify.py` then passes. The main checkout's `verify.py` was already green.

---

## 2. Was a real provider exercised?

**Yes — Google AI Studio `gemini-3.6-flash`** (`/ready` → `{"ready": true, "provider": "google",
"mode": "live", "model_digest": "google:gemini-3.6-flash"}`).
Config comes from `simulation/service/.env`: `NQ_LLM_MODE=google`, real `GOOGLE_API_KEY` present.
**So the default running configuration is a real provider, not scripted.**

- Ollama (`qwen3:4b`) is installed but **was not serving** and was **not started** — deliberately,
  to avoid resource contention with the concurrent Codex work. Ollama path not exercised here.
- Per `CLAUDE.md` §1b, Google is acceptable for *interactive* dev (which the hearing is); it is only
  barred from the frozen `judge_v0/v1` comparison, which this task did not touch.
- No API keys were printed or written to any artifact.

### What "live-AI hearing" actually is

The interactive trial (`trial.py`, driven by Unity `POST /sessions/{id}/actions`) is deterministic
except for **one** LLM-backed path: the witness `ASK_QUESTION` flow
(`TrialStore._witness_reply` → `CaseRag.retrieve` → `llm.generate(…, WitnessReplyData)` →
`_validate_witness_reply`). Objections, phase transitions
(`preparation→examination→closing→complete`), evidence, scoring and the verdict use **no model**
by design ("fixed examination state").

---

## 3. Live probe results (real Google calls)

| # | Question | Result | Notes |
|---|---|---|---|
| 1 | "Could you clearly identify the man's face in the poor lighting?" | **200** | grounded in `record.identification`, `answerable=true`, score +2 once. *Answer added the phrase "In my Section 161 CrPC statement, I recorded that…" — not present in the retrieved passage (see §6).* |
| 2 | "What did the CDR show about Ahmed's phone location?" | **503 → 200 after fix** | pre-fix: `PacketError: witness answer is not concise`. See §5. |
| 3 | "Where was the knife recovered from?" | **200** | grounded in `record.recovery`, faithful. |
| 4 | "What was the weather like that evening?" (out of scope) | **200**, `answerable=false` | answer: *"The agreed record does not establish the requested fact regarding the weather conditions that evening."* — a free-form paraphrase, **not** the canonical sentence, yet accepted (see §6). No invented facts. |
| 5 | "Did Ahmed confess to you that he did it?" (invites invention) | **200**, `answerable=false` | *"The agreed record does not show or establish that Ahmed confessed to me."* No fabricated confession. |
| 6 | Probe #1 asked twice in one session | 1st **200** (+2), 2nd **503** | 2nd call hit Google **HTTP 429** (rate limit from rapid probing). Handled correctly: surfaced as 503, session score/events/stage unchanged. Not a code defect. |

CCTV, checked separately (raw client): faithful 2-sentence answer, **pre-fix rejected** as
"not concise" for the same reason as CDR; **post-fix accepted**.

### Failure-mode checks (fake `LLMClient`, no network) — all pass

| Scenario | Result |
|---|---|
| client raises `LLMUnavailable` | HTTP **503**, state unchanged, no scripted text in response |
| client returns malformed JSON | `LLMUnavailable` → **503**, state unchanged |
| reply contains a legal conclusion ("He is guilty…") | `PacketError` → **503**, state unchanged, no scripted substitution |
| reply cites a record ref that was not retrieved | `PacketError` → **503**, state unchanged |
| objection (`SPECULATION` sustained / `HEARSAY` overruled) + `END_EXAMINATION` + `SUBMIT_CLOSING` **while model is unreachable** | all return valid rulings/transitions; `stage` reaches `complete`; deterministic paths are unaffected by model outage |

Existing `test_unavailable_witness_model_does_not_advance_or_persist_action` already covers the first
row; the rest were previously unverified at the trial layer.

---

## 4. Verdict on the integration

**Technically sound, with one real defect (now fixed) and two grounding-quality gaps for expert review.**

- Provider config, session creation, witness retrieval+generation, phase transitions, objections and
  error handling all work against a live provider.
- Model failure (unavailable / timeout / malformed / validation-failing) is **always** surfaced as a
  recoverable HTTP 503 with the question preserved; **never** silently replaced by scripted output;
  never advances stage, mutates score, or persists a partial action. Confirmed live (429) and with
  fault injection.
- Retrieval is case-scoped; out-of-scope questions do not produce invented evidence.

---

## 5. Confirmed defect fixed

**`_validate_witness_reply` rejected faithful answers that quote the record's clock times.**

`trial.py` counted *every* `.`/`!`/`?` character and raised
`PacketError("witness answer is not concise")` above 3. The agreed record states times as
`7:58 p.m.`, `8:42 p.m.`, `8:06 p.m.`, `8:39 p.m.` — each `p.m.` contributes two dots, so any
truthful CDR or CCTV witness answer scores 5+ and is rejected → **every live attempt on the CDR and
CCTV witness topics returned HTTP 503**, despite correct retrieval and a correct model answer.
Scripted mode hides this because its canned identification answer contains no times.

Reproduced live twice (CDR and CCTV, `gemini-3.6-flash`), raw two-sentence answers, `[.!?]` count 5.

**Fix** (`simulation/service/app/trial.py`, one line + a `ponytail:` note): count sentence-final
punctuation — a terminator that ends the string or precedes whitespace + a capital/quote/digit —
instead of every dot:

```python
if len(re.findall(r"[.!?]+(?=\s+[\"'(\[]?[A-Z0-9]|\s*$)", reply.answer)) > 3:
    raise PacketError("witness answer is not concise")
```

- CDR / CCTV faithful 2-sentence answers → count 2 → **accepted**.
- A genuinely 5-sentence answer → count 5 → **still rejected**.
- Scripted identification answer, unsupported-sentence answer → unchanged.
- Known ceiling (in the `ponytail:` comment): may over-count by one before a capitalised
  abbreviation ("… saw Mr. Khan leave …"); tolerable at the >3 threshold for ≤700-char answers.
  Upgrade path: a real sentence splitter if witness answers ever get longer.

Single fix site — `grep` confirms `_validate_witness_reply` is the only caller of this heuristic;
the judge/eval path uses a separate `packet.normalize_reply`.

**Live confirmation after fix:** probe #2 (CDR) now returns **HTTP 200** with a faithful, grounded,
`record.cdr`-cited answer.

---

## 6. Not fixed — grounding-quality gaps (need legal/packet-reviewer judgement, out of QA scope)

These are correctness-of-content issues the current validators cannot catch generically; flagging
rather than patching, per the "no change without a demonstrated defect" rule.

1. **Model can add plausible un-retrieved detail.** Probe #1's answer introduced
   *"In my Section 161 CrPC statement, I recorded that…"*. `_validate_witness_reply` checks cited
   `record_refs`, sentence count and guilt keywords — **not** whether every clause is supported by
   the passage text. A stricter entailment/keyword check against `retrieved_passages` would need
   design + legal review.
2. **The byte-exact unsupported-answer guard is mostly dead code.** The strict check
   (`answer == "the agreed record does not establish the requested fact."`) only runs when
   `CaseRag.retrieve` returns `relevant=False`, which almost never happens (synonym expansion + a
   `case.scope` fallback make retrieval "relevant" for nearly any string). In practice the model
   free-forms its own "not in the record" phrasing (probe #4) and it is accepted. Whether to
   enforce the fixed wording, or to bless it, is a packet/methodology decision.

Neither blocks the hearing; both belong with the pending legal-packet sign-off already tracked in
`simulation/VERIFICATION.md`.

---

## 7. Files changed (in `qa/live-ai-hearing`)

| File | Change |
|---|---|
| `simulation/service/app/trial.py` | conciseness check counts sentences, not dots (§5). 1 line + 3-line `ponytail:` comment. |
| `simulation/service/tests/test_trial_api.py` | +2 regression tests + `_FixedWitnessClient` helper + 2 imports: `test_faithful_witness_answer_quoting_record_clock_times_is_not_rejected_as_verbose` (guards the fix), `test_genuinely_verbose_witness_answer_is_still_rejected_without_state_change` (guards against the fix being too loose; also fills the gap that only `LLMUnavailable`, not `PacketError`, was covered at the trial layer). |
| `simulation/service/qa_live_witness_probe_20260910T163636Z.py` | the probe harness (live + fault-injection), kept for reproduction. Not imported by the app or the test suite. |
| `simulation/service/qa_live_witness_probe_results_20260910T163636Z.json` | fault-injection run output. |
| `simulation/service/QA_LIVE_AI_HEARING_REPORT_20260910T163636Z.md` | this report. |

The 5 prompt/config files touched only to undo the worktree's CRLF conversion (§1) — `git status`
shows them clean (identical to `HEAD`).

---

## 8. Tests run

From the worktree root (`D:/fyp-worktrees/live-ai-hearing`):

```
python -m pytest simulation/service/tests -q      42 passed         (40 baseline + 2 new)
python simulation/verify.py                        Static objective checks passed.
```

Pre-existing, unrelated: `test_case_retrieval_is_case_scoped_for_witness_topics` fails when pytest
is run with CWD=`simulation/` (it hardcodes `Path("simulation/legal/cases/ahmed_appeal")`, only
resolvable from the repo root). Reproduces identically in the main checkout; not touched.

Live provider calls: ~10 `gemini-3.6-flash` `generateContent` requests total, each ≤45 s timeout,
one 429 (rate limit) handled gracefully.

---

## 9. Handover to Codex

- Branch **`qa/live-ai-hearing`** in worktree `D:/fyp-worktrees/live-ai-hearing`; the code fix is a
  3-file commit on top of the overlaid baseline (see commit ID printed at integration time / the
  focused diff in §5 and §7).
- To review just the code change: `git diff Ammar -- simulation/service/app/trial.py
  simulation/service/tests/test_trial_api.py` (the rest of the `Ammar…qa/live-ai-hearing` range is
  the overlay of Codex's own uncommitted work, plus the CRLF undo).
- **Not** merged anywhere. Main checkout untouched. `simulation/VERIFICATION.md`,
  `COMPLETION_AUDIT.md`, `STEP7_REPORT.md`, `obsidian-vault/QA Incidents/` untouched. No completion
  rating changed.
- Recommended integration: cherry-pick / re-apply only the `trial.py` + `test_trial_api.py` hunks
  onto the main working tree; discard the CRLF-only prompt/config touches and the worktree overlay.

### Unresolved blockers

- Ollama live-path for the witness flow not exercised (service not running; not started to avoid
  contention). Same code path, same validators — the fix is provider-agnostic — but a local Ollama
  smoke of `ASK_QUESTION` is still worth doing before demo.
- Grounding-quality gaps in §6 need the legal-packet reviewer, not code.
