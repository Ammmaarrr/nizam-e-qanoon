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

## 7. Legal-domain LLMs (D-212)

**Question:** does a model trained for law write better grounded answers for us than the general writer?

**Models:**

| model | base | licence | context | tested as |
|---|---|---|---|---|
| Equall/Saul-7B-Instruct-v1 (Mar 2024) | Mistral-7B | MIT | 32,768 positions, 4,096 sliding window | Q4_K_M (mradermacher GGUF d29201363c90) |
| Equall/SaulLM-54B-Instruct (Jul 2024) | Mixtral 8×7B | MIT | 32,768 | Q3_K_M (mradermacher GGUF 80fb1eaf4929): Q4_K_M (26.5 GB) does not fit 2× T4 with its cache |
| Equall/SaulLM-141B-Instruct | Mixtral 8×22B | MIT | 65,536 | not tested: too large for any host available |

**Method:**
- The 9 smoke questions, rebuilt under policy /4. All three models ran in one Kaggle session (2× T4, llama.cpp),
  with the same prompts and the same JSON schema.
- Temperature 0; graded by the same production checks.
- The Saul models' chat template has no system role, so the policy text heads the first user turn, word for word.

**Results:** *pending: the run `legalcmp1` is on Kaggle.*

## 8. What is still open

- The writer bake-off on our data: Gemma-4-31B-it and Qwen3.6-27B against Qwen3.8-27B.
- Hy-MT3-7B's Urdu on legal text, with a native reviewer.
- The fine-tuned writer against its base, tuned 4-bit vs base 4-bit (FINETUNE-PLAN §5).
- A lawyer-labelled oracle set, the only fair way to measure any claim checker.
