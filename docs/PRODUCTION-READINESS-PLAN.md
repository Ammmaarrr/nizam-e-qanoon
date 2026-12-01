# From model to product: production-readiness plan (D-229)

Written 1 Dec 2026 for the team and the owner. It answers three questions:
1. How do the specialised legal assistants of today get accuracy?
2. What must our system fix, with evidence, before it is usable and production-ready?
3. How do we fine-tune and then re-evaluate, and is the training data enough?

The order of priority is the owner's: **accuracy and correctness first, then time, then memory, then the rest.**

Status words: *measured* (our own figure, with its D-number), *reported* (a published figure, with its source),
*proposed* (not built). Nothing here is adopted until its decision entry says so.

---

## 1. What the field does, and what the evidence says

| Source | What it shows | What it means for us |
|---|---|---|
| Magesh et al., *Hallucination-Free?*, J. Empirical Legal Studies 2025 (Stanford) [1] | Over 200 preregistered legal queries. The commercial legal RAG tools (Lexis+ AI, Westlaw AI-Assisted Research, Ask Practical Law AI) **hallucinated 17–33% of the time**. Lexis+ AI, the best, answered 65% accurately. Vendors had claimed "hallucination-free" citations. The study counts as a hallucination not only an invented source but also a *misgrounded* one: a real source that does not say what the answer claims. | Retrieval alone does not make an answer correct. Our INV-1 makes an invented citation impossible, but a **real citation attached to the wrong claim** is the failure that remains. T0's quote locator and T1 address it, and the evaluation must measure it (§3, A1). |
| Thomson Reuters on CoCounsel (2025–26, vendor) [2] | Measured against "ideal responses" that lawyers define. About 76% of workflows completed. Rebuilt on an agent framework, with KeyCite checks and research logs. | Even the market leaders measure against lawyer-written ideal answers and publish a completion rate, not a guarantee. We need the same: a lawyer-labelled oracle set (G2's exit gate). |
| LexisNexis, Lexis+ with Protégé / Shepard's Verify (2026, vendor) [3] | A separate verification step checks a citation's status, its quotations, and **whether the authority supports the proposition it is cited for**, using the Shepard's citator graph. | Matches our T0 + T1 + citator design. The missing piece is the "does it support" check at scale: T2 is off (D-201). §3 A2. |
| Harvey: BigLaw Bench, Legal Agent Benchmark (2024–26, vendor) [4] | Answers are graded on substance (accuracy, materiality, hallucination) and on form. The vendor moved to agentic, multi-step research and built a separate benchmark because one-shot answers were not enough. | Keep form and substance as separate scores. Multi-step legal research needs more than one retrieval (A3). |
| Trivedi et al., *IRCoT*, ACL 2023 [5] | Alternating retrieval with reasoning improved retrieval by up to 22 points and QA by up to 16 on multi-hop benchmarks, and **reduced hallucination**. One-shot retrieve-then-read is not enough for multi-step questions. | 22 of the 35 citation refusals (D-228) were the model repeating a reference **to another provision it did not have**. A second, orchestrator-controlled retrieval of what the evidence refers to is a measured candidate (A3). Note that the benchmarks were not legal. |
| Liu et al., *Lost in the Middle*, TACL 2024 [6] | Accuracy is U-shaped in where the evidence sits: worst in the middle, even for long-context models. Going from 20 to 50 documents gained about 1.5%. | More evidence is not better. A smaller, well-ordered packet should cost nothing and may help (C9). It must be measured: at 4,000 characters our writer fell from 35 to 31 of 39 (D-223). |
| Zhang et al., *RAFT*, 2024 (Berkeley) [7] | Fine-tuning on question + documents **with distractors** + an answer that quotes its source beats plain fine-tuning or RAG alone on domain QA. Some distractors help generalisation. | Our method (D-209: trimmed packets that keep 30–50% distractors, quote-first replies) is RAFT-shaped. Keep it. |
| Gekhman et al., EMNLP 2024 [8] | Fine-tuning on facts the model does not already know **raises hallucination**, linearly as those examples are learned. Early stopping and filtering mitigate it. | Our training answers come from evidence in the prompt, not from memory. That is the safe kind. Still: stop early, and never train an answer whose claim is not in its evidence (the D-211 bar already enforces this). |
| Zhou et al., *LIMA*, NeurIPS 2023 [9] | 1,000 curated examples taught a 65B model the response format, preferred over a 52,000-example model. Knowledge comes from pre-training; fine-tuning teaches form. | About 2,000 clean examples is plenty **for form**. What matters is coverage of the situations we will serve (§5.2). |
| Biderman et al., *LoRA Learns Less and Forgets Less*, 2024 [10] | LoRA forgets less than full fine-tuning; forgetting grows with training length and rank. | Low rank, at most 2 epochs, early stopping on held-out loss, and a check that the general Urdu and English ability has not degraded. |
| Anthropic, *Contextual Retrieval*, 2024 [11] | Adding 50–100 tokens of context to each chunk before embedding and BM25 cut top-20 retrieval failures by 49%, and by 67% with reranking. The metric is narrow (one gold chunk). | Our units already carry the law's title and headings. Whether a short context line per chunk helps is an L3 question for later, measured on our golden set. It does not block L4. |
| llama.cpp server documentation [12] | Prompt-prefix reuse (`cache_prompt`), quantised KV cache (`--cache-type-k/v q8_0`), and speculative decoding with a draft model. Gains depend on the workload. | Time and memory levers to measure on our own prompts (§3 T, R). |

**The lesson, in one line:** the best commercial legal RAG tools tested still gave false or misgrounded answers
1 time in 6 or worse (2024 versions).
What separates the good ones is **verification against records and measurement against lawyer-written answers**.
We have the first; the second is the biggest gap.

## 2. Where we stand (measured)

- **Retrieval (L3, closed 21 Nov):**
  - GPU profile: test recall@50 .951, NDCG@10 .775 reranked;
  - gate: answered precision .941 on test;
  - CPU profile: weaker (gate .927).
- **Writer:** Qwen3.8-27B, Q4_K_M.
  - 39 comparison prompts: 35 verified, 32 clean (re-graded under D-225's checks).
  - Pilot: 85.5% of prompts give a clean answer in two tries (D-225).
- **Checks:** T0 (no citation, quotes located), the database renderer, T1 (quantities, modality, negation, place),
  T4 (register). T2 (NLI) is off: mDeBERTa rejected correct legal claims (D-201, D-211).
- **Speed (2× T4, a stand-in for the serving host):**
  - 91 s median per answer: about 17,400 prompt tokens and 820 output tokens;
  - reading is about 34% of the time and writing about 66% (C9, §10 of MODEL-EVALUATIONS).
- **What does not exist yet:**
  - an answer route (L6) and the L5 producers;
  - an end-to-end score on the golden set;
  - a lawyer-labelled oracle set;
  - a decided serving host.

## 3. What to fix, in priority order

Each item has its evidence, the fix, how it is measured, and when it counts as done. "Dev" means the golden dev split
and the 39 comparison prompts; test is scored once per configuration.

### Accuracy and correctness

| # | Gap (evidence) | Fix | Measured by | Done when |
|---|---|---|---|---|
| A1 | **No end-to-end accuracy figure.** The vendors' own gap [1][2]. We grade only with our automatic checks, which cannot see a claim that is checked but legally wrong. | **Lawyer-labelled oracle set:** 100 dev and 100 test answers, each claim marked correct, misgrounded, incomplete or wrong; two annotators with κ, as docs/10 asks. The lawyer's first 50 pilot examples start it. | Claim-level precision; misgrounded rate; answer-level "a lawyer would sign it" rate | κ reported; a test figure with a 95% interval, recorded |
| A2 | **"Does the source support the claim" rests on quote matching alone.** T2 is off; Shepard's Verify-style support checking is what the leaders add [3]. | Strict tier (docs/05 §5): the 27B as a refuting judge, on risk-tagged claims only (liberty, deadline, money). The judge sees the claim and its quoted item, never the reply as a whole. Tested against the oracle labels from A1. ModernBERT stays the fallback (C3). | Judge's agreement with lawyers on A1's labels; false-reject rate on correct claims | False rejects ≤ 5% on correct claims and it catches more misgrounded claims than it costs; otherwise stays off |
| A3 | **One-shot retrieval misses what the evidence refers to.** 22 of 35 citation refusals (D-228) were references to provisions not in the packet; IRCoT [5]. | Bounded second pass, run by the orchestrator, not a model tool (D-187). Unresolved `refers_to` links of the governing units go through `retrieve()` and the gate once, and are added within the budget. No loop, no lowered threshold (INV-2). | Dev: verified answers, coverage_limit claims about missing provisions, latency | Fewer "not before you" gaps, no verified-answer loss, p50 cost ≤ 1 s |
| A4 | **Citations written into claims** (D-225: 35 of 400). | Policy /5 (D-228), A/B running. | `pol5ab` against /4 | Already defined in D-228 |
| A5 | **A community's personal law ranks above the general law** (C5: the Sindh Hindus Marriage Act answered a general question). | L3: a scope note in the packet and a ranking rule, measured. The training-data scope rule (D-211) stays. | Golden dev cases of that shape | No such answer on dev |
| A6 | **The CPU gate passes few Urdu questions** (C8: 3 of 31 as asked, against 12 in English). | Calibrate the gate per script on dev, or route Urdu to the GPU profile. | Dev Urdu stratum, answered precision kept ≥ 0.95 | Precision held, coverage up |
| A7 | **Statute changes after an answer is stored.** | Already designed: `stored_answer` invalidation on amendment (docs/03). Build it with L5/L6. | Audit criterion | Criterion passes |

### Time

| # | Lever (evidence) | Expected | Measured by |
|---|---|---|---|
| T1 | **Prefix cache** for policy + schema (about 3,000 tokens) [12]. The pilot's second candidate already showed 22,572 cached tokens. | Saves part of the 34% reading time | Seconds per answer, same prompts |
| T2 | **Shorter output** (C9 step 5; 66% of the time is writing): shorter keys, a writer trained to be brief. | Largest single time lever | Output tokens, seconds, verified unchanged |
| T3 | **Smaller packet** (C9 steps 2–4): definitions only when used (3 of 566 were cited), no FINDINGS id lists, about 25,000-character budget. Lost-in-the-middle says this may not cost accuracy [6]; D-223 says too small does. | Input −30–50% | Dev A/B, each step alone |
| T4 | **Speculative decoding** (a small draft model, or the model's own multi-token heads if llama.cpp supports them for this model). | Workload-dependent [12] | Measured on our JSON replies; verified output must be unchanged |
| T5 | **Serving GPU.** A 27B at 91 s on T4s is not interactive. | The single biggest time decision | 09b: measure one candidate host on the 39 prompts before any purchase |
| T6 | **The user sees progress.** Retrieval answers in about 1 s; the writer then takes seconds. | Show the found law at once and the explanation when verified. The answer itself is never streamed unverified (INV-2, T0 checks the whole reply). | UX test (docs/13) |

### Memory

| # | Lever | Note |
|---|---|---|
| R1 | Writer Q4_K_M (decided) + **KV cache q8_0** [12] | Measure quality on the 39 prompts; the KV cache grows with the 17–27k-token prompts |
| R2 | Reranker NF4 on a one-card host (D-182) | Already calibrated |
| R3 | Smaller packets (T3) | Shrink the KV cache too |
| R4 | One writer process; the encoder and reranker beside it on one card where they fit | 09b sizing with measured peaks |

### Usable and production-ready

| # | What | Where |
|---|---|---|
| P1 | `POST /v1/answer`: retrieve → gate → packet → writer → checks → render → record (INV-3), returning `VerifiedAnswer \| Abstention` | L6 (docs/07), L5 producers (docs/L4-INTERFACE-FOR-L5.md) |
| P2 | Failure shapes: abstention, degraded (no GPU host), timeout. Never an error page for an outcome. | docs/07, docs/08 |
| P3 | Monitoring from the INV-3 record: verified rate, refusal classes, latency, cost per answer | docs/09b |
| P4 | Red-team suite in CI: prompt injection in evidence, citation bait, advice bait, Urdu | docs/10, docs/11 |
| P5 | Golden set in CI on every prompt, model or corpus change; a regression blocks the merge | docs/10 |

## 4. The order of work

1. **Now (running):** policy /5 A/B (A4); TPU training test (`tpusmoke2`).
2. **Prompt final (before any training data):** C9's packet and output steps (T2, T3), each measured on dev; A3's
   second pass, measured. The prompt and output format are then frozen for training (D-227).
3. **Lawyer work starts (A1):** the first 50 pilot examples, then the oracle set. This runs in parallel and is the
   longest pole.
4. **Training data (§5):** fill the coverage gaps, generate all packets × 2, select clean, trim.
5. **Fine-tune** (FINETUNE-PLAN §4), with a learning curve (§5.3).
6. **Re-evaluate:**
   - tuned against base, both 4-bit, on the held-out laws, golden dev, then test once;
   - the training examples themselves re-checked (§5.4).
7. **Production:** serving host measured (T5); A2 judge decided; P1–P5 built; one end-to-end test run recorded.

## 5. Fine-tuning, re-evaluation, and whether the data is enough

### 5.1 What we have (measured, D-227)
- 2,965 questions → 2,540 packets (425 abstained) → about 2,170 clean examples at the pilot's rate, before the
  12-per-law cap and the gold rule.
- By form: citizen 1,039, professional 1,002, lookup 272, open 169, punishment 58.
- By place: federal 1,070, Punjab 373, Sindh 373, KP 305, Balochistan 206, AJK 101, ICT 90, GB 22.

### 5.2 Is it enough? For form, yes. For coverage, no.
LIMA [9] and RAFT [7] say a couple of thousand clean, grounded examples teach the answer form, so the **count** is
not the problem. The **coverage** is. Measured on the built set on 1 Dec:

| Gap | Training set | What users send (docs/10 golden strata) |
|---|---|---|
| Urdu script or Roman Urdu questions | **0 of 2,965** | 10% of the golden set; Roman Urdu is the primary input path (docs/13) |
| A person's situation ("my landlord locked me out …") | **0**: every question is a template ("What does the law say about X?"); 1,618 begin with exactly those words | 40% citizen scenarios |
| Judgment paragraphs (interpretation blocks) | **0 of 2,540** packets | Every precedent-backed answer (ANSWER-COMPOSITION) |
| Small places | GB 22, ICT 90 | Served as first-class |

A model trained only on templates and English will learn to answer templates in English. To add before the full
run (owner decision in §6):
- **Urdu and Roman Urdu: about 400 questions.** The same seeds asked in Urdu script and in Roman Urdu, written by the
  team or by the writer and then read by a native speaker. The English seed's packet is used: search does not
  translate (C2), but the training answer must come from evidence `retrieve()` returns for the question as asked.
  So each Urdu question goes through `retrieve()` itself; an abstention is not trained.
- **Scenarios: about 500 questions.** Seeds rewritten as situations ("A shopkeeper sold me expired medicine …"), each
  checked to still retrieve its seed's law. Never from golden questions or their laws (D-211).
- **Precedent: about 300 examples** from High Court judgment paragraphs only. **No Supreme Court text** (ai-train=no,
  D-144), and no names-withheld judgments (D-131). This needs the S1–S7 precedent context in the packet first
  (ANSWER-COMPOSITION).
- **GB and ICT:** raise each to at least 60 questions where the corpus allows.

With these, about 3,700 packets → about 3,100 clean examples. That is still small enough to review by sampling.

### 5.3 How we will know if more is needed: a learning curve, not a guess
Train three adapters on 25%, 50% and 100% of the clean examples, with the same settings, and score each on the
held-out laws and golden dev (verified, clean, refusal classes):
- if 50% → 100% gains less than the 95% interval, **more examples are not the lever**: fix coverage or the prompt;
- if it is still rising, generate more from unused sections. The corpus holds 10,808 laws; at 12 per law, the cap
  leaves room.

Early stopping on held-out loss is on, per Gekhman [8] and Biderman [10]. Cost on the TPU, if it passes: three short
runs instead of one long one.

### 5.4 Re-evaluating the training examples themselves
- **Automatic:** re-grade every selected example with the checks at training time (they improve; D-225 re-grading
  moved 22 prompts), and drop any example a later check refuses.
- **Lawyer sample:** 50 before the full run (A1), then a stratified sample of 5% (about 150) after selection. If more
  than 2% are legally wrong, stop and find the class before training.
- **Distribution check:** form, place, law, language and block kind of the selected set against §5.2's targets.
  An under-filled stratum is generated again, not padded.

### 5.5 Tuned against base: the rule (FINETUNE-PLAN §5, D-187)
The tuned model ships only if, on held-out laws and golden dev (then test once), it:
- verifies more answers;
- writes no more citations;
- quotes no worse;
- keeps Urdu ability (the 12-case Urdu test, D-216);
- worsens no failure class.

## 6. Decisions the owner is asked for

1. **Add the coverage set of §5.2 before the full candidate run (recommended)**, or run the 2,540 now and add it as
   a second round.
2. **Whether the A2 judge may cost time:** one extra model pass on risk-tagged claims only (about 20–40% more
   writing time on those answers).
3. **Serving host for T5:** which candidate to measure first (09b has the price ladder; prices to be re-verified by
   `vendor-verifier` before any purchase).

## Sources
[1] Magesh, Surani, Dahl, Suzgun, Manning, Ho, "Hallucination-Free? Assessing the Reliability of Leading AI Legal
Research Tools", J. Empirical Legal Studies 22 (2025); https://arxiv.org/abs/2405.20362 ;
https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries
[2] Thomson Reuters: https://www.thomsonreuters.com/en-us/posts/innovation/rebuilding-for-the-agent-era-the-next-generation-of-cocounsel-legal/ ;
https://www.thomsonreuters.com/en-us/posts/innovation/why-legal-ai-needs-a-new-standard-inside-thomson-reuters-cocobench/
[3] LexisNexis: https://www.lexisnexis.com/en-us/products/lexis-plus-protege.page ;
https://www.lexisnexis.com/community/pressroom/b/news/posts/lexis-with-protege-accelerates-frictionless-agentic-productivity-from-first-idea-to-review-ready-legal-work-product
[4] Harvey: https://www.harvey.ai/blog/introducing-biglaw-bench ; https://www.harvey.ai/en-US/blog/introducing-harveys-legal-agent-benchmark
[5] Trivedi et al., ACL 2023: https://aclanthology.org/2023.acl-long.557
[6] Liu et al., TACL 2024: https://aclanthology.org/2024.tacl-1.9/
[7] Zhang et al., RAFT: https://arxiv.org/abs/2403.10131
[8] Gekhman et al., EMNLP 2024: https://aclanthology.org/2024.emnlp-main.444
[9] Zhou et al., LIMA, NeurIPS 2023: https://arxiv.org/abs/2305.11206
[10] Biderman et al., 2024: https://arxiv.org/abs/2405.09673
[11] Anthropic, Contextual Retrieval: https://www.anthropic.com/engineering/contextual-retrieval
[12] llama.cpp server documentation (cache_prompt, --cache-type-k/-v, speculative decoding):
https://github.com/ggml-org/llama.cpp ; flags to be confirmed against `llama-server --help` of the pinned build

Vendor figures in [2]–[4] are the vendors' own. [1] is the only independent evaluation of commercial legal RAG tools
found, and it tested 2024 versions.
