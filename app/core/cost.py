# Prices in USD per 1,000,000 tokens. Update this table when OpenAI changes pricing.
_PRICE_TABLE: dict[str, dict[str, float]] = {
    "gpt-4o":                   {"input": 2.50,  "output": 10.00},
    "gpt-4o-mini":              {"input": 0.15,  "output":  0.60},
    "gpt-4-turbo":              {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo":            {"input": 0.50,  "output":  1.50},
    "text-embedding-3-small":   {"input": 0.02,  "output":  0.00},
    "text-embedding-3-large":   {"input": 0.13,  "output":  0.00},
}

_PER_MILLION = 1_000_000


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prices = _PRICE_TABLE.get(model)
    if prices is None:
        raise ValueError(f"Unknown model: {model!r}. Add it to _PRICE_TABLE in app/core/cost.py")
    input_cost = (prompt_tokens / _PER_MILLION) * prices["input"]
    output_cost = (completion_tokens / _PER_MILLION) * prices["output"]
    return round(input_cost + output_cost, 8)
