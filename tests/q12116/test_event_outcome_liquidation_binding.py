"""Pure detached liquidation-witness binding; no native account or execution."""
from copy import deepcopy

import pandas as pd
import pytest

from .test_event_outcomes import build, cold, recorded


def liquidation(cold, *, price=40., pre_equity=-132., terminated=-1140., phase="PATH", padded=False):
    result, payload = recorded(cold,
        [[0, 0, 0, 0, 0], [1, 1, 0, 0, 1], [2, 2, 0, 0, 2],
         [3, 3, 2, 0, -1], [4, 3, 3, -1, -1]],
        [[0., 1., 1., 100., 0., 1., 0., 0.],
         [1., 0., -1., 110., 10., 1., 0., 0.],
         [0., 19., 19., 100., 0., 0., 0., 0.],
         [19., 0., 0., price, 0., 0., 0., 0.],
         [0., 0., 0., 0., 0., 0., 0., -pre_equity]],
        positions=[[1.], [0.], [19.], [0.]], equity=(999., 1008., 1008., 0.),
        fees=(1., 1., 0., 0.), realized=10., adjustment=-pre_equity,
        terminated=terminated, liquidated=True, admit=False)
    closing = int(result.equity.index[3].value)
    result.metadata["chronological_liquidation_v1"] = dict(
        pre_liquidation_equity=pre_equity, maintenance_margin=3.8, reason=1,
        positions=(19.,), prices=(price,), chronology_profile="chronological-ohlc-profile-v1",
        execution_policy_fingerprint="0" * 64, timestamp_semantics="bar_close_label_with_modeled_phase",
        path="OLHC", opening_timestamp_ns=closing - 24 * 3600 * 10**9,
        close_timestamp_ns=closing, phase=phase, segment=-1 if phase == "OPEN" else 2,
        segment_fraction=0. if phase == "OPEN" else 1.)
    if padded:
        for name in ("equity", "positions", "fees", "funding", "closes"):
            values = getattr(result, name)
            tail = values.iloc[-1:].copy()
            tail.index = tail.index + (values.index[1] - values.index[0])
            setattr(result, name, pd.concat([values, tail]))
        payload["header"]["bar_count"] = 5
        payload["header"]["native_calendar_identity"] = cold.source.native_calendar_identity(
            tuple(map(int, result.equity.index.asi8)))
    return result, payload


def reconciled(cold, result, payload):
    with pytest.raises(cold.Unavailable, match="reconciled; whole closed-trade report unavailable") as caught:
        build(cold, result, payload)
    return caught.value.executed_outcome_source


@pytest.mark.parametrize("phase", ["OPEN", "PATH", "CLOSE"])
@pytest.mark.parametrize("padded", [False, True])
def test_actual_liquidation_witness_reconciles_without_an_invented_fill(cold, phase, padded):
    result, payload = liquidation(cold, phase=phase, padded=padded)
    fills = result.fills
    source = reconciled(cold, result, payload)
    assert result.fills is fills and len(fills) == source.fill_count == 3
    assert source.integer_rows()[-2:].tolist() == [[3, 3, 2, 0, -1], [4, 3, 3, -1, -1]]
    assert source.financial_rows()[-2:, 2].tolist() == [0., 0.]
    assert source.total_realized == 10. and source.total_terminated_unrealized == -1140.


@pytest.mark.parametrize("price,pre_equity,terminated", [(40., -132., -1140.), (50., 58., -950.)])
def test_actual_signed_pre_liquidation_equity_is_zeroed_once(cold, price, pre_equity, terminated):
    result, payload = liquidation(cold, price=price, pre_equity=pre_equity, terminated=terminated)
    source = reconciled(cold, result, payload)
    assert source.total_account_adjustment == -pre_equity
    assert source.total_terminated_unrealized == terminated
    assert source.initial_equity + source.total_realized - source.total_fee + terminated - pre_equity == 0.


def test_changed_termination_reference_price_is_invalid_not_unavailable(cold):
    result, payload = liquidation(cold)
    payload["financial"][-2, 3] = 41.
    with pytest.raises(cold.Invalid, match="witness reference price"):
        build(cold, result, payload)


def test_changed_witness_reference_price_is_invalid_not_unavailable(cold):
    result, payload = liquidation(cold)
    result.metadata["chronological_liquidation_v1"]["prices"] = (41.,)
    with pytest.raises(cold.Invalid, match="witness reference price"):
        build(cold, result, payload)


def test_changed_pre_liquidation_equity_is_invalid(cold):
    result, payload = liquidation(cold)
    result.metadata["chronological_liquidation_v1"]["pre_liquidation_equity"] = -131.
    with pytest.raises(cold.Invalid, match="pre-liquidation equity adjustment"):
        build(cold, result, payload)


def test_offsetting_termination_and_adjustment_corruption_cannot_hide_wrong_equity(cold):
    result, payload = liquidation(cold)
    payload["financial"][-1, 7] -= 1.
    payload["header"]["total_account_adjustment"] -= 1.
    payload["header"]["total_terminated_unrealized"] += 1.
    with pytest.raises(cold.Invalid, match="pre-liquidation equity adjustment"):
        build(cold, result, payload)


@pytest.mark.parametrize("positions", [(18.,), (0.,), (19., 1.)])
def test_liquidation_quantities_must_match_the_actual_full_witness(cold, positions):
    result, payload = liquidation(cold)
    result.metadata["chronological_liquidation_v1"]["positions"] = positions
    with pytest.raises(cold.Invalid, match="liquidation witness"):
        build(cold, result, payload)


def test_every_nonzero_witness_symbol_requires_an_actual_termination(cold):
    result, payload = recorded(cold,
        [[0, 0, 0, 0, 0], [1, 1, 2, 0, -1], [2, 1, 3, -1, -1]],
        [[0., 1., 1., 100., 0., 0., 0., 0.], [1., 0., 0., 40., 0., 0., 0., 0.],
         [0., 0., 0., 0., 0., 0., 0., -940.]],
        symbols=("ETH", "SOL"), positions=[[1., 0.], [0., 0.]], equity=(1000., 0.),
        terminated=-60., adjustment=-940., liquidated=True, admit=False)
    result.metadata["chronological_liquidation_v1"] = dict(
        pre_liquidation_equity=940., positions=(1., 1.), prices=(40., 100.),
        opening_timestamp_ns=int(result.equity.index[0].value),
        close_timestamp_ns=int(result.equity.index[1].value),
        phase="OPEN", segment=-1, segment_fraction=0.)
    with pytest.raises(cold.Invalid, match="full liquidation witness inventory population"):
        build(cold, result, payload)


@pytest.mark.parametrize("field,value", [
    ("close_timestamp_ns", 0), ("opening_timestamp_ns", 0),
    ("close_timestamp_ns", True), ("phase", "OPEN"),
    ("segment", -1), ("segment_fraction", 1.1),
])
def test_liquidation_modeled_bar_and_phase_clocks_must_match(cold, field, value):
    result, payload = liquidation(cold)
    result.metadata["chronological_liquidation_v1"][field] = value
    with pytest.raises(cold.Invalid, match="liquidation witness"):
        build(cold, result, payload)


@pytest.mark.parametrize("field", ["positions", "prices", "pre_liquidation_equity",
                                   "opening_timestamp_ns", "close_timestamp_ns", "phase"])
def test_missing_actual_liquidation_witness_fields_are_invalid(cold, field):
    result, payload = liquidation(cold)
    del result.metadata["chronological_liquidation_v1"][field]
    with pytest.raises(cold.Invalid, match="liquidation.*witness|pre-liquidation equity witness"):
        build(cold, result, payload)


def test_missing_actual_liquidation_witness_is_invalid(cold):
    result, payload = liquidation(cold)
    del result.metadata["chronological_liquidation_v1"]
    with pytest.raises(cold.Invalid, match="actual liquidation witness required"):
        build(cold, result, payload)


@pytest.mark.parametrize("field,value", [("pre_liquidation_equity", float("nan")),
    ("pre_liquidation_equity", True), ("positions", (float("inf"),)),
    ("prices", (float("nan"),)), ("prices", (0.,))])
def test_nonfinite_or_untyped_liquidation_witness_is_invalid(cold, field, value):
    result, payload = liquidation(cold)
    result.metadata["chronological_liquidation_v1"][field] = value
    with pytest.raises(cold.Invalid, match="liquidation.*witness|pre-liquidation equity witness"):
        build(cold, result, payload)


def test_witness_does_not_turn_a_non_fill_termination_into_a_trade(cold):
    result, payload = liquidation(cold)
    payload["financial"][-2, 2] = -19.
    with pytest.raises(cold.Invalid, match="termination cannot invent trade economics"):
        build(cold, result, payload)


def test_retained_source_rechecks_the_current_actual_liquidation_witness(cold):
    result, payload = liquidation(cold)
    source = reconciled(cold, result, payload)
    result.metadata["executed_outcome_source_v1"] = source
    result.metadata["chronological_liquidation_v1"] = deepcopy(result.metadata["chronological_liquidation_v1"])
    result.metadata["chronological_liquidation_v1"]["prices"] = (41.,)
    with pytest.raises(cold.Invalid, match="witness reference price"):
        cold.reducer.produce_event_outcomes(result, source)
