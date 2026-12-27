"""A passing baseline must catch each single, isolated accounting fault."""

from hashlib import sha256
from inspect import getsource

import pytest

from quantbt.alpha_portfolio import _owned_readback as allocation

from . import test_intrabar_ordered_risk as intrabar
from . import test_owner_receipt_rights as owners
from . import test_shared_reduction_authority as mandate


@pytest.mark.parametrize(
    "target,name,original,mutation,check,args",
    [
        (
            intrabar,
            "ordered_intrabar_boundary",
            "crossed = risk(current, reference)\n        if crossed is not None:",
            "crossed = risk(current, reference)\n        if crossed is not None and event is None:",
            intrabar.test_risk_stop_tp_tie_is_risk_first,
            (),
        ),
        (
            intrabar,
            "ordered_intrabar_boundary",
            "post_equity(equity, residual, -funding)",
            "post_equity(equity, residual, funding)",
            intrabar.test_close_settlement_has_explicit_applied_flag_even_zero,
            (0.1,),
        ),
        (
            allocation,
            "portions",
            "for currency, count in fees:",
            "for currency, count in ():",
            mandate.test_mandate_odd_cash_split_matches_single_physical_posting,
            (3,),
        ),
        (
            allocation,
            "validate_received_rights",
            "row.economic_at, demand, cmd.order_id",
            "row.economic_at + 1, demand, cmd.order_id",
            owners.test_dynamic_rights_at_receipt_and_amended_total,
            (1, 9, 3),
        ),
    ],
    ids=["liquidation-last", "reverse-funding", "erase-fees", "early-rights"],
)
def test_isolated_mutant(monkeypatch, target, name, original, mutation, check, args):
    check(*args)
    fn = getattr(target, name)
    source = getsource(fn)
    assert source.count(original) == 1
    altered = source.replace(original, mutation)
    scope = fn.__globals__.copy()
    exec(compile(altered, "<economic mutation>", "exec"), scope)
    with monkeypatch.context() as patch:
        patch.setattr(target, name, scope[name])
        # The baseline assertion or the missing rejection must catch the fault.
        # Unexpected runtime exceptions are test failures.
        with pytest.raises((AssertionError, pytest.fail.Exception)):
            check(*args)
    assert getattr(target, name) is fn
    print(
        name, sha256(source.encode()).hexdigest(), sha256(altered.encode()).hexdigest()
    )
