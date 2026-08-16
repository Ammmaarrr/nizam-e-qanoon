# ML — Claude context

Training, evaluation, and model artefacts for the Nizam-e-Qanoon LLM layer.

## Layout

```
ml/
├── training/
│   ├── train_lora.py      LoRA/QLoRA fine-tune of Llama-3-8B-Instruct
│   └── config.yaml        Hyperparams, dataset paths, output dir
├── data/                  Training/eval datasets (JSONL)
├── models/                Fine-tuned checkpoints (gitignored — large)
└── evaluation/            Eval scripts, metrics (faithfulness, citation accuracy)
```

## Model pipeline

| Stage | Model | Role |
|---|---|---|
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | 384-dim, indexed in Qdrant |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Scores retrieval chunks; gate at `RELEVANCE_THRESHOLD=0.5` |
| Translation | `facebook/nllb-200-distilled-600M` | Urdu (`urd_Arab`) ↔ English (`eng_Latn`) for CLIR |
| Generation | Llama-3-8B-Instruct + LoRA adapter | Final grounded answer |

Backend reads these via `app/core/config.py` (env vars `EMBEDDING_MODEL`, `RERANKER_MODEL`, `TRANSLATION_MODEL`, `LLM_MODEL_PATH`).

## Generation constraints

- `LLM_TEMPERATURE=0.1` — near-deterministic, legally safe.
- `LLM_MAX_NEW_TOKENS=1024` — keep answers scoped.
- Every generation **must** be conditioned on retrieved chunks that passed the relevance gate. No free-form answers.

## Training

```bat
cd D:\fyp\ml\training
python train_lora.py --config config.yaml
```

Tune epochs, LR, and rank in `config.yaml`. Output goes to `ml/models/nizam_llm/` (matches `LLM_MODEL_PATH` in `.env`).

## Evaluation targets

The RAG system is graded on:
1. **Faithfulness** — every claim traceable to a cited chunk (target ≥ 0.95).
2. **Citation accuracy** — cited section actually contains the claim.
3. **Refusal rate on out-of-corpus questions** — should be high; hallucination is worse than "I don't know."
4. **Bilingual parity** — same question in Urdu and English should return equivalent results.

## Status

- Training scripts: ✅ present
- Training run: ❌ not yet executed
- Eval harness: ❌ skeleton only
- Datasets: ❌ need to be built from scraped statutes + annotated QA pairs
