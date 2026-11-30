# Models evaluated for Nizam-e-Qanoon

Every model the project has tested on its own data or seriously considered, by role, with the measured result
and the decision. Figures come from the decision log (the D-numbers) and `evals/results/`. They are provisional where
the golden sets are: drafts, κ not yet measured. "Test" figures were scored once, after the configuration was frozen.
Vendor figures are marked as such; everything else was measured here.

Compiled 30 Nov 2026 (D-212). Do not edit a measured figure by hand: a new measurement gets a new decision entry and
then a new line here.

## At a glance

| Role | Chosen | Also tested on our data | Considered, not tested | Deciding figure |
|---|---|---|---|---|
| Embeddings, GPU host | Qwen3-Embedding-8B (`bit(4096)`) | bge-m3, multilingual-e5-large-instruct, Qwen3-Embedding-0.6B | — | dev hybrid r50 .958 vs .764 (bge-m3); test .951 vs .743 |
| Embeddings, CPU and offline | bge-m3 (`bit(1024)`) | as above | — | best CPU-sized model on the Urdu stratum |
| Reranker, GPU | Qwen3-Reranker-8B (fp16, or NF4 on one card) | Qwen3-Reranker-0.6B and -4B, bge-reranker-v2-m3, gte-multilingual-reranker, mMiniLM | jina-reranker-v2 (CC-BY-NC, excluded) | test NDCG@10 .531 → .775 |
| Reranker, CPU | mMiniLM distilled from the 8B (int8) | mMiniLM off the shelf, mMiniLM fine-tuned on court citations, weight-merge search | — | test NDCG@10 +2.2 over off-the-shelf; gate answers more |
| Writer (27–32B, 4-bit) | Qwen3.8-27B, Q4_K_M, thinking off | Saul-7B, SaulLM-54B (legal LLMs, D-212) | Gemma-4-31B-it, Qwen3.6-27B | 8 of 9 real answers verified (smoke run 3) |
| Claim checker (T2) | mDeBERTa-v3 XNLI, fp32, **off** | its int8 builds | Qwen3-14B, Gemma-4-12B-it, Ministral-3-14B | int8 broken; fp32 rejects correct legal claims (D-211) |
| Urdu helper | Hy-MT3-7B (recommended) | — | Gemma-4-31B, Index-Translate-9B, Gemma-4-E4B, Hy-MT3-1.8B (CPU), Qalb-1.0-8B, Alif-1.0-8B | vendor legal-domain score 91.69 vs 88.18 for Qwen3.8-27B |
| OCR | Google Document AI + Tesseract cross-read | Qwen3-VL-8B (as a check) | Surya (would not build on Kaggle) | release only where two engines agree |

## Changes to make (from the measurements; D-215)

Each row is a change the evidence calls for, kept here until it is applied. When one is applied, its row moves to
"Done", with the commit and decision.

| # | change | evidence | where it lands | status |
|---|---|---|---|---|
| C1 | **Urdu helper: none by default.** A helper is added only if a test shows the writer needs one. If one is needed: GemmaX2-28-9B (check the Gemma licence) or Gemma-4-E4B (Apache-2.0); never Hy-MT3-7B | §8: for search, no helper was best (.774, against at most .710 from any translator); Hy-MT3 ranked last and misread *zamanat* (bail). Two jobs are untested: (a) whether Qwen3.8 answers an Urdu or Roman Urdu question as well as its English meaning, on the same evidence (31 dev questions, graded by the production checks); (b) Qwen3.8's own Urdu answers against a helper's, read by a native reader | D-200 (superseded in part); docs/FINETUNE-PLAN.md §1, §5 | **default decided (none). Test (a) done (§8.1, D-216): asked in Urdu, 8 of 12 verified, the same as in English, so the writer needs no helper to read; the rerun with faithful translations is running. Test (b) open** |
| C2 | **Search Urdu questions as written; translation never feeds retrieval** | §8: no translator beat the question as asked (best .710 against .774 r@50, CPU profile) | docs/05 §8.3; docs/04 query understanding; the helper's integration: it serves the writer and the Urdu rendering only | **decided; apply when the helper is built** |
| C3 | **If a model checker (T2) returns: ModernBERT-large-zeroshot-v2.0 replaces mDeBERTa**, exported and checked (int8 against fp32, as D-196 did) and calibrated on lawyer-labelled claims | §4: AUROC .856 against .720, accuracy .819 against .627, on 164 of our claims | `nizam/inference/nli.py` (bundle), `nizam/generation/t2_calibration.json`, `tools/nli_quantize.py`, D-196 (superseded in part) | **conditional: T2 stays off (D-201, D-211)** |
| C4 | **Keep Qwen3.8-27B as the writer against legal LLMs** | §7: on the same 9 questions, Qwen verified 9 of 9 and gpt-oss-20B Indian-legal 0 of 9; the legal model answered from memory, wrote citations and stated the wrong law on eviction | no change | **confirmed on 39 prompts (§7.3, D-217): Qwen 33 verified, gpt-oss-20B 1, Saul-7B 0 (cannot read a 20k-token prompt); SaulLM-54B rerun without grammar (`legalcmp5`) running** |
| C5 | **Look at retrieval for general questions where a community's personal law outranks the general law** | §3 and D-211: "minimum age of marriage for a girl in Sindh" retrieved the Sindh Hindus Marriage Act first, and the writer applied it to everyone | L3 ranking (docs/04); the D-211 scope rule already keeps such answers out of training | **to investigate** |
| C8 | **The CPU gate answers almost no Urdu question as asked** | 30 Nov (`tools/kaggle/urdu_writer_export.py`): of the dev split's 31 Urdu questions, the CPU profile's gate passed **3** as asked, against **12** for their English meanings. Searching Urdu finds the law (r@50 .774) but the gate does not trust it | L3 gate calibration for Urdu (docs/04 §8; D-102, D-175); the GPU profile is to be measured the same way | **to investigate** |
| C6 | Writer, 24–31B: keep or replace Qwen3.8-27B | `writercmp3` (Gemma-4-31B, Qwen3.6-27B, Mistral-Small-24B) on 39 prompts | — | **pending: running** |
| C7 | Embeddings and rerankers: keep or replace Qwen3-Embedding-8B, bge-m3 and Qwen3-Reranker-8B | `slatecmp2`: 11 models on the dev slates | — | **pending: running** |

**Done:**
- T0's quotation pattern no longer takes possessive apostrophes for quotation marks, and assembly timings no longer
  reach the prompt (D-216);
- the multi-model kernel's guards (D-214);
- the one-job-at-a-time Kaggle scheduler (`<CORPUS_ROOT>/acquire/work/sched.sh`);
- the training-data bar (D-211).

## 1. Embeddings (L2/L3 dense search)

**Bake-off for the first space (D-098).** Each model embedded all 1,132,245 chunks on a Kaggle T4. Dev, 108
answerable cases:

| model | full r10 / r50 | binary r10 / r50 | binary − full r50 [95% CI] | Urdu (Arabic script) binary r50 | GPU time |
|---|---|---|---|---|---|
| **BAAI/bge-m3** (chosen for CPU) | .653 / .768 | .620 / .713 | −5.6 [−12.0, +0.5] | **.571** | 1.5 h |
| intfloat/multilingual-e5-large-instruct | .634 / .745 | .407 / .565 | −18.1 [−28.7, −7.9] | .500 | 1.5 h |
| Qwen/Qwen3-Embedding-0.6B | .676 / .792 | .662 / .769 | −2.3 [−7.4, +2.3] | .429 | 4.0 h |

Qwen-0.6B's overall lead in binary was not significant (r50 +5.6 [−2.8, +13.9]) and it was weaker on Urdu, so bge-m3
was chosen.

**The second space, Qwen3-Embedding-8B (D-099).** Storage form, dev:

| form | r10 | r50 | MRR@10 | bytes a chunk |
|---|---|---|---|---|
| full float 4,096 (reference) | .843 | .940 | .627 | — |
| **bits 4,096 (chosen)** | **.866** | **.968** | .626 | 512 |
| bits 2,048 | .838 | .963 | .614 | 256 |
| bits 1,024 | .806 | .944 | .591 | 128 |

On the served path:

| | dev r10 / r50 / MRR@10 | test r10 / r50 / MRR@10 |
|---|---|---|
| bge-m3 hybrid | .616 / .764 / .412 | .535 / .743 / .330 |
| **8B hybrid** | **.745 / .958 / .525** | **.750 / .951 / .471** |
| 8B dense alone | .889 / .991 / .659 | .826 / .972 / .629 |

- Against bge-m3, r50 rose about 20 points on both splits, with intervals clear of zero.
- Arabic-script Urdu and Roman Urdu reached 1.0, where Roman Urdu had been 0 with bge-m3.

**Precision of the 8B question encoder (D-165, D-169):** it runs in 8-bit or 4-bit (NF4) with the stored vectors
unchanged. Reranked law dev NDCG@10, 4-bit − fp16: +0.2 [−1.1, +1.4]. The GPU host serves it in 4-bit (half the
memory).

**Sign bits after reranking (ADR-1d, D-112):** bge-m3 binary costs +0.6 NDCG@10 [−1.7, +2.9] after reranking, inside
the 2-point allowance, so the sign bits stay.

**Judgments:**
- A per-judgment "card" embedding was measured on dev and **not adopted**: it made results worse (D-155).
- Embedding judgment chunks in the 8B space lifted precedent dev hit@10 from .686 to .714 and recall@50 from .738
  to .790 (D-158, D-166).

## 2. Rerankers (L3)

**Bake-off (D-101).** Dev, 108 answerable cases, 11,346 pairs scored on Kaggle T4s in fp16. NDCG@10 / MRR@10:

| slate | unreranked | mMiniLM | gte-ml | bge-v2-m3 | Qwen3-0.6B | Qwen3-4B | Qwen3-8B |
|---|---|---|---|---|---|---|---|
| GPU: citations + dense | .704 / .659 | worse than unreranked | | | | .782 / .739 | **.832 / .802** |
| GPU: hybrid | .573 / .524 | | | | | | .824 / .797 |
| CPU: hybrid | .454 / .412 | .496 / .450 | .546 / .499 | **.601 / .567** | .567 / .527 | (too large) | |

- bge-v2-m3 was the most accurate CPU-sized model but took **35 s** for 50 passages on the laptop. gte-ml's int8
  build lost its accuracy (.457). So the CPU serves int8 mMiniLM at 800 characters × 10 units: dev .512, test .449,
  rerank p50 ~680 ms.
- **Served, test scored once:** GPU .531 → **.775**, +24.4 NDCG@10 [16.2, 32.9]; CPU .376 → .449, +7.3 [2.0, 12.6].

**Later reranker experiments:**

| experiment | result | decision |
|---|---|---|
| mMiniLM fine-tuned on the courts' own citations (no Supreme Court text) (D-171) | test NDCG@10 +3.5 [+0.9, +6.2] | **not adopted**: its refitted gate answered 15 test questions against 55 |
| Per-layer weight-merge search, CPU (D-177) | ranked best, gate passed fewer | not adopted |
| mMiniLM **distilled from the 8B** (D-181) | test NDCG@10 +2.2 [+0.6, +3.8]; CPU gate 55 passed at .927 | **adopted** |
| 8B passage length and depth (D-180) | 800 characters rank the same as 1,600 (dev −0.1 [−1.7, +1.3]); fewer than 50 passages failed | 800 × 50 served |
| 8B in 4-bit, NF4 (D-182) | dev NDCG@10 +0.5 [−1.4, +2.3] vs fp16; test 167 passed at .934; 23.3 s per 50 on a T4 | adopted for a one-card host (memory, not speed) |
| 8B reranking precedent (D-167) | dev hit@10 .714 → .600: better paragraphs, worse judgments | not adopted |
| 8B choosing the paragraph a judgment shows (D-176) | test .654 → .769 | adopted, GPU profile |

**Rivals measured on 30 Nov (D-213, run `slatecmp2`; the same dev slates and evaluator as D-101):**

| reranker | params | licence | GPU citations + dense | GPU hybrid | CPU hybrid | Urdu script / Roman Urdu (GPU hybrid) |
|---|---|---|---|---|---|---|
| no reranker (fused order) | — | — | .704 | .573 | .454 | .625 / .515 |
| **Qwen3-Reranker-8B (ours)** | 8.2B | Apache-2.0 | **.832** | **.824** | — | — |
| mxbai-rerank-large-v2 | 1.5B | Apache-2.0 | .685 (below no reranker) | .692 | .622 | **.316 / .221** (below no reranker) |

- **Ours stays, by a wide margin** (+14.7 NDCG@10 on the served slate).
- mxbai would be the best CPU-profile reranker measured (.622 against bge-v2-m3's .601), but at 1.5B it is not
  CPU-sized, and it **hurts Urdu badly**.
- jina-reranker-m0 could not be loaded (no weights file its loader recognises); it is CC-BY-NC anyway, so it is
  dropped.
- bge-reranker-v2-gemma, and all eight embedding models, ran out of GPU memory in `slatecmp2`: the first 8B
  embedder's batch was too large, and later models inherited the full GPUs. They are rerun in `slatecmp3`, each model
  in its own process, at 512-token passages.

## 3. The writer, 27–32B in 4-bit (L4)

**Owner's frame (D-187):** a self-hosted 27–32B open-weight model in 4-bit, fine-tuned on the grounded task. It
holds no tools; the reranker and the gate stay.

**Candidates (D-198, D-199).** Verified 30 Nov from the Hugging Face API and the UrduMMLU leaderboard (zero-shot %):

| model | licence | params | context | UrduMMLU overall / Humanities |
|---|---|---|---|---|
| google/gemma-4-31B-it | Apache-2.0 | 31.3B | 262,144 | 76.38 / 63.25 (best open model ≤ 35B) |
| **Qwen/Qwen3.8-27B** (chosen) | Apache-2.0 | 27.8B | 262,144 | not yet listed |
| Qwen/Qwen3.6-27B | Apache-2.0 | 27.8B | — | 69.22 / 55.71 |

- Olmo-3.1-32B lists English only, and Mistral-Small-3.x-24B does not list Urdu.
- **Decision (owner, D-201):** Qwen3.8-27B with thinking off. The writer answers in English, and Urdu goes through
  the helper (§5).
- Gemma-4-31B has **not yet been run on our data**; the bake-off is open.

**Qwen3.8-27B on our data** (Kaggle 2× T4, llama.cpp, Q4_K_M, structured output, graded by the production checks):

| run | policy | verified (of 9) | claims passing | note |
|---|---|---|---|---|
| smoke 2 (D-204) | /2 | 0, then 5 after three check fixes | 30 of 30 | the check fixes, not the model, were the main cause |
| smoke 3 (D-205) | /3 | 7, then 8 after a register fix | 41 of 41 | the one failure: s.309's words quoted under s.311 |

- Speed on a T4: 60–184 s per answer; prompts 45.6k–78.2k characters (about 12k–23k tokens).
- Under the stricter training bar of D-211 (every claim passes; a minority community's law must be named), 12 of
  the 13 verified answers from runs 2 and 3 stay clean.

**Fine-tuning hardware tests (D-206):**
- The Unsloth 4-bit build would not split across Kaggle's two T4s.
- Transformers NF4 gave NaN loss on 6 of 8 examples: fp16 overflow, since the model is bf16 and the T4 has no bf16.
- Training therefore runs on Colab's A100 or the TPU (D-208, D-210).

## 4. The claim checker, T2 (L4)

**MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7 (D-196):**
- **int8 is broken.** The repository's own int8 graph scored a sentence against itself at entailment .515, where
  fp32 gives .942, and agreed with fp32 on only 64% of 200 corpus pairs. Three int8 graphs of our own also
  collapsed. So fp32 is served: 224–230 ms a pair on the laptop.
- **τ = 0.3894**, provisional, calibrated on synthetic pairs.
- **On real answers it fails (D-211).** Of the 8 verified smoke-run-3 replies it rejected 6, and nearly every claim
  it rejected was correct:
  - a word-for-word copy of its quote scored 0.03;
  - the exceptions in Arts. 10 and 25 and PPC s.489F were read as contradictions (0.86–0.98).

  Only one rejection was a real fault: a Hindu marriage law applied to everyone. A deterministic scope rule now
  catches that.
- **Decision:** T2 is off for serving (D-201) and for selecting training data (D-211).

**Four checkers compared on our own claims (D-213, run `nlicmp`, Kaggle T4; `evals/nli_compare.py`):**

The set has 164 pairs:
- **66 correct claims:** every claim of the clean smoke answers, with the law text it cites;
- **98 wrong twins** made from them by the errors that matter in law: 48 negation flips ("shall" → "shall not"),
  23 changed numbers (a term of years, a deadline, a fine) and 27 modal swaps ("may" ↔ "shall").

The threshold is fixed on the even-numbered claims and scored on the odd ones.

| checker | licence | languages | AUROC | accuracy (held-out half) | wrong caught | correct kept | AUROC negation / number / modal |
|---|---|---|---|---|---|---|---|
| **ModernBERT-large-zeroshot-v2.0** | Apache-2.0 | English | **.856** | **.819** | **.84** | **.79** | .936 / .897 / .679 |
| bge-m3-zeroshot-v2.0 | MIT | multilingual | .766 | .699 | .72 | .67 | .846 / .879 / .527 |
| mDeBERTa-v3-base-xnli (ours, D-196) | MIT | multilingual | .720 | .627 | .68 | .55 | .779 / .890 / .471 |
| xlm-roberta-large-xnli | MIT | multilingual | .638 | .590 | .64 | .52 | .721 / .717 / .425 |

- **Ours is not the best:** ModernBERT-large separates right from wrong claims clearly better (AUROC .856 against
  .720). The writer works in English (D-200), so an English-only checker fits.
- **None is good enough to gate answers on its own.** Even the best would drop about 1 correct claim in 5 and pass
  about 1 wrong claim in 6. **Modal swaps ("may" ↔ "shall") are the weakest point for all four**, and that is exactly
  the distinction T1's shall/may check already makes deterministically.
- At our production threshold (τ .389), mDeBERTa labels .646 of all pairs correctly.
- **Decision stands: T2 stays off (D-201, D-211).** If a model checker is brought back, ModernBERT-large-zeroshot
  replaces mDeBERTa, calibrated on a lawyer-labelled set.
- Limits: synthetic wrong claims, labels from our checks plus an author reading, and 164 pairs.

**LLM checkers considered, not tested (D-198):** Qwen3-14B, Gemma-4-12B-it, Ministral-3-14B. Deferred: no
claim-checking model for now (D-201); prevention first (D-202).

## 5. The Urdu helper (D-200)

**Recommended: tencent/Hy-MT3-7B** (Apache-2.0, 7.5B, Urdu among its core languages). Not yet run on our data.

Vendor figures (Tencent's paper; 33-language FLORES-200 averages, no Urdu-only figure):

| model | EN↔33 languages | low-resource↔EN | legal domain |
|---|---|---|---|
| **Hy-MT3-7B** | 93.64 | 90.35 | 91.69 |
| Gemma-4-31B | 93.23 | 85.82 | 87.88 |
| Index-Translate-9B | 92.49 | 87.95 | 88.05 |
| Gemma-4-E4B (8B) | 88.29 | 68.42 | 84.77 |
| Qwen3.8-27B, non-thinking | 85.44 | 78.78 | 88.18 |

- Urdu-targeted 8B models score low on UrduMMLU: Qalb-1.0-8B 34.8, Alif-1.0-8B 34.7. They are not candidates.
- The CPU fallback is Hy-MT3-1.8B.
- **Open:** a native Urdu reviewer reads a sample of its renderings.

## 6. OCR

- **Google Document AI** reads scans; **Tesseract** reads them independently. A page is released only where the
  two agree, and a page where they disagree goes to a human read (D-114).
- **Qwen3-VL-8B** was used as a cross-check reader of the 25th–27th Constitution Amendment Acts (D-076). It dropped
  table columns and misread damaged glyphs; each disagreement was settled against the image.
- **Surya** could not run: CMake could not enable CUDA on the Kaggle image.

## 7. Legal-domain LLMs (D-212, D-213)

**Question:** does a model trained for law write better grounded answers for us than the general writer?

**Design (owner, 30 Nov):** two legal LLMs against two top general models of their size, all on the **same 39
prompts** (the 9 smoke questions plus 30 training-style packets), graded by the same production checks:

| model | kind | base | licence | context | tested as |
|---|---|---|---|---|---|
| Suvir-Misra/gpt-oss-20b-indian-legal | legal (Indian statutes, tax) | gpt-oss-20B | Apache-2.0 | — | Q4_K_M (GGUF aff34310ca41) |
| Equall/SaulLM-54B-Instruct (Jul 2024) | legal (common law) | Mixtral 8×7B | MIT | 32,768 | Q3_K_M (GGUF 80fb1eaf4929); Q4_K_M (26.5 GB) does not fit 2× T4 with its cache |
| **Qwen/Qwen3.8-27B (ours)** | general | — | Apache-2.0 | 262,144 | Q4_K_M |
| google/gemma-4-31B-it | general | — | Apache-2.0 | 262,144 | Q4_K_M |
| Equall/Saul-7B-Instruct-v1 (Mar 2024) | legal, side note | Mistral-7B | MIT | 32,768, 4,096 window | Q4_K_M |

- SaulLM-141B is too large for any host available. LegalEvolver-Qwen3-8B is trained on Chinese law, so it is not a
  fair candidate.
- The Saul models' chat template has no system role, so the policy text heads the first user turn, word for word.

### 7.1 Results so far: the same 9 questions (smoke set, policy /4)

| model | verified | clean (D-211) | claims passing | why answers failed |
|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **9 / 9** | **8 / 9** | 47 / 47 | — |
| gpt-oss-20B Indian-legal | **0 / 9** | 0 / 9 | 6 / 6 | 3 refused for writing a citation from memory (`FORBIDDEN_CONTENT`); 6 too thin to stand as an answer (`ANSWER_INCOMPLETE`: no verified rule claim) |

Over all 39 prompts, gpt-oss-20B Indian-legal verified **1 of 39**:
- 13 were refused for content written from memory;
- 23 were incomplete;
- 1 was cut off, and 1 quoted words not in its source.

Its replies were short: a median of 125 output tokens, against about 900 for Qwen. Qwen3.8-27B verified 33 of the
same 39 (§7.3).

### 7.2 How the legal model answered, question by question (gpt-oss-20B vs ours)

Read from the graded replies (`evals/results/modelcmp-legalcmp{1,2}-2026-11-30.json`).

| question | gpt-oss-20B Indian-legal | Qwen3.8-27B (ours) |
|---|---|---|
| Can my landlord in Lahore evict me for not paying rent? | **Wrong law, from memory.** "No, the landlord cannot evict you for non-payment … eviction only … under the Code of Civil Procedure, 1908, section 96 … must file an application under section 13". The Punjab Rented Premises Act says the opposite (s.15: failure to pay rent within thirty days is a ground for eviction), and CPC s.96 is about appeals. Refused: a section number written by the model. | Correct, quoted: eviction lies if rent is not paid within thirty days of the due period (s.15); rent is due by the tenth of the next month where the agreement is silent. 6/6 claims, each with the Act's own words. |
| What is the punishment for qatl-i-amd? | A right-sounding paraphrase with **no quote**, and "section 304" written by the model. Refused (INV-1: the model may not write citations). | Verified, 7/7 claims, each resting on the words of PPC s.302. |
| section 302 Pakistan Penal Code | The closest to a good answer: it quoted s.302 and its fasad-fil-arz proviso and asked the deciding fact. But it **wrote "section 304" into a claim** (refused) and **repeated the same conflict block twice**. | Verified, 8/8, including the ta'zir branches, each quoted. |
| What does Article 25 say about equality? | The Article **pasted in one block, unquoted**; no rule claims. Incomplete. | Verified, 3/3, with the women-and-children exception kept as a qualification. |
| Within how many days must an arrested person be produced? | "Within twenty-four hours …" in one line, **unquoted**. Incomplete. | Verified, 3/3, including the **preventive-detention exception** of Art. 10(3). |
| Is a husband required to give notice after talaq? | "Yes, … notice in writing to the Chairman …": correct but **unquoted** and alone. Incomplete. | Verified, 5/5, including the penalty for not giving notice (simple imprisonment up to one year, a fine up to five thousand rupees, or both). |
| Punishment for cheque dishonour? | Correct in substance, **unquoted**, one line. Incomplete. | Verified, 5/5: the general offence, the financial-institution limb and the defence. |
| Punishment for a public servant who takes a bribe? | Correct in substance, unquoted. Incomplete. | Verified, 6/6, quoting the offence's four forms (accepts, obtains, agrees to accept, attempts to obtain). |
| Minimum age of marriage for a girl in Sindh? | "18 years", quoted, but no rule claim. Incomplete. | Verified, but **not clean**: it applied the Sindh **Hindus** Marriage Act to every girl in Sindh (the scope rule of D-211 drops it from training). |

**What the comparison shows:**
- **The legal model knows law but does not do our task.** It answers in one sentence from memory, and it does not
  quote the evidence it was given or split its answer into rule, qualification and condition. Where it relied on
  memory for a Pakistani question, it was wrong in substance (the eviction answer).
- **Our checks caught every one of its failures.** None of its wrong answers would have reached a user: the
  citation it invented was refused at T0, and its unquoted one-liners never passed the gate.
- **Ours is right because it reads, quotes and keeps the exceptions.** Every claim rests on the provision's own
  words, and exceptions a one-liner drops (Art. 10(3), Art. 25(3), the s.489F defence) are kept as qualifications.

**Withdrawn:** a first "Saul-7B" result (9 answered, 8 verified) was Qwen answering from a server left running
(D-214). Saul-7B and SaulLM-54B are being rerun.

### 7.3 All 39 prompts (`legalcmp4`, D-217)

Kaggle 2× T4, account 2, after the D-214 fixes. Every reply was confirmed to come from the model named. The prompts
are the same 39 that gpt-oss-20B answered in `legalcmp2`.

| model | verified | clean (D-211) | claims passing | why answers failed | median output tokens |
|---|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **33 / 39** | **26 / 39** | 178 / 185 | 4 wrote a law's year or a section number (T0); 1 quoted words not in the law; 1 had no verified rule claim | 907 |
| gpt-oss-20B Indian-legal (`legalcmp2`) | 1 / 39 | 1 / 39 | 26 / 29 | 13 wrote from memory (T0); 23 incomplete; 1 cut off; 1 bad quote | 125 |
| Saul-7B-Instruct | **0 / 39** | 0 | 7 / 7 | 30 had claims with no support; 7 incomplete; 1 forbidden content; 1 cut off | 856 |
| SaulLM-54B-Instruct | — | — | — | **not run:** the server could not build the answer schema's grammar for this GGUF, so all 39 requests were rejected (HTTP 400) before generation. Rerun without the grammar: `legalcmp5`, running | — |

- **Qwen3.8-27B** repeats its smoke result on the 9 smoke questions (9 verified, 8 clean).
  - On the 30 training-style packets it verified 24.
  - Of its 7 verified answers that are not clean, 6 carry one claim the renderer or T1 rejected, and 1 is the Sindh
    Hindus Marriage Act answer (C5).
  - Its failures are the fine-tuning targets: writing a law's year ("Ordinance, 1971") or "section 2" into a claim,
    where the renderer should print them.
- **Saul-7B cannot read our prompts.**
  - The prompts run from 11,383 to 27,314 tokens (median 21,187). Saul-7B is Mistral-7B v0.1, with a sliding
    attention window of 4,096 tokens (its config, read 30 Nov).
  - Under the schema grammar it filled the JSON with noise: 13 of 39 replies are runs of digits ("4, 4, 4, …"), and
    the rest are claims with empty support.
  - This is the model's design, not our checks: it was built for short legal passages, not a 20,000-token packet.
- **Conclusion for C4:** two legal LLMs measured on the same 39 prompts verified 1 and 0, against 33 for the writer.
  SaulLM-54B is the last one.
- Results: `evals/results/modelcmp-legalcmp4-2026-11-30.json`.

## 8. Urdu helper: first measurements (D-213)

The baseline, measured on the laptop's retrieval (CPU profile, 31 dev Urdu questions, gold units at recall@50):

| input to retrieval | recall@10 | recall@50 | MRR@10 | Urdu script r@50 | Roman Urdu r@50 |
|---|---|---|---|---|---|
| the Urdu question as asked (served today) | .532 | .774 | .304 | **1.0** | .65 |
| the English intended meaning (a translator's ceiling) | .484 | .774 | .317 | .818 | **.75** |

- On the CPU profile, **translation can only help Roman Urdu** (.65 → at most .75). Urdu-script questions already
  retrieve perfectly as asked, from the Urdu query understanding of D-109.
- The GPU profile's 8B space already reads both scripts (D-099). So the helper's main value is for the writer and for
  rendering Urdu answers, not for retrieval.
- The four translation models' first run failed (a kernel defect, fixed: each model now runs in its own process).

**The four translators** (`translatecmp2`, Kaggle 2× T4; each model card's own prompt; greedy; scored on the laptop's
retrieval, same cases):

| model | licence | recall@10 | recall@50 | MRR@10 | Urdu script r@50 | Roman Urdu r@50 | reference words kept |
|---|---|---|---|---|---|---|---|
| *the Urdu question as asked* | — | .532 | **.774** | .304 | **1.0** | .65 | — |
| *the English meaning (ceiling)* | — | .484 | .774 | .317 | .818 | **.75** | 1.0 |
| **GemmaX2-28-9B** | Gemma | **.565** | **.710** | .302 | .727 | **.70** | .204 |
| Gemma-4-E4B | Apache-2.0 | .468 | .677 | .259 | .636 | **.70** | .188 |
| MADLAD-400-7B | Apache-2.0 | **.565** | .645 | .290 | .636 | .65 | .177 |
| Hy-MT3-7B (recommended in D-200) | Apache-2.0 | .387 | .645 | .268 | .727 | .60 | .161 |

**Findings** (31 questions, so one case is about 3 points; read the direction, not the decimals):
- **Hy-MT3-7B, the model D-200 recommended, ranked last, and it fails Roman Urdu**, the main input path.
  - "Na-qabil-e-zamanat jurm mein zamanat kab mil sakti hai?" (when is bail granted in a non-bailable offence) became
    "Can a deposit be considered a debt in the case of breach of deposit?". It read *zamanat* (bail) as a security
    deposit.
  - GemmaX2-9B and Gemma-4-E4B both gave "When can bail be granted in a non-bailable offence?".
- **On Urdu script all four are fluent**, e.g. "On what grounds can a landlord in Punjab evict a tenant?". The
  differences are in Roman Urdu.
- **No translation beat the question as asked** on the CPU profile (best .710 against .774 at r@50). For retrieval,
  the Urdu question should be searched as written; D-109's Urdu query understanding already serves it.
- **So the helper's job narrows** to giving the writer an English question and rendering verified claims into Urdu.
  On the evidence here, **D-200's recommendation does not stand**:
  - GemmaX2-28-9B leads overall, but carries the Gemma licence, to be checked for commercial use;
  - Gemma-4-E4B (Apache-2.0) ties it on Roman Urdu;
  - either should be checked by a native reader before adoption.
- Not measured here: English → Urdu rendering of legal claims, the helper's other job. It needs a native reviewer.

### 8.1 Test (a): does the writer read an Urdu question as well as English? (D-216)

**Set-up** (`urduwriter`, Kaggle 2× T4; `tools/kaggle/urdu_writer_export.py --retrieve-with english`):
- The dev split's 31 Urdu questions were each retrieved once, using the English meaning, because the CPU gate passes
  only 3 as asked (C8). 12 passed and 19 abstained.
- On each passing packet, Qwen3.8-27B (Q4_K_M, thinking off, greedy) answered twice. "u" was the question as the
  person asked it, in Urdu script (7) or Roman Urdu (5). "e" was the golden set's English `intendedMeaning`.
- Only the question differs. The answers were graded by the production checks (T0, render, T1, T4).

| question given to the writer | verified | clean | refused at T0: quote not in the law | refused at T0: forbidden content |
|---|---|---|---|---|
| Urdu or Roman Urdu, as asked | **8 / 12** | 7 | 3 | 1 (wrote "section 5") |
| English `intendedMeaning` | **8 / 12** | 7 | 4 | 0 |

- **No loss from reading Urdu.** Per case:
  - both verified: 6;
  - only the Urdu: 2 (S10-U02, S3-U03);
  - only the English: 2 (S2-U04, S3-U05);
  - neither: 2. S1-U02 and S2-U03 failed by the same quote error in each language.
  - S5-U01 verified in both forms but is not clean in either.
- The refusals are quote errors (a quoted phrase not in the law), the fine-tuning target (FINETUNE-PLAN §1). They are
  not language errors.
- **A checker defect found and fixed (D-216).**
  - Two English answers were first refused as "quotations". T0's quotation pattern took the apostrophes of "Women's
    … Women's" and "Hindu woman's" for quotation marks.
  - An apostrophe inside or after a word now opens no quotation. Graded before the fix it was 8 (Urdu) against
    6 (English); after it, 8 against 8.
  - Regrading `legalcmp1` and `legalcmp2` with the fix changed no outcome.
- **Limits of this comparison.**
  - The "e" form is a topic label, not a question, e.g. "Disability and employment (Urdu variant of S10-C08)".
  - A rerun (`urdutr`, running) asks the author's faithful English translation of each of the 12 questions on the same
    packets (`tools/kaggle/urdu_writer_translations.json`). The evidence was checked identical (24 of 24 packets).
  - 12 cases: one case is about 8 points, so this shows no gap, not a proven parity.
- **The answer for C1 so far:** the writer needs no helper to read the question. Test (b), Qwen's own Urdu
  answers read by a native reader, is still open.
- Results: `evals/results/urdu-writer-test-a-2026-11-30.json` (graded before and after the fix).

## 9. Run log (what happened, in order)

| when (30 Nov) | run | account | what happened |
|---|---|---|---|
| afternoon | `legalcmp1`: Qwen3.8, Saul-7B, SaulLM-54B, 9 prompts | 2 | Qwen valid (9/9). **Saul-7B's 9 replies were Qwen's**: the previous server still held port 8080 (D-214). SaulLM-54B's server could not bind its port. |
| afternoon | `writercmp1`: 4 writers, 39 prompts | 2 | Only Qwen's part was valid (same defect); deleted to free the slot. |
| afternoon | `slatecmpa` | 3 | Ran with **no GPU and no internet**: the account was not yet phone-verified. Deleted. |
| evening | `legalcmp2`: gpt-oss-20B Indian-legal, SaulLM-54B | main | gpt-oss valid: **1/39 verified**. SaulLM-54B failed again (pushed before the fix). |
| evening | `translatecmp`: 4 translators | 4 | Hy-MT3 failed (transformers 5 returns a dictionary from the chat template); the others ran out of GPU memory left by it. Fixed, rerun as `translatecmp2`. |
| evening | `writercmp2`: Gemma-4-31B, Qwen3.6-27B, Mistral-24B | 2 | All three servers started, but the run checked the **old port 8080**, so every model stopped at "connection refused" before answering; nothing wrong was recorded. Fixed; rerun as `writercmp3`. |
| 21:03–22:40 | `urduwriter`: test (a), Qwen3.8 on 12 Urdu cases, 24 prompts | main | Valid. 8 of 12 verified asked in Urdu, against 6 for the English label; 8 and 8 once T0's apostrophe defect was fixed (D-216, §8.1). |
| 23:00 | `urdutr`: the same 12 cases asked in a faithful English translation, same packets | main | Running. |
| to 23:05 | `legalcmp4`: Qwen3.8, Saul-7B, SaulLM-54B on the 39 prompts | 2 | Valid for Qwen (33/39) and Saul-7B (0/39). SaulLM-54B: llama.cpp could not build the schema grammar for its GGUF ("token pieces do not match the text"), all 39 HTTP 400. |
| 23:09 | `legalcmp5`: SaulLM-54B alone, schema in the prompt, no grammar (`"grammar": false`); a ```json fence is removed before grading | 2 | Running. |
| evening | queued jobs on main, 3 and 4 | — | Several jobs sat queued for hours with quota available. Deleting and re-pushing freed some. Kaggle gives no reason for a queued job, and in practice only account 2 ran two GPU jobs at once. |

**Pending:**
- `writercmp3`: Gemma-4-31B, Qwen3.6-27B, Mistral-24B on the 39 prompts;
- `legalcmp4`: Qwen3.8, Saul-7B, SaulLM-54B on the 39 prompts;
- `translatecmp2` (running);
- `slatecmp2`: embeddings and rerankers;
- `pilot2`;
- the TPU test;
- the claim-checker comparison (laptop).

## 10. What is still open

- The writer bake-off on our data: Gemma-4-31B-it and Qwen3.6-27B against Qwen3.8-27B.
- Hy-MT3-7B's Urdu on legal text, with a native reviewer.
- The fine-tuned writer against its base, tuned 4-bit vs base 4-bit (FINETUNE-PLAN §5).
- A lawyer-labelled oracle set, the only fair way to measure any claim checker.
