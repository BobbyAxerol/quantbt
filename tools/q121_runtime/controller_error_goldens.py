"""Authored incomplete checkpoints, never native outcomes or money oracles."""
from copy import deepcopy

import numpy as np

from .controller_output_golden import result


def partial():
    value = deepcopy(result().native)
    value.status, value.lifecycle_status = "INCOMPLETE", "CARRY_INCOMPLETE"
    value.nav = value.collateral_adjusted_value = value.duplicate_operations = None
    value.valuation_issues, value.risk_discrepancies = [], []
    for name, dtype in (("account_ids", "<u4"), ("account_nav", "<f8"), ("account_nav_valid", "|b1")):
        setattr(value, name, np.empty(0, dtype=dtype))
    value.risk_summary = lambda:None
    value.carry_outstanding = ["order output unavailable: Capacity", "liquidity table unavailable: Overflow"]
    return value


def failure(*, with_partial):
    error = ValueError("Capacity; failed_operation=None")
    if with_partial:
        error.quantbt_financial_partial = partial()
        error.failed_operation = error.uncertain_operation = None
    return error
