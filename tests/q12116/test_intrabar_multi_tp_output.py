"""Cold projection and preflight controls; no native financial execution."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_intrabar_multi_tp import (
    add_multi_tp_fill_columns, multi_tp_detail_limit, multi_tp_output_metadata,
    multi_tp_request_kwargs, retained_intrabar_output,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.execution_contract import EntryMarginPolicy, ExecutionContract, IntrabarSameBarPolicy


def intent(width=4):
    target = MultiTpTargetV1(LevelSpecV1("distance_ticks", 10),
        QuantitySpecV1("share", 1, width + 1), RoundingMode.EXACT)
    return SimpleNamespace(multi_tp=IntrabarMultiTpPlanV1.for_bars((target,) * width, 3))


def payload():
    return dict(multi_tp_policy_id="intrabar_multi_tp_v1", multi_tp_liquidation=None,
        fill_bar=np.array([1, 2]), fill_campaign_id=np.array([1, 1], dtype=np.uint64),
        fill_target_index=np.array([-1, 0], dtype=np.int16),
        multi_tp_terminal=dict(active=True, initial_lots=10, remaining_lots=8, runner_initial_lots=2,
            unfilled_target_lots=np.array([0, 2, 2, 2], dtype=np.int64),
            active_target_lots=np.array([0, 2, 2, 2], dtype=np.int64),
            target_prices=np.array([110., 120., 130., 140.])))


def contract(**kwargs):
    return ExecutionContract.intrabar_bracket(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH,
        entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1, **kwargs)


def test_explicit_policy_and_lossless_transport_without_legacy_changes():
    args = multi_tp_request_kwargs(intent(), contract(), qty_step=1., tick_size=1.)
    assert args["multi_tp_targets"].shape == (3, 4, 7)
    assert multi_tp_request_kwargs(SimpleNamespace(multi_tp=None), contract(), qty_step=0, tick_size=0) == {}
    assert multi_tp_detail_limit(SimpleNamespace(multi_tp=None), 3) == 16
    assert multi_tp_detail_limit(intent(64), 3) >= 3 * 64


@pytest.mark.parametrize("step,tick", [(0, 1), (1, 0), (np.nan, 1), (1, np.inf), (True, 1)])
def test_invalid_grid_is_rejected_before_execution(step, tick):
    with pytest.raises(ValueError, match="positive finite"):
        multi_tp_request_kwargs(intent(), contract(), qty_step=step, tick_size=tick)


def test_implicit_margin_and_ambiguous_path_reject():
    with pytest.raises(ValueError, match="explicit post_entry"):
        multi_tp_request_kwargs(intent(), ExecutionContract.intrabar_bracket(), qty_step=1, tick_size=1)
    other = ExecutionContract.intrabar_bracket(entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1)
    with pytest.raises(ValueError, match="explicit modeled"):
        multi_tp_request_kwargs(intent(), other, qty_step=1, tick_size=1)


def test_native_metadata_and_fill_ids_are_not_lost():
    raw = payload()
    meta = multi_tp_output_metadata(intent(), raw)
    assert meta["multi_tp_terminal"]["remaining_lots"] == 8
    assert meta["multi_tp_target_count"] == 4
    with pytest.raises(ValueError):
        meta["multi_tp_terminal"]["target_prices"].setflags(write=True)
    frame = add_multi_tp_fill_columns(pd.DataFrame(dict(qty=[10, 2])), raw)
    assert frame["campaign_id"].tolist() == [1, 1]
    assert frame["target_index"].tolist() == [-1, 0]
    assert frame["campaign_id"].dtype == np.uint64


@pytest.mark.parametrize("field,value", [("multi_tp_policy_id", "other"),
    ("fill_campaign_id", np.array([1., 1.])), ("fill_target_index", np.array([-1, 4], dtype=np.int16))])
def test_wrong_native_provenance_keeps_complete_output_on_failure(field, value):
    raw = payload()
    raw[field] = value
    with pytest.raises(RuntimeError) as caught:
        with retained_intrabar_output(raw):
            multi_tp_output_metadata(intent(), raw)
    assert caught.value.quantbt_execution_complete
    assert caught.value.quantbt_native_intrabar_output is raw


def test_empty_campaign_and_disabled_output_remain_distinct():
    raw = payload()
    raw["multi_tp_terminal"] = None
    assert multi_tp_output_metadata(intent(), raw)["multi_tp_terminal"] is None
    assert multi_tp_output_metadata(SimpleNamespace(multi_tp=None), {}) == {}
    with pytest.raises(RuntimeError, match="unrequested"):
        multi_tp_output_metadata(SimpleNamespace(multi_tp=None), raw)


@pytest.mark.parametrize("field,value", [("remaining_lots", True), ("remaining_lots", -1),
    ("target_prices", np.zeros(4)), ("active_target_lots", np.zeros(4))])
def test_invalid_native_terminal_facts_reject(field, value):
    raw = payload()
    raw["multi_tp_terminal"][field] = value
    with pytest.raises(RuntimeError):
        multi_tp_output_metadata(intent(), raw)
