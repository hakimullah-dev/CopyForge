import pytest

from app.core.cost import estimate_cost


def test_gpt4o_cost():
    # 1 000 input @ $2.50/M + 500 output @ $10.00/M = 0.0025 + 0.005 = 0.0075
    assert estimate_cost("gpt-4o", 1_000, 500) == pytest.approx(0.0075)


def test_gpt4o_mini_cost():
    # 2 000 input @ $0.15/M + 1 000 output @ $0.60/M = 0.0003 + 0.0006 = 0.0009
    assert estimate_cost("gpt-4o-mini", 2_000, 1_000) == pytest.approx(0.0009)


def test_embedding_cost_no_output():
    # 1 000 input @ $0.02/M, output tokens always 0 for embeddings = 0.00002
    assert estimate_cost("text-embedding-3-small", 1_000, 0) == pytest.approx(0.00002)


def test_zero_tokens_returns_zero():
    assert estimate_cost("gpt-4o-mini", 0, 0) == pytest.approx(0.0)


def test_unknown_model_raises():
    with pytest.raises(ValueError, match="Unknown model"):
        estimate_cost("gpt-unknown-99", 100, 100)
