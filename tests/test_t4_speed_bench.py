"""D-444: the T4 speed test. The packing must read the same tokens at the same positions as the service, and the benchmark
must edit only its own copy of the live job."""
import json
import random
import sys
from itertools import combinations
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "kaggle")]
import rerank_packing as RP  # noqa: E402
from nizam.inference import gpu_service as S  # noqa: E402
import t4_speed_bench as TB  # noqa: E402


def _padded(lengths, groups):
    return sum(max(lengths[i] for i in g) * len(g) for g in groups)


def test_partition_covers_every_row_once_with_the_least_padding():
    rng = random.Random(7)
    for n in (1, 2, 7, 9):
        lengths = [rng.randint(5, 90) for _ in range(n)]
        for k in (1, 2, 3):
            got = S.partition(lengths, k)
            assert sorted(i for g in got for i in g) == list(range(n)) and len(got) == min(k, n)
            order = sorted(range(n), key=lambda i: lengths[i])
            every = [[order[a:b] for a, b in zip((0, *c), (*c, n))] for c in combinations(range(1, n), min(k, n) - 1)]
            assert _padded(lengths, got) == min(_padded(lengths, g) for g in every)


def test_no_run_holds_more_than_the_cards_batch():
    """a call of long sections takes more runs than asked, never a larger batch than the service read before"""
    rng = random.Random(5)
    for n in (1, 6, 30, 50):
        lengths = [rng.randint(100, 1024) for _ in range(n)]
        got = S.partition(lengths, 5, cap=3000)
        assert sorted(i for g in got for i in g) == list(range(n)) and len(got) >= min(5, n)
        assert all(len(g) == 1 or max(lengths[i] for i in g) * len(g) <= 3000 for g in got)
    assert [len(g) for g in S.partition([900, 900], 1, cap=800)] == [1, 1]       # one row alone always goes


def test_common_prefix_leaves_every_row_a_token():
    assert S.common_prefix([[1, 2, 3, 4], [1, 2, 9, 4]]) == 2
    assert S.common_prefix([[1, 2], [1, 2, 3]]) == 1          # the shorter row keeps its last token
    assert S.common_prefix([[5, 1], [6, 1]]) == 0


@pytest.fixture(scope="module")
def tiny():
    torch = pytest.importorskip("torch")
    from transformers import Qwen3Config, Qwen3ForCausalLM
    from types import SimpleNamespace
    torch.manual_seed(3)
    model = Qwen3ForCausalLM(Qwen3Config(vocab_size=97, hidden_size=64, intermediate_size=96, num_hidden_layers=3, num_attention_heads=4,
                                         num_key_value_heads=2, head_dim=16, max_position_embeddings=512, attn_implementation="sdpa")).eval()
    backend = SimpleNamespace(torch=torch, model=model, tok=SimpleNamespace(pad_token_id=0), w=model.lm_head.weight[[5, 6]].detach().float())
    backend._ids = lambda t: [1 + ord(c) % 95 for c in t]
    return backend


@pytest.mark.parametrize("groups,share", [(1, True), (3, True), (5, True), (4, False)])
def test_packed_scores_are_the_one_at_a_time_scores(tiny, groups, share):
    rng = random.Random(11)
    texts = ["Instruct: judge. Query: rent? Document: " + "".join(rng.choice("abcdefgh ") for _ in range(rng.randint(3, 120))) for _ in range(17)]
    alone = [S.score_packed(tiny, [t], 1)[0] for t in texts]
    got = S.score_packed(tiny, texts, groups, share=share)
    assert max(abs(a - b) for a, b in zip(alone, got)) < 1e-4
    assert max(alone) - min(alone) > 1e-2                       # the scores differ, so the comparison can fail


def test_the_service_packs_only_when_told_to_and_says_so(tiny, monkeypatch):
    rng = random.Random(4)
    texts = ["Instruct: judge. Query: bail? Document: " + "".join(rng.choice("abcdefgh ") for _ in range(rng.randint(3, 90))) for _ in range(13)]
    rr = S.RerankerBackend.__new__(S.RerankerBackend)
    rr.__dict__.update(tiny.__dict__, stream=None, tokens_per_batch=600, groups=0, cfg={}, precision="nf4")
    rr._ids = tiny._ids
    calls = []
    monkeypatch.setattr(S, "score_packed", lambda *a, _f=S.score_packed, **kw: calls.append(kw) or _f(*a, **kw))
    before = rr.score(texts)
    assert not calls and rr.info()["packing"] == "by-length"
    rr.groups = 5
    after = rr.score(texts)
    assert calls == [{"cap": 600}] and rr.info()["packing"] == "runs-5+shared-opening"
    assert max(abs(a - b) for a, b in zip(before, after)) < 1e-4
    assert RP.way(rr, "served")(texts) == before and RP.way(rr, "packed5")(texts) == after


def test_the_job_is_a_copy_and_the_live_launcher_is_untouched(tmp_path):
    prompts = tmp_path / "p.json"
    prompts.write_text(json.dumps([{"run": "r", "messages": [], "schema": {}, "recorded": ""}]), encoding="utf-8")
    if not (TB.BUNDLES / "reranker-gpu-nf4" / "reranker.json").exists():
        pytest.skip("the model bundles are not on this machine")
    sys.path[:0] = [str(TB.LIVE)]
    import launch_live_qwen4 as live
    before = live.JOB, live.TECH_NAMES, live.BENCH_ONLY
    source = TB.job(str(prompts), [{"id": 0, "q": "q", "texts": ["a", "b"]}])
    compile(source, "job", "exec")
    assert (live.JOB, live.TECH_NAMES, live.BENCH_ONLY) == before
    assert "-ot per_layer_token_embd=CPU" in live.JOB           # serving keeps its flag until the benchmark says otherwise
    done = source.index("NQ_STAGE=all_done")
    assert done < source.index("NQ_STAGE=starting_tunnel") and "sys.exit(0)" in source[done:done + 60]     # it never serves


def test_the_rerankers_half_runs_alone_and_loads_the_hub_in_its_own_process():
    if not (TB.BUNDLES / "reranker-gpu-nf4" / "reranker.json").exists():
        pytest.skip("the model bundles are not on this machine")
    source = TB.filled(TB.ALONE + TB.RERANK, [{"id": 0, "q": "q", "texts": ["a", "b"]}])
    compile(source, "job", "exec")
    assert "@BUNDLE@" not in source and "llama.cpp" not in source and "NQ_STAGE=all_done" in source
    # 31 Dec: importing it after the pinned install, in a process that had the newer one loaded, ended the session
    assert "\n        from huggingface_hub import" not in source


def test_a_changed_launcher_stops_the_benchmark():
    with pytest.raises(SystemExit):
        TB.once("abc", "x", "y")
