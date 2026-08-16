"""
LoRA Fine-Tuning Pipeline for Nizam-e-Qanoon
=============================================
Fine-tunes an open-weights LLM (Llama-3-8B or similar) on Pakistani legal Q&A data
using Parameter-Efficient Fine-Tuning (PEFT) with Low-Rank Adaptation (LoRA).

Architecture per scope document:
- Freezes original model weights (99%+ parameter reduction)
- Injects trainable rank-decomposition matrices into attention layers
- Requires single consumer GPU (16-24GB VRAM)
- Trained on: Pakistani legal Q&A, statutory interpretation, judgment analysis

Usage:
    python ml/training/train_lora.py --config ml/training/config.yaml
"""

import argparse
import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import torch
import yaml
from datasets import Dataset
from peft import LoraConfig, TaskType, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    DataCollatorForSeq2Seq,
    Trainer,
    TrainingArguments,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


# ── Configuration ──────────────────────────────────────────────────────────────

@dataclass
class LoRATrainingConfig:
    # Model
    base_model_id: str = "meta-llama/Meta-Llama-3-8B-Instruct"
    output_dir: str = "ml/models/nizam_llm"
    adapter_dir: str = "ml/models/nizam_llm/lora_adapter"

    # LoRA hyperparameters (Hu et al., ICLR 2022)
    lora_r: int = 16                    # rank of decomposition matrices
    lora_alpha: int = 32                # scaling factor
    lora_dropout: float = 0.05
    lora_target_modules: List[str] = field(
        default_factory=lambda: ["q_proj", "v_proj", "k_proj", "o_proj"]
    )

    # Quantization (QLoRA) — 4-bit for 16GB VRAM
    use_4bit: bool = True
    bnb_4bit_quant_type: str = "nf4"
    bnb_4bit_compute_dtype: str = "float16"

    # Training
    num_train_epochs: int = 3
    per_device_train_batch_size: int = 4
    gradient_accumulation_steps: int = 4
    learning_rate: float = 2e-4
    warmup_steps: int = 100
    max_seq_length: int = 2048
    save_steps: int = 500
    logging_steps: int = 50
    eval_steps: int = 200

    # Data
    train_data_path: str = "ml/data/train_qa.jsonl"
    eval_data_path: str = "ml/data/eval_qa.jsonl"


# ── Prompt Template ────────────────────────────────────────────────────────────

PROMPT_TEMPLATE = """<|system|>
You are Nizam-e-Qanoon, Pakistan's intelligent legal assistant. Answer questions ONLY based on Pakistani law.
Every answer must cite the specific statute or judgment. Never fabricate legal information.
</s>
<|context|>
{context}
</s>
<|user|>
{question}
</s>
<|assistant|>
{answer}"""


def format_prompt(example: Dict) -> str:
    """Format a training example into the prompt template."""
    context = example.get("context", "")
    question = example.get("question", "")
    answer = example.get("answer", "")
    return PROMPT_TEMPLATE.format(context=context, question=question, answer=answer)


# ── Data Loading ───────────────────────────────────────────────────────────────

def load_jsonl(path: str) -> List[Dict]:
    """Load JSONL file where each line is a JSON object."""
    data = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                data.append(json.loads(line))
    logger.info("Loaded %d examples from %s", len(data), path)
    return data


def tokenize_dataset(examples, tokenizer, max_length: int):
    """Tokenize formatted prompts."""
    texts = [format_prompt(ex) for ex in examples]
    tokenized = tokenizer(
        texts,
        max_length=max_length,
        padding="max_length",
        truncation=True,
        return_tensors="pt",
    )
    tokenized["labels"] = tokenized["input_ids"].clone()
    return tokenized


# ── Training ───────────────────────────────────────────────────────────────────

def train(config: LoRATrainingConfig) -> None:
    logger.info("=" * 60)
    logger.info("Nizam-e-Qanoon LoRA Fine-Tuning")
    logger.info("Base model: %s", config.base_model_id)
    logger.info("LoRA rank: %d, alpha: %d", config.lora_r, config.lora_alpha)
    logger.info("=" * 60)

    # ── GPU check ────────────────────────────────────────────────────────────
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required for LoRA fine-tuning. No GPU detected.")
    logger.info("GPU: %s | VRAM: %.1f GB", torch.cuda.get_device_name(0),
                torch.cuda.get_device_properties(0).total_memory / 1e9)

    # ── Quantization config (QLoRA) ───────────────────────────────────────────
    bnb_config = None
    if config.use_4bit:
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type=config.bnb_4bit_quant_type,
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )

    # ── Load tokenizer ────────────────────────────────────────────────────────
    logger.info("Loading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(config.base_model_id, trust_remote_code=True)
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # ── Load base model ───────────────────────────────────────────────────────
    logger.info("Loading base model with 4-bit quantization...")
    model = AutoModelForCausalLM.from_pretrained(
        config.base_model_id,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=True,
        torch_dtype=torch.float16,
    )
    model.config.use_cache = False
    model.config.pretraining_tp = 1

    # ── Prepare for QLoRA ─────────────────────────────────────────────────────
    model = prepare_model_for_kbit_training(model)

    # ── LoRA configuration (Hu et al., ICLR 2022) ─────────────────────────────
    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=config.lora_r,
        lora_alpha=config.lora_alpha,
        target_modules=config.lora_target_modules,
        lora_dropout=config.lora_dropout,
        bias="none",
        inference_mode=False,
    )

    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # ── Load datasets ─────────────────────────────────────────────────────────
    train_data = load_jsonl(config.train_data_path)
    eval_data = load_jsonl(config.eval_data_path)

    train_texts = [format_prompt(ex) for ex in train_data]
    eval_texts = [format_prompt(ex) for ex in eval_data]

    def tokenize(texts):
        return tokenizer(
            texts,
            max_length=config.max_seq_length,
            padding="max_length",
            truncation=True,
        )

    train_encodings = tokenize(train_texts)
    eval_encodings = tokenize(eval_texts)

    class LegalDataset(torch.utils.data.Dataset):
        def __init__(self, encodings):
            self.encodings = encodings

        def __len__(self):
            return len(self.encodings["input_ids"])

        def __getitem__(self, idx):
            return {
                "input_ids": torch.tensor(self.encodings["input_ids"][idx]),
                "attention_mask": torch.tensor(self.encodings["attention_mask"][idx]),
                "labels": torch.tensor(self.encodings["input_ids"][idx]),
            }

    train_dataset = LegalDataset(train_encodings)
    eval_dataset = LegalDataset(eval_encodings)

    # ── Training arguments ────────────────────────────────────────────────────
    training_args = TrainingArguments(
        output_dir=config.output_dir,
        num_train_epochs=config.num_train_epochs,
        per_device_train_batch_size=config.per_device_train_batch_size,
        gradient_accumulation_steps=config.gradient_accumulation_steps,
        learning_rate=config.learning_rate,
        warmup_steps=config.warmup_steps,
        fp16=True,
        logging_steps=config.logging_steps,
        evaluation_strategy="steps",
        eval_steps=config.eval_steps,
        save_strategy="steps",
        save_steps=config.save_steps,
        load_best_model_at_end=True,
        report_to="none",
        optim="paged_adamw_8bit",
        group_by_length=True,
    )

    # ── Trainer ───────────────────────────────────────────────────────────────
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        tokenizer=tokenizer,
    )

    logger.info("Starting training...")
    trainer.train()

    # ── Save LoRA adapter ─────────────────────────────────────────────────────
    Path(config.adapter_dir).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(config.adapter_dir)
    tokenizer.save_pretrained(config.output_dir)
    logger.info("LoRA adapter saved to %s", config.adapter_dir)
    logger.info("Training complete.")


# ── Data Preparation ───────────────────────────────────────────────────────────

def prepare_training_data_from_statutes(statutes_dir: str, output_path: str) -> None:
    """
    Convert scraped statute text into training Q&A pairs.
    Each statute section becomes multiple Q&A examples.
    """
    import re
    from pathlib import Path

    qa_pairs = []
    statute_files = list(Path(statutes_dir).glob("*.txt"))
    logger.info("Preparing training data from %d statute files...", len(statute_files))

    for statute_file in statute_files:
        text = statute_file.read_text(encoding="utf-8")
        title = statute_file.stem.replace("_", " ")

        # Extract sections
        sections = re.split(r'\n(?=Section \d+|Article \d+|\d+\.\s)', text)

        for section in sections[:50]:  # limit per statute
            section = section.strip()
            if len(section) < 100:
                continue

            # Generate Q&A pair
            qa_pairs.append({
                "context": f"{title}\n\n{section}",
                "question": f"What does {title} say about this provision?",
                "answer": f"According to {title}: {section[:500]}",
                "source": title,
            })

    # 80/20 train/eval split
    split_idx = int(len(qa_pairs) * 0.8)
    train_pairs = qa_pairs[:split_idx]
    eval_pairs = qa_pairs[split_idx:]

    train_path = output_path.replace(".jsonl", "_train.jsonl")
    eval_path = output_path.replace(".jsonl", "_eval.jsonl")

    with open(train_path, "w", encoding="utf-8") as f:
        for pair in train_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    with open(eval_path, "w", encoding="utf-8") as f:
        for pair in eval_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    logger.info("Training data: %d train, %d eval examples", len(train_pairs), len(eval_pairs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train LoRA on Pakistani legal data")
    parser.add_argument("--config", type=str, default="ml/training/config.yaml")
    parser.add_argument("--prepare-data-only", action="store_true")
    args = parser.parse_args()

    config = LoRATrainingConfig()

    if Path(args.config).exists():
        with open(args.config) as f:
            cfg_dict = yaml.safe_load(f)
        for k, v in cfg_dict.items():
            if hasattr(config, k):
                setattr(config, k, v)

    if args.prepare_data_only:
        Path("ml/data").mkdir(parents=True, exist_ok=True)
        prepare_training_data_from_statutes("data/statutes", "ml/data/legal_qa.jsonl")
    else:
        train(config)
