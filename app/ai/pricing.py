def estimate_cost(
    input_tokens: int | None,
    output_tokens: int | None,
    input_price_per_million: float | None,
    output_price_per_million: float | None,
) -> float | None:
    if input_price_per_million is None or output_price_per_million is None:
        return None
    return round(
        (input_tokens or 0) * input_price_per_million / 1_000_000
        + (output_tokens or 0) * output_price_per_million / 1_000_000,
        8,
    )
