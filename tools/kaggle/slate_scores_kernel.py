# Kaggle GPU kernel (D-213): score the reranker bake-off's (question, passage) pairs with EMBEDDING models and with
# rerankers that need their own libraries, so every model is judged on the same dev slates by evals/rerank_eval.py.
# The dataset holds pairs.jsonl ({"pid", "q", "p"}; evals/rerank_slates.py: questions and statute passages, no gold)
# and models.json: [slug, ...]. Output: out/scores-<slug>.npy (float32 by pid), out/run.json (versions, revisions,
# seconds, errors). A model that fails is recorded and the next one runs.
#
# Embedding models: question and passage embedded separately, score = cosine. fp16, spread over both GPUs; pooling as
# each model card states. Instruct models get the statutes' task text on the question only (as D-099 embedded it).
import glob
import json
import os
import subprocess
import sys
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
if len(sys.argv) == 1:                                     # the parent installs once; each model runs in a child
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==4.51.3", "accelerate==1.6.0",
                    "FlagEmbedding", "mxbai-rerank", "sentencepiece"], check=False)
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from huggingface_hub import HfApi  # noqa: E402
from transformers import AutoModel, AutoTokenizer  # noqa: E402

TASK = "Given a question about Pakistani law, retrieve the statutory provisions that answer it"
# slug: (hub, pooling, query template). Pooling: last (last token, left padding, EOS appended), cls, mean.
EMBED = {
    "emb-qwen3-8b": ("Qwen/Qwen3-Embedding-8B", "last", "Instruct: " + TASK + "\nQuery:{q}"),
    "emb-gte-qwen2-7b": ("Alibaba-NLP/gte-Qwen2-7B-instruct", "last", "Instruct: " + TASK + "\nQuery: {q}"),
    "emb-e5-mistral-7b": ("intfloat/e5-mistral-7b-instruct", "last", "Instruct: " + TASK + "\nQuery: {q}"),
    "emb-linq-mistral-7b": ("Linq-AI-Research/Linq-Embed-Mistral", "last", "Instruct: " + TASK + "\nQuery: {q}"),
    "emb-bge-m3": ("BAAI/bge-m3", "cls", "{q}"),
    "emb-me5-large-instruct": ("intfloat/multilingual-e5-large-instruct", "mean", "Instruct: " + TASK + "\nQuery: {q}"),
    "emb-qwen3-0.6b": ("Qwen/Qwen3-Embedding-0.6B", "last", "Instruct: " + TASK + "\nQuery:{q}"),
    "emb-arctic-l-v2": ("Snowflake/snowflake-arctic-embed-l-v2.0", "cls", "query: {q}"),
}
RERANK = {
    "rr-bge-v2-gemma": "BAAI/bge-reranker-v2-gemma",
    "rr-mxbai-large-v2": "mixedbread-ai/mxbai-rerank-large-v2",
    "rr-jina-m0": "jinaai/jina-reranker-m0",
}
CHECK: dict = {}               # self-checks a model's run records in its one-<slug>.json
MAXLEN = 1024                  # rerankers read question and passage together
EMBED_MAXLEN = 512             # what the corpus was embedded at (D-098, D-099)

pairs = [json.loads(x) for x in open(sorted(glob.glob("/kaggle/input/**/pairs.jsonl", recursive=True))[0])]
models = json.load(open(sorted(glob.glob("/kaggle/input/**/models.json", recursive=True))[0]))
run = {"pairs": len(pairs), "gpus": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())],
       "torch": torch.__version__, "models": {}}


def save():
    json.dump(run, open(f"{OUT}/run.json", "w"), indent=1)


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load(hub, pooling):
    tok = AutoTokenizer.from_pretrained(hub, trust_remote_code=True, padding_side="left" if pooling == "last" else "right")
    m = AutoModel.from_pretrained(hub, trust_remote_code=True, torch_dtype=torch.float16, device_map="auto",
                                  max_memory={0: "12GiB", 1: "13GiB"}).eval()
    return tok, m


def embed_all(tok, m, pooling, texts, batch):
    dev = next(m.parameters()).device
    out = [None] * len(texts)
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    for s in range(0, len(order), batch):
        idx = order[s:s + batch]
        # D-220: tokenised exactly as each model card does (the tokenizer as shipped, nothing appended). slatecmp3
        # appended tok.eos_token after the tokenizer's own end: Qwen3-Embedding ends every text with <|endoftext|>
        # but declares <|im_end|> as eos, so the pooled position was a token the model never pools (.542 for the
        # served 8B, below the unranked slate)
        enc = tok([texts[i] for i in idx], truncation=True, max_length=EMBED_MAXLEN, padding=False)
        ids = enc["input_ids"]
        n = max(map(len, ids))
        pad = tok.pad_token_id if tok.pad_token_id is not None else (tok.eos_token_id or 0)
        if pooling == "last":
            input_ids = torch.tensor([[pad] * (n - len(x)) + x for x in ids])
            mask = torch.tensor([[0] * (n - len(x)) + [1] * len(x) for x in ids])
        else:
            input_ids = torch.tensor([x + [pad] * (n - len(x)) for x in ids])
            mask = torch.tensor([[1] * len(x) + [0] * (n - len(x)) for x in ids])
        with torch.inference_mode():
            h = m(input_ids=input_ids.to(dev), attention_mask=mask.to(dev)).last_hidden_state
            mk = mask.to(h.device)
            if pooling == "last":                      # pool first, then fp32: never the whole [b, n, d] in fp32
                v = h[:, -1].float()
            elif pooling == "cls":
                v = h[:, 0].float()
            else:
                v = (h.float() * mk[..., None]).sum(1) / mk.sum(1, keepdim=True)
            v = F.normalize(v, dim=-1).cpu().numpy()
            del h
        for j, i in enumerate(idx):
            out[i] = v[j]
    return np.stack(out)


def score_embedding(slug):
    hub, pooling, qt = EMBED[slug]
    qs = sorted({p["q"] for p in pairs})
    ps = sorted({p["p"] for p in pairs})
    tok, m = load(hub, pooling)                        # loaded once for questions and passages
    batch = 4 if hub.endswith(("8B", "7B-instruct", "7b-instruct", "Mistral")) else 16
    qv = embed_all(tok, m, pooling, [qt.format(q=q) for q in qs], batch)
    pv = embed_all(tok, m, pooling, ps, batch)
    qi, pi = {q: i for i, q in enumerate(qs)}, {p: i for i, p in enumerate(ps)}
    if slug == "emb-qwen3-0.6b":                       # D-220: this file's path against sentence-transformers' own
        del m
        torch.cuda.empty_cache()
        try:
            from sentence_transformers import SentenceTransformer
            st = SentenceTransformer(hub, device="cuda:0", model_kwargs={"torch_dtype": torch.float16},
                                     tokenizer_kwargs={"padding_side": "left"})
            st.max_seq_length = EMBED_MAXLEN
            ref = st.encode(ps[:16], batch_size=8, normalize_embeddings=True, convert_to_numpy=True)
            CHECK["st_cos_min"] = round(float(min((ref * pv[:16]).sum(1))), 4)
            say(slug, "agreement with sentence-transformers, min cosine", CHECK["st_cos_min"])
        except Exception as e:  # noqa: BLE001  -- the check never costs the scores
            CHECK["st_check_error"] = repr(e)[:300]
    return np.array([float(qv[qi[x["q"]]] @ pv[pi[x["p"]]]) for x in pairs], dtype=np.float32)


def score_reranker(slug):
    hub = RERANK[slug]
    qp = [[x["q"], x["p"]] for x in pairs]
    if slug == "rr-bge-v2-gemma":
        from FlagEmbedding import FlagLLMReranker
        m = FlagLLMReranker(hub, use_fp16=True, devices=["cuda:0"])
        return np.array(m.compute_score(qp, batch_size=8, max_length=MAXLEN), dtype=np.float32)
    if slug == "rr-mxbai-large-v2":
        from mxbai_rerank import MxbaiRerankV2
        m = MxbaiRerankV2(hub, torch_dtype=torch.float16, device="cuda:0", max_length=MAXLEN)
        scores = np.full(len(pairs), np.nan, dtype=np.float32)
        by_q = {}
        for x in pairs:
            by_q.setdefault(x["q"], []).append(x)
        for q, xs in by_q.items():
            res = m.rank(q, [x["p"] for x in xs], return_documents=False, top_k=len(xs))
            for r in res:
                scores[xs[r.index]["pid"]] = r.score
        return scores
    if slug == "rr-jina-m0":
        m = AutoModel.from_pretrained(hub, torch_dtype=torch.float16, trust_remote_code=True).to("cuda:0").eval()
        out = []
        for s in range(0, len(qp), 16):
            out += list(m.compute_score(qp[s:s + 16], max_length=MAXLEN, doc_type="text"))
        return np.array(out, dtype=np.float32)
    raise KeyError(slug)


def one(slug):
    """one model, in its own process (slatecmp2: the first 8B ran out of memory and every model after it inherited
    the full GPUs; D-214's lesson, as in translate_kernel.py)"""
    t = time.time()
    hub = EMBED[slug][0] if slug in EMBED else RERANK.get(slug)
    rec = {"hub": hub}
    try:
        rec["revision"] = HfApi().model_info(hub).sha
        s = score_embedding(slug) if slug in EMBED else score_reranker(slug)
        assert len(s) == len(pairs) and np.isfinite(s).all(), "scores missing or not finite"
        np.save(f"{OUT}/scores-{slug}.npy", s)
        rec.update(ok=True, seconds=round(time.time() - t), **CHECK)
        say(slug, "ok", rec["seconds"], "s")
    except Exception as e:  # noqa: BLE001
        rec.update(ok=False, seconds=round(time.time() - t), error=repr(e)[:500], trace=traceback.format_exc()[-2500:])
        say(slug, "FAILED", repr(e)[:300])
    json.dump(rec, open(f"{OUT}/one-{slug}.json", "w"))


if len(sys.argv) > 1:
    one(sys.argv[1])
else:
    for slug in models:
        subprocess.run([sys.executable, os.path.abspath(__file__), slug], check=False)
        try:
            run["models"][slug] = json.load(open(f"{OUT}/one-{slug}.json"))
        except FileNotFoundError:
            run["models"][slug] = {"ok": False, "error": "the model's process wrote nothing (crashed)"}
        save()
    say("done")
