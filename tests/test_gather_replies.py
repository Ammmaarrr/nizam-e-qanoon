import json

import pytest

from tools.finetune.gather_replies import gather


def put(p, rs):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r) + "\n" for r in rs), encoding="utf-8")


def setup(tmp, packet_for=("q1", "q2"), replies=None):
    ex = tmp / "full1"
    put(ex / "chunk-00" / "prompts.jsonl", [dict(qid="q1", request_id="q1", messages=["new1"], k=2),
                                            dict(qid="q2", request_id="q2", messages=["new2"], k=2)])
    (ex / "manifest.json").write_text(json.dumps(dict(by={"v1gpu:easy": 2, "garbled:v1gpu": 1, "heldout:easy": 1,
                                                          "over-cap:H1": 1, "lw1gpu:easy": 0})))
    put(tmp / "lw1gpu" / "prompts.jsonl", [dict(qid="other", packet={})])
    put(ex / "replies" / "chunk-00.jsonl", replies if replies is not None else
        [dict(qid="q1", k=0, text="a"), dict(qid="q1", k=1, text="b")])
    put(tmp / "v1gpu" / "prompts.jsonl", [dict(qid=q, messages=["old"], packet={"items": [], "q": q}) for q in packet_for])
    put(tmp / "v1gpu" / "questions.jsonl", [dict(qid="q1", form="open"), dict(qid="q2", form="closed")])
    return ex


def test_the_example_keeps_the_prompt_that_was_answered_and_the_source_packet(tmp_path):
    r = gather(tmp_path / "out", setup(tmp_path), tmp_path, ["00"])
    ps = [json.loads(x) for x in open(tmp_path / "out" / "prompts.jsonl")]
    assert ps[0]["messages"] == ["new1"] and ps[0]["packet"]["q"] == "q1"
    assert r == dict(chunks=["00"], prompts=2, candidates=2, sources=["v1gpu"], prompts_without_reply=1)


def test_a_prompt_without_its_packet_is_refused(tmp_path):
    with pytest.raises(SystemExit):
        gather(tmp_path / "out", setup(tmp_path, packet_for=("q1",)), tmp_path, ["00"])


def test_a_reply_to_a_prompt_not_in_the_chunk_is_refused(tmp_path):
    with pytest.raises(SystemExit):
        gather(tmp_path / "out", setup(tmp_path, replies=[dict(qid="zz", k=0, text="a")]), tmp_path, ["00"])


def test_a_qid_in_two_source_sets_is_refused(tmp_path):
    ex = setup(tmp_path)
    put(tmp_path / "lw1gpu" / "prompts.jsonl", [dict(qid="q1", packet={})])
    with pytest.raises(SystemExit):
        gather(tmp_path / "out", ex, tmp_path, ["00"])


def test_a_set_missing_from_the_sets_directory_is_refused(tmp_path):
    ex = setup(tmp_path)
    with pytest.raises(SystemExit):
        gather(tmp_path / "out", ex, tmp_path / "elsewhere", ["00"])


def test_a_chunk_not_fetched_is_refused(tmp_path):
    with pytest.raises(SystemExit):
        gather(tmp_path / "out", setup(tmp_path), tmp_path, ["00", "01"])
