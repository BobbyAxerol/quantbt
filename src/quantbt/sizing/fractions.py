"""The one reading of a public `%_equity` allocation."""


def pct_equity_fraction(allocation) -> float:
    """Return the fraction of live equity: up to one is a fraction, above one is a percent."""
    value = float(allocation)
    return value / 100.0 if value > 1.0 else value
