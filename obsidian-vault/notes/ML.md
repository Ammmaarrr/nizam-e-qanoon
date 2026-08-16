---
tags:
  - ml
  - rag
---
# ML

## Role
The ML area covers embeddings, reranking, translation, fine-tuning, and evaluation.

## Core Models
- Embeddings: `sentence-transformers/all-MiniLM-L6-v2`
- Reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2`
- Translation: `facebook/nllb-200-distilled-600M`
- Generation: Llama-3-8B-Instruct with LoRA adapter

## Constraints
- Answers must stay grounded in retrieved chunks.
- Faithfulness and citation accuracy matter more than answer length.
- Out-of-corpus questions should be refused rather than hallucinated.

## Training
- Main training entrypoint: `ml/training/train_lora.py`
- Configuration: `ml/training/config.yaml`
