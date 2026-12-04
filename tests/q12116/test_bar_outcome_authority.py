"""Literal committed observations and rational cash oracles; zero accounts."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction
import json
import pickle
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1
from quantbt.core.bar_outcome_source import bind_bar_outcome_source
from quantbt.core.executed_outcomes import OutcomeInvalid, produce_completed_outcomes
from quantbt.core.orders import Fill
from quantbt.core.schema import OrderSide
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics


def fixture(case="partial"):
    rows = [(0, "fill", 0, 0., 2., 2., 100., 0., .2, 0., 0., 0, "entry"),
            (1, "fill", 0, 2., 1., -1., 110., 10., .11, 0., 0., 1, "partial"),
            (2, "fill", 0, 1., 0., -1., 90., -10., .09, 0., 0., 2, "exit")]
    equity, positions, fees, funding, closes = [999.8, 1019.69, 999.6], [2., 1., 0.], [.2, .11, .09], [0.]*3, [100., 110., 90.]
    terminal_unrealized, liquidated = 0., False
    if case == "reversal":
        rows = [(0, "fill", 0, 0., 1., 1., 100., 0., .1, 0., 0., 0, "entry"),
                (0, "fill", 0, 1., 2., 1., 110., 0., .11, 0., 0., 1, "scale"),
                (1, "fill", 0, 2., -1., -3., 120., 30., .36, 0., 0., 2, "reverse"),
                (2, "fill", 0, -1., 0., 1., 110., 10., .11, 0., 0., 3, "exit")]
        equity, positions, fees, closes = [1009.79, 1029.43, 1039.32], [2., -1., 0.], [.21, .36, .11], [110., 120., 110.]
    elif case in ("funding", "credit"):
        cost = 2. if case == "funding" else -2.
        rows = [rows[0], rows[1], (1, "funding", 0, 1., 1., 0., 0., 0., 0., cost, 0., -1, ""), rows[2]]
        funding = [0., cost, 0.]
        equity = [999.8, 1019.69-cost, 999.6-cost]
    elif case == "empty":
        rows, equity, positions, fees, closes = [], [1000.]*3, [0.]*3, [0.]*3, [100.]*3
    elif case == "open":
        rows = [rows[0]]
        equity, positions, fees, closes = [999.8, 1019.8, 1039.8], [2.]*3, [.2, 0., 0.], [100., 110., 120.]
        terminal_unrealized = 40.
    elif case in ("liquidation", "termination"):
        rows = [(0, "fill", 0, 0., 19., 19., 100., 0., 0., 0., 0., 0, "entry")]
        if case == "liquidation":
            rows += [(1, "fill", 0, 19., 0., -19., 40., -1140., 0., 0., 0., 1, "liquidation")]
        else:
            rows += [(1, "termination", 0, 19., 0., 0., 40., 0., 0., 0., 0., -1, "non_fill_liquidation")]
        rows += [(1, "adjustment", -1, 0., 0., 0., 0., 0., 0., 0., 140., -1, "liquidation_writeoff")]
        equity, positions, fees, closes = [1000., 0., 0.], [19., 0., 0.], [0.]*3, [100., 40., 40.]
        liquidated = True
    index = pd.date_range("2022-01-01", periods=3, freq="D", tz="UTC")
    fills = tuple(Fill(timestamp=index[row[0]], symbol="SYNTH", side=OrderSide.BUY if row[5] > 0 else OrderSide.SELL,
        qty=abs(row[5]), price=row[6], fee=row[8], order_id=str(row[11])) for row in rows if row[1] == "fill")
    result = NS(equity=pd.Series(equity, index=index), positions=pd.DataFrame({"Position_SYNTH": positions}, index=index),
        closes=pd.DataFrame({"Close_SYNTH": closes}, index=index), fees=pd.Series(fees, index=index),
        funding=pd.Series(funding, index=index), fills=fills, initial_capital=1000., liquidated=liquidated,
        symbols=["SYNTH"], metadata=dict(backend="native_event", report_level="audit", native_event_backend_resolved="python",
            execution_contract_id="event_lifecycle_v4_chronological", native_account_currency="USD"))
    journal = NS(rows=tuple(rows), fill_count=len(fills), dropped_rows=0, multipliers=(1.,),
        unrealized=lambda _: (terminal_unrealized,))
    source = bind_bar_outcome_source(result, journal=journal, family="event", backend="python", currency="USD", policy={"path": "OLHC"})
    return result, source


def metric(result, name):
    group = completed_outcome_metrics(result)
    assert group["status"] == "available", group
    return next(row["value"] for row in group["metrics"] if row["metric_id"] == "reporting.closed_trade." + name)


@pytest.mark.parametrize("case,count,wins,net", [("partial", 1, 0, -.4), ("reversal", 2, 2, 39.32),
    ("funding", 1, 0, -2.4), ("credit", 1, 1, 1.6), ("empty", 0, 0, 0.), ("open", 0, 0, 0.), ("liquidation", 1, 0, -1140.)])
def test_literal_completed_population_and_account_identity(case, count, wins, net):
    result, _ = fixture(case)
    assert metric(result, "closed_count") == count
    assert metric(result, "win_count") == wins
    assert metric(result, "net_pnl") == pytest.approx(net, abs=1e-10)
    assert metric(result, "win_rate") == (wins/count if count else None)
    json.dumps(completed_outcome_metrics(result), allow_nan=False)


def test_reversal_allocates_one_actual_fee_across_two_episode_lifetimes():
    result, _ = fixture("reversal")
    rows = produce_completed_outcomes(result).ledger.records
    assert [row.net_pnl for row in rows] == pytest.approx([29.55, 9.77])
    assert sum(row.allocated_fee for row in rows) == pytest.approx(.68)


def test_open_realized_cost_is_separate_from_mtm_and_closed_denominator():
    result, _ = fixture("open")
    row, = produce_completed_outcomes(result).ledger.records
    assert row.closed_at_ns is None and row.opened_at_ns is None
    assert row.net_pnl == -.2 and row.open_unrealized_pnl == 40.
    assert metric(result, "closed_count") == 0 and metric(result, "win_rate") is None


def test_non_fill_liquidation_does_not_fabricate_a_closed_trade():
    result, _ = fixture("termination")
    group = completed_outcome_metrics(result)
    assert group["status"] == "unavailable" and "non-fill liquidation" in group["reason"]


@pytest.mark.parametrize("field", ["equity", "fees", "funding", "positions", "closes"])
def test_mutated_any_completed_financial_path_is_invalid(field):
    result, _ = fixture()
    path = getattr(result, field)
    if isinstance(path, pd.DataFrame):
        path.iloc[1, 0] += .1
    else:
        path.iloc[1] += .1
    assert completed_outcome_metrics(result)["status"] == "invalid"


@pytest.mark.parametrize("key,value", [("backend", "rust_intrabar"), ("report_level", "score"),
    ("native_event_backend_resolved", "rust"), ("execution_contract_id", "event_lifecycle_v3_next_open")])
def test_backend_and_contract_cannot_borrow_another_owners_witness(key, value):
    result, _ = fixture()
    result.metadata[key] = value
    assert completed_outcome_metrics(result)["status"] == "invalid"


def test_calendar_slice_is_unavailable_instead_of_full_lifetime_metric_transplant():
    result, _ = fixture()
    result.equity = result.equity.iloc[1:]
    assert completed_outcome_metrics(result)["status"] == "unavailable"


@pytest.mark.parametrize("column,delta", [(3, 1.), (4, 1.), (5, .1), (6, 1.), (7, 1.), (8, .1), (9, 1.), (10, 1.), (11, 1)])
def test_changed_observed_fact_cannot_pass_per_fill_and_per_bar_reconciliation(column, delta):
    result, source = fixture()
    rows = [list(row) for row in source.rows]
    rows[1][column] += delta
    result.metadata["executed_outcome_source_v1"] = replace(source, rows=tuple(map(tuple, rows)))
    assert completed_outcome_metrics(result)["status"] == "invalid"


def test_immutable_pickle_source_and_independent_result_copy():
    result, source = fixture()
    copied = pickle.loads(pickle.dumps(source))
    assert copied == source and copied.result_identity == source.result_identity
    with pytest.raises(FrozenInstanceError):
        copied.fill_count = 99
    copied_result = deepcopy(result)
    copied_result.metadata["bar_outcome_policy_v1"]["path"] = "OHLC"
    assert completed_outcome_metrics(copied_result)["status"] == "invalid"
    assert metric(result, "closed_count") == 1


@pytest.mark.parametrize("seed", range(20))
def test_weighted_basis_gross_equals_independent_rational_cash_for_flat_roundtrips(seed):
    rng = np.random.default_rng(seed)
    journal = BarOutcomeJournalV1(("SYNTH",), (3.,))
    quantity, cash = 0, Fraction(0)
    for bar in range(20):
        delta = int(rng.choice([-5, -3, -1, 1, 3, 5])) if bar < 19 else -quantity
        if not delta:
            continue
        price = int(rng.integers(80, 121))
        fee = Fraction(abs(delta), 100)
        cash -= delta * price * 3 + fee
        journal.fill(bar=bar, symbol=0, before=float(quantity), quantity=float(delta), price=float(price), fee=float(fee))
        quantity += delta
    assert quantity == 0
    assert sum(row[7]-row[8] for row in journal.rows) == pytest.approx(float(cash), abs=1e-9)
    assert journal.positions == [0.] and journal.basis == [0.]


def test_truncated_capture_is_unavailable_and_retains_real_counts():
    result, source = fixture()
    result.metadata["executed_outcome_source_v1"] = replace(source, rows=source.rows[:1], dropped_rows=2)
    group = completed_outcome_metrics(result)
    assert group["status"] == "unavailable" and "truncated" in group["reason"]


def test_engine_observer_rejects_wrong_actual_before_quantity():
    journal = BarOutcomeJournalV1(("SYNTH",), (1.,))
    with pytest.raises(OutcomeInvalid, match="inventory"):
        journal.fill(bar=0, symbol=0, before=1., quantity=1., price=100., fee=0.)


@pytest.mark.parametrize("scalar", [np.float64, np.float32, np.int64])
def test_raw_engine_numpy_scalars_normalize_at_the_observer_boundary(scalar):
    journal = BarOutcomeJournalV1(("SYNTH",), (1.,))
    journal.fill(bar=0, symbol=0, before=scalar(0), quantity=scalar(2), price=scalar(100), fee=scalar(0))
    assert type(journal.positions[0]) is float and type(journal.basis[0]) is float
    assert type(journal.unrealized([scalar(110)])[0]) is float
    assert journal.unrealized([scalar(110)]) == (20.,)


@pytest.mark.parametrize("value", [True, float('nan'), float('inf'), '2'])
def test_observer_does_not_coerce_invalid_fill_quantities(value):
    journal = BarOutcomeJournalV1(("SYNTH",), (1.,))
    with pytest.raises(OutcomeInvalid, match="finite real"):
        journal.fill(bar=0, symbol=0, before=0., quantity=value, price=100., fee=0.)
