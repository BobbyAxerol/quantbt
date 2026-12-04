"""Qualified portfolio unit identifier, without importing a JIT producer."""

UNIT = "numba_portfolio_opening_exclusive_calendar_steps_v1"


def validate_scoring_unit(unit):
    if unit is not None and (type(unit) is not str or unit != UNIT):
        raise ValueError("exact supported portfolio scoring unit required")
