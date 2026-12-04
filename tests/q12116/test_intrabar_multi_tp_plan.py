"""Exact immutable intent tests; no matching or account execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import pickle

import numpy as np
import pytest

from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import ContractError, RoundingMode


def target(level=None, quantity=None, rounding=RoundingMode.EXACT):
    return MultiTpTargetV1(level or LevelSpecV1("distance_ticks", 10),
        quantity or QuantitySpecV1("share", 1, 5), rounding)


def test_transport_uses_exact_counts_and_closed_enum_order():
    targets = tuple(target(rounding=mode) for mode in RoundingMode)
    plan = IntrabarMultiTpPlanV1.for_bars(targets, 3)
    native = plan.as_native()
    assert (plan.bars, plan.target_count) == (3, 5)
    assert native.shape == (3, 5, 7) and native.dtype == np.int64
    np.testing.assert_array_equal(native[0, :, 6], np.arange(5))
    np.testing.assert_array_equal(native[0, 0], [1, 10, 1, 1, 1, 5, 0])
    with pytest.raises(ValueError):
        native.setflags(write=True)
    with pytest.raises(ValueError):
        native[0, 0, 1] = 99


def test_fixed_lots_are_not_allocated_against_hypothetical_entry():
    plan = IntrabarMultiTpPlanV1.for_bars((target(quantity=QuantitySpecV1("fixed_lots", 100)),), 2)
    assert plan.as_native()[0, 0, 4] == 100


def test_share_totals_are_checked_before_floor_rounding():
    with pytest.raises(ContractError, match="TARGET_OVERSUBSCRIPTION"):
        IntrabarMultiTpPlanV1.for_bars((target(quantity=QuantitySpecV1("share", 3, 4)),) * 2, 1)


@pytest.mark.parametrize("rows", [(), [], ((target(),), (target(), target())),
    ((target(),) * 65,), ([],), ((object(),),)])
def test_invalid_rows_reject(rows):
    with pytest.raises((TypeError, ValueError)):
        IntrabarMultiTpPlanV1(rows)


@pytest.mark.parametrize("bars", [True, 0, -1, 1.5, "2"])
def test_invalid_bar_count_rejects(bars):
    with pytest.raises(ValueError, match="positive integer"):
        IntrabarMultiTpPlanV1.for_bars((target(),), bars)


@pytest.mark.parametrize("fields", [dict(level=1), dict(quantity=1), dict(rounding="floor")])
def test_untyped_target_rejects(fields):
    args = dict(level=LevelSpecV1("absolute_ticks", 110), quantity=QuantitySpecV1("fixed_lots", 2),
        rounding=RoundingMode.FLOOR)
    with pytest.raises(TypeError):
        MultiTpTargetV1(**(args | fields))


def test_copy_pickle_and_plan_rows_do_not_share_mutable_state():
    original = IntrabarMultiTpPlanV1.for_bars((target(),), np.int64(2))
    for plan in (deepcopy(original), pickle.loads(pickle.dumps(original))):
        assert plan == original
        with pytest.raises(FrozenInstanceError):
            plan.rows = ()
        assert not plan.as_native().flags.writeable
    with pytest.raises(TypeError, match="immutable tuple"):
        IntrabarMultiTpPlanV1.for_bars([target()], 2)
