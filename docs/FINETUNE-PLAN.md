# Fine-tuning the writer: the plan

Status: proposed 30 Nov 2026 (D-208). The model is `Qwen/Qwen3.8-27B` (D-199, D-201), served in 4-bit, thinking off.
This plan uses only what has been measured; each figure says where it came from.

## 1. What fine-tuning is for

The writer already answers well on the system's own checks. Base Qwen3.8-27B at Q4_K_M under policy /4 verified 8 of 9
real answers, with 41 of 41 claims passing (D-205). Fine-tuning targets the failure classes the smoke runs actually
showed, plus the behaviours the prompt can only request:

| Target | Evidence | Measured by |
|---|---|---|
| Never refused at T0 (format, handles, words, quotes) | run 2: 6 of 9 refused at T0; run 3: 1 of 9 | T0 refusals per 100 answers, by code |
| Quote from the right item | run 3: s.309's words cited as s.311 | `SUPPORT_INVALID` "not in E…" count |
| Right block for the evidence | run 2: two `interpretation` blocks for statutes | block-kind errors |
| No law named with its year | run 2: "the Sindh Hindus Marriage Act, 2016" | `FORBIDDEN_CONTENT` count |
| Short, complete answers | run 2: one reply past 1,500 tokens | tokens per answer, truncations |
| Ask for the deciding fact; branch on it | the bribery case (D-189/D-190) | `missing_facts` on ambiguous questions |
| Say what the evidence does not cover | policy rule "own knowledge is not evidence" | `coverage_limit` use where the packet is partial |

Not targets: teaching the model law (the corpus is the evidence, and memorised law goes stale, INV-5), and Urdu (the
writer works in English; the Urdu helper renders Urdu: GemmaX2-28-9B or Gemma-4-E4B, D-215, which withdrew Hy-MT3-7B).

## 2. Rules the data and the training keep

1. **Train on the task, not on statute text:** packet in, claim graph out.
2. **Only replies that pass every production check become examples** (rejection sampling; arXiv 2402.04315 found it
   more efficient and effective than RL for attributable text). The checks are the production path itself:
   `tools/finetune/grading.py`.
3. **Never the exam:** no seed inside, beside or above a golden gold unit (sets 1–10). The held-out evaluation set is
   split by law, not by question.
4. **No Supreme Court text** (its site says ai-train=no, D-144). Statute packets hold none; any judgment item is
   checked.
5. **A lawyer reads a sample before training.**
6. **The comparison is between what would be served:** tuned 4-bit against base 4-bit. A tuned model ships only if it
   beats its base (D-187).

## 3. The data

### 3.1 Questions: about 3,000, stratified (built: `tools/finetune/build_questions.py`)

Drawn from released, current sections of Acts, Ordinances, Orders and constitutions, spread by place (fed 40%,
Punjab 15, Sindh 15, KP 12, Balochistan 8, ICT 4, AJK 4, GB 2). ICT is drawn from federal laws whose title names
Islamabad, because the corpus holds ICT law as federal. The forms are punishment, plain-language, section lookup and
open. Built (v2, D-208): 2,965 questions.

**Drafting patterns (built, D-208):** each pattern the policy teaches gets at least 7% of a place's questions, so
that every rule has examples; the built set has 202–526 per pattern. The counts below are from the released statute
book (D-202):

| Pattern | Provisions | The example teaches |
|---|---|---|
| "subject to" | 35,890 | the rule yields to another |
| "as may be prescribed" | 25,681 | the detail is in rules; say so |
| "means" / "includes" | 17,292 / 7,331 | complete vs inclusive definitions |
| "shall be deemed" | 15,089 | a legal fiction |
| "notwithstanding" | 14,091 | a conflict block |
| "within N days/months" | 12,577 | an exact deadline, tagged |
| "not less than" | 9,377 | a minimum kept |
| "may extend to" | 8,876 | a maximum ("up to") |
| "Provided that" | 8,723 | a qualification kept |

**Open questions (built, D-208):** about 10% (294) are deliberately underspecified. Each takes a heading that several
laws of the place share and asks it without the law, like "punishment for bribery" with both the official and the
election provisions in the packet. This way `missing_facts` and conditional branches are learnt from real packets.

### 3.2 Packets (built: `build_prompts.py`)

Each question runs through the real `retrieve()`. An abstention is recorded and not trained on: the model learns only
what production would answer.

### 3.3 Trimming the packet (built: `trim_examples.py`, D-209)

Real prompts are 11,900–22,700 tokens (smoke runs). Training at that length costs memory and time. Each verified
reply says which items it cited, so the training packet keeps:
- every cited item;
- a random 30–50% of the rest, as distractors, so the model still learns to choose its evidence;
- trimmed to fit 8,192 tokens.

Handles are renumbered for the trimmed packet, and the reply's handles are rewritten to match. The rewritten pair
must pass T0 again before it is kept.

### 3.4 Candidates (built: `generate_candidates.py`)

K = 2 to 4 per prompt (one at temperature 0, the rest at 0.7, for diversity), through the production adapter with
thinking off.

### 3.5 Selection (built: `select_examples.py`)

Per prompt: the best verified reply (more verified claims and quotes, every qualification kept, then the shorter).
Near-identical replies are deduplicated. The DPO pairs (a verified reply against a failure, with its reason) are kept
for the optional second round.

**The bar for an example (D-211).** "Verified" is not enough. A reply is kept only when it is **clean**:
- verified by the production gate;
- **every claim passed**: a served answer may drop a rejected claim and still verify, but the training target is the
  raw reply, so a rejected claim in it would be taught;
- at least one claim rests on a governing or qualifying provision;
- a law limited by its title to a minority community (Hindu, Christian, Sikh, Parsi, Ahmadi, Kalash) is cited only
  in an answer that names that community. Smoke run 3 answered "the minimum age of marriage for a girl in Sindh is
  18" from the Sindh Hindus Marriage Act alone.

An open question prefers the clean reply that asks the deciding fact or branches on it.

**Not the exam (D-211):** 12% of the built packets (309 of 2,540) held a golden gold unit. An example citing one is
dropped, and a gold unit is never kept as a distractor.

**No law dominates:** at most 12 examples per law. 1,167 laws lead the packets; the largest, the Penal Code, leads 44.

**T2 is not used as a filter.** On the 8 verified smoke replies, the multilingual NLI check rejected 6, and the
claims it rejected were nearly all correct:
- a word-for-word copy of its quote scored entailment 0.03;
- the legal exceptions in Arts. 10 and 25 and in PPC s.489F were read as contradictions (0.86–0.98).

It stays opt-in (`--t2`); faithfulness rests on the checks above and the lawyer review (§3.6).

**Known limits of this data:**
- Questions are made from section headings by templates. They are plainer than real users' scenario questions;
  the golden sets, not the training set, carry those. A later round may phrase questions as scenarios.
- One answer per question at temperature 0 gives no preference pairs. Two (0 and 0.7) are generated where the
  team's quota allows.

**Expected yield:** the smoke runs verified 8 of 9 under policy /4, so about 1,500–1,800 examples from about 2,000
packets. This is an estimate; the pilot measures it.

**Measured (pilot3, D-225):** 200 prompts × 2 candidates.
- Yield: **171 of 200 prompts (85.5%)** gave a clean example, with 69 preference pairs. Before three checker
  defects were fixed it was 149 (74.5%).
- By question form: citizen 37/44, lookup 39/44, open 33/44, professional 40/44, punishment 22/24.
- The writer's own failures are left to selection and training:
  - a quote not in its item (41 candidates);
  - a citation written into a claim (35): section numbers mostly on lookup questions, and a law's title with its
    year;
  - no verified rule claim (17).
- *Corrected (D-227):* the finished build has **2,540 packets** (2,965 questions, 425 abstained), not the 1,542
  counted mid-build. At this yield that is **about 2,170 clean examples** before the law cap and the gold rule.
- Cost: about 91 s per answer on 2× T4, so **about 128 T4-pair hours** for two candidates on every packet (118 if
  the pilot's 200 are kept).
- **Every packet is used (owner, D-227).** The full run comes after the prompt is final:
  1. policy /5 (C11);
  2. C9's token cuts;
  3. the lawyer's first 50.

  Checker fixes can come later: the stored candidates are re-graded at no GPU cost.

**Measured depth of a training example (pilot3 trimmed, 1 Dec, D-231).** 171 clean examples → **145 trained**:
- 22 dropped as too long: the cited items, the policy and the reply exceed 8,192 tokens even with every distractor
  removed;
- 4 dropped as citing a gold unit;
- 0 failed the re-grade under today's checks.

Each example is three messages:

| Part | What | Size (p50; p90; max) |
|---|---|---|
| system | policy /5 + output schema, identical in every example | 10,717 characters, about **3,450 tokens: 42% of the 8,192 budget** |
| user | task and scope, manifest, LAWS, evidence items (cited + 30–50% distractors), findings, the question | 10,576 characters (about 3,400 tokens); **8 items** (11; 14), against about 30 in a served packet |
| assistant | the clean JSON reply | about 860 tokens (1,240; 1,630); **6 claims** (8; 9); quotes 92 characters |
| whole | — | about 7,800 tokens (8,120; 8,191) |

The 145 replies hold:
- by block: short_answer 145, rule 204, qualification 104, coverage_limit 54, procedure 31, conflict 10,
  conditional_application 9;
- 18 that ask a missing fact.

Two consequences:
- **C9 matters for training too.** Every token cut from the policy is room for evidence.
- **The 13% too-long examples are the complex ones.** Dropping them biases the set toward simple answers. Choose:
  - raise the ceiling to 12,288 tokens (memory, to be checked on the training host); or
  - cut the policy (C9).

  Decide before the full run.

Note: trimming compiles the prompt with today's compiler (policy /5), while the pilot's replies were written under
/4. They pass /5's checks, but the full run regenerates under the final policy.

### 3.5a The training set to build (D-233)

**Aim (owner, 1 Dec):** a writer that **actually improves**, including on **difficult questions**, and that writes in
**Pakistan's legal language**. Each aim has a measure, fixed before training:

| Aim | Measure | Base today (pilot3) | Tuned must |
|---|---|---|---|
| Correct, checked answers | clean rate on held-out laws and golden dev | 85.5% of prompts in 2 tries; 69% of single replies | rise, with no failure class worse (§5) |
| Difficult questions | clean rate on the **hard** tier | 50% of replies (easy 76%, medium 62%) | rise most here |
| No citations written | T0 citation refusals | 35 of 400 | fall |
| Pakistan's legal language | term retention (`legal_terms.py`): the law's terms in a claim's quote that the claim keeps | 90% on clean replies (1,284 / 1,434) | not fall; "prescribed", "offence", "court martial", "notified" were the misses |
| Urdu and Roman Urdu | clean rate on the coverage set's Urdu prompts | not measured yet (no Urdu in v1) | measured, and not below English |

**Difficulty** (`tools/finetune/difficulty.py`). The score is read from the seed section and the question, weighted
by what made the base writer fail in the pilot:

| Feature | Weight | Clean when present vs absent |
|---|---|---|
| conflict ("notwithstanding" / "subject to" on the seed unit) | 2 | 46% vs 70% |
| open (names no law; a situation) | 2 | 53% vs 72% |
| long unit (over 3,000 characters) | 1 | 56% vs 69% |
| "as may be prescribed" / notified | 1 | 64% vs 70% |
| Urdu or Roman Urdu | 1 | provisional: not yet measured |
| proviso | 0 | 67% vs 69% (no harder) |
| quantity (terms, fines, days) | 0 | 74% vs 63% (easier) |

- Tiers: easy 0, medium 1–2, hard 3+.
  - Pilot: 76% / 62% / 50% clean.
  - The 2,540 built packets: 1,756 / 678 / 106. The template questions are mostly easy, which is why the coverage
    set (situations, Urdu) matters.
- Once graded, the base writer's own verdict decides: a prompt it failed even once is hard for it. In the pilot
  that was 98 of 200 (69 one-of-two, 29 neither).

**How difficulty enters the set:**
1. **More tries where clean is rarer:** easy 1, medium 2, hard 4 candidates (`full_export.py`, per-prompt `k`).
   Without this, rejection sampling keeps mostly easy prompts.
2. **A second pass:** a prompt with no clean reply after its tries gets 2 more at temperature 0.7. The 29 "neither"
   prompts are where this pays.
3. **A quota at selection:**
   - at least 40% of the examples come from prompts the base writer failed at least once;
   - at least 35% from the medium and hard tiers.

   Easy examples are down-sampled if needed, never hard ones padded.
4. **Preference pairs (DPO, round 2):** each prompt with a clean and a failed reply gives a pair, about one prompt in
   three. These are by construction the hard-but-solvable cases.
5. **Too-long examples are the complex ones** (22 of 171 in the pilot). The sequence ceiling is set from the
   training host (`tpusmoke2`): 12,288 tokens if it fits, so they are kept.

**Legal language:**
- policy /6 tells the writer to keep the law's terms and gloss an everyday word in brackets ("gratification (a
  bribe)");
- selection prefers, among clean replies, the one with higher term retention;
- the comparison reports it.

The Urdu and Roman Urdu questions are written as people write them, so the answers learn to pair the statute's term
with the everyday word.

**What the full set is:**

| Source | Prompts | Held out (laws never trained) | Candidates | Expected clean examples |
|---|---|---|---|---|
| v1, template questions (built) | 2,540 | 289 | 3,161 for 2,251 prompts | ~1,650 after trimming, the gold rule and the law cap |
| v3 coverage: situation (English) | ≤600 | ~10% | 2 each (open, medium) | — |
| v3 coverage: Urdu script | ≤600 | ~10% | 4 each (open + Urdu, hard) | — |
| v3 coverage: Roman Urdu | ≤600 | ~10% | 4 each | — |
| v3 subtotal | ~1,200–1,800 (gate and drift filter the 600 seeds) | — | ~3,000–4,500 | ~750–1,150 |
| **Total** | **~3,700–4,300** | **~400** | **~6,200–7,700** (+~10% second pass) | **~2,400–2,800 SFT examples, ~1,200 preference pairs** |

- Held out for evaluation: about 400 production prompts by law, with a hard subset.
- The precedent examples are a later round: they need the precedent context in the packet (ANSWER-COMPOSITION S3+).
- Whether more is needed is decided by the learning curve (PRODUCTION-READINESS §5.3).

**How it is built** (each step's tool; ✅ built):
1. ✅ Final prompt.
   - policy /6 (D-233), then **/7** (D-234, §3.5b: pilot3's refusals). /7 contains /6;
   - /7's A/B against /5 on the same 214 prompts once `pol5ab` has decided /5.
2. ✅ `rewrite_export.py` → Kaggle `rewrite1` → ✅ `rewrite_import.py`. The v3 questions and prompts go through the
   real `retrieve()`.
3. People:
   - a native Urdu reader checks 60 of the v3 Urdu and Roman Urdu questions;
   - the lawyer reads the pilot's first 50.
4. ✅ `difficulty.py` (tiers) → ✅ `full_export.py`:
   - every prompt recompiled under the final policy;
   - held-out laws set aside;
   - k by tier;
   - chunks of at most 10 session-hours.
5. Kaggle:
   - one chunk per account at a time (the owner's queue rule, `kg.sh embeddelete` for a stuck one);
   - 4 accounts.
6. ✅ `select_examples.py` (clean, quota, term retention, DPO pairs) on each chunk as it lands, then the second pass.
7. ✅ `trim_examples.py` (distractors, the ceiling, gold, law cap, held-out) → lawyer's 5% sample → train.

**What takes a week** (candidate generation is the long pole):
- **Cost:**
  - v1 is 92.7 estimated session-hours (10 chunks, dry run 1 Dec);
  - v3 about 90–110;
  - the second pass about 15–20;
  - **about 200–220 hours in all.**
- **Supply:** Kaggle gives about 30 GPU-hours a week per account (third-party reports; 12-hour sessions; check each
  account's quota page). Four accounts give about 120 hours a week.
- **So the generation takes about 1.7–1.9 weeks on the free accounts.** It is about 1.4 weeks if C9's shorter
  output (half the writing time) is adopted first.
- Everything else is hours, not days:
  - the A/B runs: about 5 hours each, on Kaggle;
  - the import: about 2 hours on the laptop;
  - the recompile and export: under a minute per 2,500 prompts;
  - selection and trimming: minutes per chunk.
- The people steps (Urdu sample, lawyer's 50) run in parallel with generation and must finish before training.
- Training itself is short: about 600 steps at batch 8 for 2,400 examples × 2 epochs, timed by `tpusmoke2`.

### 3.5b Why so many replies are not clean (D-234, measured 1 Dec on pilot3's 400 replies)

Only 273 of 400 replies (68%) were clean. Each of the 127 failures was read and classed (scratchpad scripts
`notclean.py`, `quotefail.py`, `quotediff.py`, `t1fail.py`). About one failure in eight was **the checker's
fault**, not the writer's. Those checker bugs are fixed and tested (`tests/test_generation_d234_checks.py`). The rest
are writer errors, which policy /5 and /7 target and which fine-tuning teaches.

| Failure (pilot3, of 400) | Whose | What happened | Fix |
|---|---|---|---|
| Quote not in its item: 59 quotes, 40 replies | checker 10 | The record printed a non-breaking hyphen ("bye‑law") (4). A list label opened an item ("(ii) come to an agreement") (5). A law's number followed its title ("(IV of 1938)") (3). | **T0 locator (D-234):** these are now read as the same words. Labels that are references ("sub-section (3)", "5(a)") still count. The span is the record's, so the reader still sees them. |
| | writer 49 | Two places joined with "..." (13). A quote from another item (11). Lead-in words added or changed ("such", "the", "to", "which" → "the") (~16). Others paraphrased (~9). | **/7:** a quote is one unbroken run. Two places means two supports. Never add or change a word. |
| Citation written: 35 | writer | A section number repeated from the question or an item ("section 2") (20). A law's year ("Act, 1925") (15). | **/5 LAWS block** (D-228), measured by `pol5ab` |
| No rule claim: 17 (+2 without a short answer) | writer | A short_answer only. Mostly the second, shorter try on "open" questions. | **/7:** every answer has a short_answer and at least one quoted rule claim |
| A rejected claim: 19 | checker 7 | "two- thirds" (line-break hyphen) and "two third" weren't read as 2/3. "with power, subject to …, to acquire" wasn't read as a power. "may extend up to" against "not exceeding" was read as a permission. | **T1 (D-234):** spelt fractions in any spacing; a power granted with "with/has/having power" or "competent to"; "may extend to" is a ceiling when the source states one. The opposite errors are still refused (tests). |
| | writer 12 | "may" where the law says "shall" ("may sue"). "must give notice" for a condition. Counting items ("the two provisions"). Years used to tell two laws apart ("the 1979 Ordinance"). A coverage note inside a qualification. | **/7:** modal words from the quote; a condition stays a condition; "both"/"each", not a count; coverage only in coverage_limit. **/5:** "the earlier/later". |
| Conflict not disclosed: 3 | writer | Both units cited; no conflict block | taught by examples (hard family H1, §3.5c) |
| interpretation without a judgment: 4 | writer | A statute's words in an interpretation block | already in the policy; taught by examples |

**After the checker fixes (same 400 replies, re-graded):**
- clean **273 → 284 (68% → 71%)**;
- rejected claims 19 → 12;
- prompts with no clean reply 29 → 26;
- by tier: easy 79%, medium 64%, hard 50%.

The hard tier did not move: what is left there is the writer's own error. Re-graded copy:
`/mnt/e/nizam-data/finetune/pilot3-d234/` (the original `pilot3/` is untouched).

**What is left, and what removes it:**
- **/5:** about 40 replies (the 35 citations, plus the year-named laws among the rejections).
- **/7:** about 60 (quotes, no rule claim, modal words, counting).
- **Fine-tuning:** the rest. These are exactly the errors rejection-sampled examples and the DPO pairs show the
  writer how not to make.

If /5 and /7 each remove even half of their classes, a single reply is clean about 80% of the time before any
training.

**Order:**
1. `pol5ab` decides /5.
2. The A/B of /7 (it contains /6) on the same 214 prompts, under today's checks.
3. The full export under the winner.

### 3.5c More difficult questions (D-234, plan)

**The problem:**
- v1 has **106 hard prompts of 2,540 (4%)**. Only 9 of the 1,039 citizen questions are hard, and only 90 seeds
  touch a conflict.
- Yet the corpus holds **3,934 resolved conflict links** (2,910 "subject to", 1,024 "notwithstanding", across about
  1,500 laws; `provision_reference`).
- The template questions (`build_questions.py`) ask about one section at a time. Hardness comes from situations that
  need several provisions, an exception, a missing fact, a place or a date. The templates never ask for those.

**The fix: question families built to be hard.** Each family:
- picks seeds deterministically from the database;
- has the question written by the rewriting model on Kaggle (as `rewrite1`, no citation, year or quote in the
  question);
- sends the question through the real `retrieve()`;
- **keeps a question only if its packet holds what makes it hard.** For example, H1 needs both conflicting units in
  the packet, and H2 needs the proviso.

A question that the gate abstains on, or that drifts to another law, is dropped. It is never forced.

| Family | What makes it hard | Seeds in the corpus (1 Dec) | Phase 1 prompts | Packet must hold |
|---|---|---|---|---|
| **H1 Conflict** | Two provisions, one prevails ("notwithstanding") or yields ("subject to"). The answer needs a conflict block. | 3,934 resolved links, ~1,500 laws (397 + 149 across laws) | 400 | both units |
| **H2 Exception decides** | A situation the proviso or "except" clause decides, not the main rule | proviso on 614 v1 seeds; many more in the corpus | 250 | the proviso's unit, and the claim must keep it |
| **H3 Missing fact** | The answer turns on a fact the question does not give: age, religion or community, province, employment, date. It needs conditional_application plus missing_facts. | 277 family/personal laws, 35 laws limited to one community, 748 quantity seeds | 300 | the unit whose condition is the missing fact |
| **H4 Place** | The same subject differs by province or territory: rent, tenancy, land revenue, pre-emption, court fee, stamp, limitation | 292 laws on these subjects | 150 | the place's own law, not another province's |
| **H5 Earlier date** (INV-5) | `as_of` before an amendment: what the law was then | 6,398 laws servable before capture (CLAUDE.md) | 100 | the version in force at `as_of` |
| **H6 Chain** | Offence in one section, punishment or definition in another, or a definition from the General Clauses Act or the parent Act | 79,503 resolved references (14,391 across laws) | 200 | both ends of the reference |
| **H7 Partial answer** | The detail is "as may be prescribed" in rules that are not held. The answer gives the rule plus a coverage_limit. | 532 "prescribed" v1 seeds | 100 | the prescribing unit; the rules absent |
| **H8 Long and schedule units** | Over 3,000 characters, or a schedule row (Limitation Act's 185 Articles, D-185) | 178 long v1 seeds; the schedules | — (from v1) | the unit |
| **H9 Urdu / Roman Urdu** | H1–H4 asked as people write them | the `rewrite1` pipeline | 30% of H1–H4 | as its English twin |

**Phase 1: 1,500 English prompts plus about 450 Urdu/Roman Urdu twins.**
- Prompts hard by structure (conflict, exception, missing fact, place, date, chain, partial; H1–H7 plus v1's 106)
  rise from **4% to about 40%** of a set of about 5,300 (v1 with about 1,000 easy, v3, phase 1).
- v3's Urdu prompts are tiered hard on language alone (provisional weight), so the hard tier as `difficulty.py`
  counts it would be more than half. The structural share is the one that matters: those are the classes the writer
  fails on in English too.
- The tiers are re-read after generation. A family the base writer passes ≥80% of the time is not hard, and is
  down-weighted in the quota.

**Cost, and what it displaces:**
- At v1's measured 106 s per candidate and k = 3 on average (hard 4, a family's easier cases 2), phase 1 is about
  1,950 × 3 × 106 s ≈ **170 session-hours**.
- To keep the schedule, v1's easy prompts are generated for about 1,000 of their 1,756. The quota would have dropped
  most of them anyway (`dropped_easy`), which saves about 22 hours.
- Net: about **+1.2 weeks** on four accounts. Generation becomes about 3 weeks in all, or about 2.5 with C9's
  shorter output.
- A cheaper option is phase 1 at half size (750 prompts, +0.6 week), then the learning curve (PRODUCTION-READINESS
  §5.3) decides phase 2.

**Measures, fixed before training:**
- the base writer's clean rate per family on held-out laws (10% by law, as everywhere);
- the tuned writer must rise most on H1–H3;
- no family may fall;
- the lawyer's sample (§3.6) takes at least 10 per family, because a hard question is also where a wrong-but-clean
  answer hides.

**To build** (in this order, each finished before the next):
1. `tools/finetune/hard_seeds.py`: picks H1–H7 seeds from `provision_reference`, `operative_provision` and the
   instrument titles, one per law per family, held-out laws excluded. Each seed carries a family brief (the units'
   words and what the question must turn on).
2. The rewriting kernel's prompt gets one brief per family, written like `rewrite_export.py` (`hard_export.py`).
3. `rewrite_import.py` gains the family's packet check, on top of the gate, the SC-text check and the drift check.
4. `difficulty.py` gains the family as a feature: weight 3 for H1–H3 until the base clean rates re-fit it.

This starts after `rewrite1`'s import. Its drift and abstention rates say how many seeds a family needs for 1,500 to
survive.

### 3.6 Lawyer review (people)

200 random examples plus 100 high-risk ones (liberty, deadline, custody, eviction). Acceptance: at least 97% of claims
faithful to their section (docs/05 §1.1). Below that, the policy or checks are fixed and the batch regenerated, never
trained as it stands.

## 4. Training

- **4-bit:** the served model is 4-bit (Q4_K_M; the smoke runs used it). Training is not 4-bit:
  - on the TPU, 4-bit training (QLoRA) cannot run, because bitsandbytes is CUDA-only;
  - it is not needed: the TPU's 128 GB holds the 16-bit model.

  So: bf16 LoRA, merge, then quantise to Q4_K_M for serving. The evaluation compares the 4-bit models (§5), so any
  quantisation loss is measured, not assumed.
- **Where (D-210):** the Kaggle TPU v5e-8 in bf16 if the TPU smoke test passes (D-208). Otherwise **4-bit QLoRA
  with Unsloth on Colab Pro's A100** (an L4 if none is free), driven from Claude Code through the Colab MCP server
  (`tools/colab/qlora_train.py`).
  - A measuring run (4 optimizer steps) gives the exact seconds per step and compute units before the full run.
  - Checkpoints go to Drive about every 30 minutes, and the run resumes after a disconnect.
- **Configuration (first run):**
  - LoRA r=32, alpha 32, dropout 0 (Unsloth's fast path; D-210), on every language-model linear layer including the
    Gated DeltaNet projections;
  - learning rate 1e-4, cosine, 3% warmup; 2 epochs; batch 8 (one per TPU chip);
  - sequences up to 8,192 tokens (§3.3); loss on the reply tokens only;
  - a checkpoint every half epoch.
- **Budget:**
  - Steps = examples × epochs ÷ 8, so 1,700 × 2 ÷ 8 ≈ 425 steps.
  - Time = steps × seconds per step, from the TPU smoke test (§7).
  - Kaggle TPU sessions are reported capped at about 9 hours (third-party sources), so training resumes from
    checkpoints across sessions.

## 5. Evaluation

| Set | What | Used for |
|---|---|---|
| Held-out training-style questions | 10% of packets, split by law, never trained on | choosing the checkpoint |
| Golden dev questions (through `retrieve()`) | the project's dev split | the base-vs-tuned decision |
| Golden test questions | scored once | the reported figure |
| Lawyer-labelled oracle set | when built | support precision (target 0.97), Urdu parity via the Urdu helper (D-215) |

Measured for base 4-bit and tuned 4-bit, on the same llama.cpp server (Kaggle T4 or the rented GPU):
- verified answers per 100;
- T0 refusals by code;
- claims passing;
- quotes per claim;
- tokens per answer;
- seconds per answer.

**Ship rule:** tuned beats base on verified answers, with no failure class worse, then test once. Otherwise the
LoRA is not shipped, and the reason is recorded.

## 6. Compute

| Work | Where | Cost (measured or estimated) |
|---|---|---|
| Questions, packets, selection | laptop | packets ~3–10 s each on the CPU; ~2,000 ≈ several hours |
| Candidates, pilot (200 prompts × 2) | Kaggle T4, free | ~2 min per answer measured (12–23k-token prompts); about 13 GPU hours |
| Candidates, full (~2,000 × 2) | rented GPU, or Kaggle T4 over weeks | ~130 T4 hours at the measured rate (less with trimmed packets) |
| Training | Kaggle TPU (20 h available, owner) or a rented GPU | from the TPU smoke test's seconds per step |
| Evaluation | Kaggle T4 | ~2 min per answer per model |

Candidate generation stays on GPUs. The fast serving engines lack TPU kernels for Gated DeltaNet (vLLM forum), and
generating with plain PyTorch on XLA recompiles per length.

## 7. Decision points

1. **TPU smoke test (D-208):** loss finite and falling, and seconds per step. Pass: train on the TPU. Fail: 4-bit
   QLoRA on Colab Pro's A100 (D-210), after its measuring run gives the exact compute units.
   *As built (D-226):* the first run (`tpusmoke1`) loaded the model and attached LoRA, then failed moving the weights
   to the chips. That was a defect in our script, not a limit of the TPU. It has been fixed and re-run as
   `tpusmoke2`; the decision waits on that run.
2. **Pilot:** 200 prompts → yield, failure classes, and the lawyer's first 50. Adjust the policy and checks before
   scaling. *As built (D-225):* yield and failure classes are measured (85.5% after three checker fixes, §3.5). The
   lawyer's first 50 from `pilot3/sft.jsonl` are still to come.
3. **Full data:** about 2,000 prompts → about 1,700 examples → lawyer review (§3.6).
4. **Train → evaluate (§5) → ship or not.**
5. **Optional DPO round** on the saved pairs, only if §5 shows the SFT model still makes a measurable class of
   errors.

## 8. Risks

| Risk | Mitigation |
|---|---|
| XLA cannot compile the DeltaNet fallback, or is too slow | the TPU smoke test decides before any data is spent; fall back to a rented GPU |
| Overfitting to one answer shape | stratified questions, distractor-trimmed packets, held-out laws, 2 epochs |
| Quantisation erases the gains | evaluate the tuned 4-bit, not the bf16 |
| Training data teaches a wrong reading | only verified replies; the lawyer gate at 97% |
| Leakage into the exam | gold-unit exclusion; split by law; test once |
| The model forgets general instruction following | small LoRA, 2 epochs, evaluation on laws it never saw |
| Session caps interrupt training | checkpoints every half epoch; resumable |

## 9. Where things are

- Pipeline: `tools/finetune/` (D-207).
- Smoke tools: `tools/kaggle/` (D-203–D-208).
- Decisions: D-187, D-199–D-208.
- Results: `evals/results/` and `<CORPUS_ROOT>/finetune/`.
