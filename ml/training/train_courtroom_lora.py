"""QLoRA fine-tune of the courtroom *style* model (judge / counsel argument manner) on the SCP hearing corpus.

Separate from train_lora.py (statute QA, {context, question, answer}); this one reads the chat data written by
ml/courtroom_corpus/09_build_sft.py (ml/data/courtroom/{train,eval}.jsonl) and trains only on the assistant turn.

The adapter teaches manner -- bench scepticism, counsel pushing back, Urdu/English code-mixing. It is never a
source of legal facts or verdicts: simulation/ keeps citations closed to the case packet and verdicts rule-based.

Needs a CUDA GPU (free Kaggle 2xT4 / Colab T4 is enough for a 4B model in 4-bit):
    pip install -q "transformers>=4.51" peft bitsandbytes accelerate datasets
    python ml/training/train_courtroom_lora.py                       # train
    python ml/training/train_courtroom_lora.py --langs en,mixed      # skip transliterated-Urdu turns
    python ml/training/train_courtroom_lora.py --dry-run             # check data + token lengths, no GPU
    python ml/training/train_courtroom_lora.py --compare             # eval loss + sample replies, base vs adapter

Base model defaults to Qwen/Qwen3-4B because simulation/ already runs qwen3:4b locally, so the adapter can be
merged and served through the same Ollama path (see ml/courtroom_corpus/README.md, "Fine-tuning").
"""
import argparse
import json
import logging
import math
import pathlib
import random

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("courtroom_lora")

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data" / "courtroom"
OUT = ROOT / "ml" / "models" / "courtroom_style"


def load_rows(path: pathlib.Path, langs: set[str] | None, limit: int | None) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if langs:
        rows = [r for r in rows if r["meta"]["lang"] in langs]
    if limit:
        random.Random(0).shuffle(rows)
        rows = rows[:limit]
    return rows


def encode(tokenizer, messages: list[dict], max_len: int) -> dict | None:
    """Tokenise with the model's chat template; loss only on the assistant reply."""
    kwargs = {"enable_thinking": False}  # Qwen3 template switch; ignored by templates without it
    prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True, **kwargs)
    answer = messages[-1]["content"] + tokenizer.eos_token
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(answer, add_special_tokens=False)["input_ids"]
    if len(prompt_ids) + len(answer_ids) > max_len:
        # Keep the end of the context (the turns being answered); never cut the reply.
        keep = max_len - len(answer_ids)
        if keep < 128:
            return None
        prompt_ids = prompt_ids[:64] + prompt_ids[-(keep - 64):]  # system prefix + recent turns
    ids = prompt_ids + answer_ids
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": [-100] * len(prompt_ids) + answer_ids}


class Collator:
    def __init__(self, pad_id: int):
        self.pad_id = pad_id

    def __call__(self, batch):
        import torch
        width = max(len(b["input_ids"]) for b in batch)
        pad = lambda seq, v: seq + [v] * (width - len(seq))
        return {
            "input_ids": torch.tensor([pad(b["input_ids"], self.pad_id) for b in batch]),
            "attention_mask": torch.tensor([pad(b["attention_mask"], 0) for b in batch]),
            "labels": torch.tensor([pad(b["labels"], -100) for b in batch]),
        }


def build_dataset(tokenizer, rows, max_len):
    encoded = [e for e in (encode(tokenizer, r["messages"], max_len) for r in rows) if e]
    log.info("encoded %d/%d examples (rest too long)", len(encoded), len(rows))
    return encoded


def dry_run(args, tokenizer):
    for split in ("train", "eval"):
        rows = load_rows(DATA / f"{split}.jsonl", args.langs, args.limit)
        enc = build_dataset(tokenizer, rows, args.max_len)
        lengths = sorted(len(e["input_ids"]) for e in enc)
        trained = sum(sum(1 for t in e["labels"] if t != -100) for e in enc)
        log.info("%s: %d examples, tokens p50=%d p95=%d max=%d, trained tokens=%d", split, len(enc),
                 lengths[len(lengths) // 2], lengths[int(len(lengths) * 0.95)], lengths[-1], trained)
    sample = encode(tokenizer, load_rows(DATA / "train.jsonl", args.langs, 1)[0]["messages"], args.max_len)
    answer = [t for t in sample["labels"] if t != -100]
    log.info("sample reply as the model sees it: %r", tokenizer.decode(answer)[:200])


def load_model(args, adapter: str | None = None):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=torch.float16)  # T4 has no bf16
    model = AutoModelForCausalLM.from_pretrained(args.base_model, quantization_config=quant, device_map="auto",
                                                 torch_dtype=torch.float16)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
    return model


def train(args, tokenizer):
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import Trainer, TrainingArguments

    if not torch.cuda.is_available():
        raise SystemExit("No CUDA GPU. Run this on Kaggle/Colab (see ml/courtroom_corpus/README.md), or use --dry-run.")
    train_ds = build_dataset(tokenizer, load_rows(DATA / "train.jsonl", args.langs, args.limit), args.max_len)
    eval_ds = build_dataset(tokenizer, load_rows(DATA / "eval.jsonl", args.langs, 300), args.max_len)

    model = prepare_model_for_kbit_training(load_model(args), use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(
        r=args.lora_r, lora_alpha=2 * args.lora_r, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()

    steps = math.ceil(len(train_ds) / (args.batch * args.grad_accum)) * args.epochs
    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(args.out), num_train_epochs=args.epochs, per_device_train_batch_size=args.batch,
            per_device_eval_batch_size=args.batch, gradient_accumulation_steps=args.grad_accum,
            learning_rate=args.lr, lr_scheduler_type="cosine", warmup_steps=max(10, steps // 20),
            fp16=True, optim="paged_adamw_8bit", logging_steps=20, eval_strategy="steps",
            eval_steps=max(50, steps // 6), save_strategy="steps", save_steps=max(50, steps // 6),
            save_total_limit=2, load_best_model_at_end=True, metric_for_best_model="eval_loss",
            report_to="none", remove_unused_columns=False, gradient_checkpointing=True,
            group_by_length=True),
        train_dataset=train_ds, eval_dataset=eval_ds, data_collator=Collator(tokenizer.pad_token_id))
    trainer.train()
    adapter_dir = args.out / "adapter"
    model.save_pretrained(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)
    metrics = trainer.evaluate()
    metrics["eval_perplexity"] = math.exp(metrics["eval_loss"])
    (args.out / "train_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    log.info("saved adapter to %s | eval perplexity %.2f", adapter_dir, metrics["eval_perplexity"])


def eval_loss(model, tokenizer, ds, batch):
    import torch
    model.eval()
    collate, total, count = Collator(tokenizer.pad_token_id), 0.0, 0
    for i in range(0, len(ds), batch):
        b = {k: v.to(model.device) for k, v in collate(ds[i:i + batch]).items()}
        with torch.no_grad():
            out = model(**b)
        n = int((b["labels"][:, 1:] != -100).sum())
        total += out.loss.item() * n
        count += n
    return total / max(count, 1)


def compare(args, tokenizer):
    """Held-out loss for base vs adapter, plus side-by-side replies to a few unseen hearing contexts."""
    import torch
    rows = load_rows(DATA / "eval.jsonl", args.langs, 200)
    ds = build_dataset(tokenizer, rows, args.max_len)
    adapter = str(args.out / "adapter")
    report = ["# Courtroom style model: base vs adapter", ""]
    results = {}
    for name, ad in (("base", None), ("adapter", adapter)):
        model = load_model(args, ad)
        results[name] = eval_loss(model, tokenizer, ds, args.batch)
        log.info("%s held-out loss %.4f (ppl %.2f)", name, results[name], math.exp(results[name]))
        if name == "adapter":
            report += [f"Held-out loss: base {results['base']:.4f} -> adapter {results['adapter']:.4f} "
                       f"(perplexity {math.exp(results['base']):.1f} -> {math.exp(results['adapter']):.1f}, "
                       f"{len(ds)} unseen-hearing examples).", "", "## Sample replies", ""]
        outputs = []
        for r in random.Random(1).sample(rows, min(6, len(rows))):
            prompt = tokenizer.apply_chat_template(r["messages"][:-1], tokenize=False, add_generation_prompt=True,
                                                   enable_thinking=False)
            ids = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
            with torch.no_grad():
                gen = model.generate(**ids, max_new_tokens=160, do_sample=True, temperature=0.7, top_p=0.9)
            outputs.append(tokenizer.decode(gen[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
        results[name + "_samples"] = outputs
        del model
        torch.cuda.empty_cache()
    for i, r in enumerate(random.Random(1).sample(rows, min(6, len(rows)))):
        report += [f"### {i + 1}. {r['meta']['role']} ({r['meta']['lang']})", "", "```", r["messages"][1]["content"][-600:], "```",
                   f"**Real hearing:** {r['messages'][2]['content'][:300]}", "",
                   f"**Base:** {results['base_samples'][i][:300]}", "", f"**Adapter:** {results['adapter_samples'][i][:300]}", ""]
    (args.out / "compare_report.md").write_text("\n".join(report), encoding="utf-8")
    log.info("wrote %s", args.out / "compare_report.md")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default="Qwen/Qwen3-4B")
    parser.add_argument("--langs", default="", help="comma list of en,mixed,ur to keep (default: all)")
    parser.add_argument("--limit", type=int, default=None, help="cap train examples (smoke tests)")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--max-len", type=int, default=1536)
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    args.langs = {x for x in args.langs.split(",") if x} or None
    args.out.mkdir(parents=True, exist_ok=True)

    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    if args.dry_run:
        dry_run(args, tokenizer)
    elif args.compare:
        compare(args, tokenizer)
    else:
        train(args, tokenizer)


if __name__ == "__main__":
    main()
