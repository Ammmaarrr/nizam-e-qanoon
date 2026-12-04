from tools.kaggle.np4_grade import verdict


def v(b, n, errors=0, prompts=100):
    return verdict(prompts, errors, dict(clean=b[0], verified=b[1]), dict(clean=n[0], verified=n[1]))["adopt"]


def test_the_rule_allows_three_and_no_more():
    assert v((70, 80), (67, 77))
    assert not v((70, 80), (66, 80))
    assert not v((70, 80), (70, 76))


def test_the_tpu_rule_also_needs_twenty_answers_an_hour():
    q = dict(clean=70, verified=80)
    assert verdict(100, 0, q, q, 20.0, 20)["adopt"]
    assert not verdict(100, 0, q, q, 19.9, 20)["adopt"]
    assert not verdict(100, 0, q, q, None, 20)["adopt"]
    assert "answers_per_hour" not in verdict(100, 0, q, q)["checks"]


def test_a_missing_reply_refuses_even_a_better_arm():
    assert not v((70, 80), (90, 95), errors=1)
    assert not v((0, 0), (0, 0), prompts=0)
