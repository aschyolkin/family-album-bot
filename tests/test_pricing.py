from app.ai.pricing import estimate_cost


def test_estimated_cost_is_optional() -> None:
    assert estimate_cost(100, 20, None, None) is None


def test_estimated_cost_uses_external_rates() -> None:
    assert estimate_cost(1_000_000, 500_000, 0.14, 0.28) == 0.28
