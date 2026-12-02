"""Literal scorer contracts; synthetic evidence only, no native execution."""
from copy import copy, deepcopy
from dataclasses import replace
import math
import pickle
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.metrics.financial_wfo import (
    FinancialWfoStatus as Status, financial_wfo_request_identity, score_financial_wfo,
)

DAY = 86_400_000_000_000


def _request(days=3, **changes):
    values = dict(accounts=(0,), currencies=(FinancialCurrency("1"),), operations=(),
        as_of=days * DAY, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0),), opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        observation_plan=FinancialObservationPlan(opening_at=0,
            grid_times=tuple(DAY * n for n in range(1, days + 1))))
    values.update(changes)
    return FinancialReplayRequest(**values)


def _row(kind, at, nav, flows=0, identity=(0, 0, 0), clocks=None):
    return kind, (at, at, at, at) if clocks is None else clocks, nav, flows, identity


def _result(request, rows, flows=(), *, prices=None, complete=True, issues=None, fills=None):
    n = len(rows)
    if prices is None:
        prices = [((0, 0, 0, 0, 0, 0, 1.0),)] * n
    keys, clocks, revisions, values, offsets = [], [], [], [], [0]
    for witnesses in prices:
        for kind, key, economic, available, age, revision, value in witnesses:
            keys.append((kind, key))
            clocks.append((economic, available, age))
            revisions.append(revision)
            values.append(value)
        offsets.append(len(values))
    nav = np.asarray([r[2] for r in rows], dtype=np.float64)
    accounts = len(request.accounts)
    b = dict(clocks=np.asarray([r[1] for r in rows], dtype=np.int64).reshape(-1, 4),
        identities=np.asarray([r[4] for r in rows], dtype=np.uint64).reshape(-1, 3),
        kinds=np.asarray([r[0] for r in rows], dtype=np.uint8), nav=nav,
        valid=np.isfinite(nav), flow_counts=np.asarray([r[3] for r in rows], dtype=np.uint64),
        account_offsets=np.arange(n + 1, dtype=np.int64) * accounts,
        account_ids=np.tile(np.asarray(request.accounts, dtype=np.uint32), n),
        account_nav=np.repeat(nav / accounts, accounts),
        account_valid=np.repeat(np.isfinite(nav), accounts),
        price_offsets=np.asarray(offsets, dtype=np.int64),
        price_keys=np.asarray(keys, dtype=np.uint32).reshape(-1, 2),
        price_clocks=np.asarray(clocks, dtype=np.int64).reshape(-1, 3),
        price_revisions=np.asarray(revisions, dtype=np.uint64),
        price_values=np.asarray(values, dtype=np.float64))
    metadata = dict(financial_contract="native_currency_v1", backend="rust",
        financial_wfo_request_identity=financial_wfo_request_identity(request),
        valuation_asof_ns=request.as_of, reporting_numeraire=f"currency:{request.reporting_currency}",
        currency_units=tuple((i, c.quantum, c.rounding) for i, c in enumerate(request.currencies)),
        instrument_units=tuple((i, x.settlement, x.quantity_quantum, x.multiplier, x.product, x.price_domain)
                               for i, x in enumerate(request.instruments)))
    return SimpleNamespace(metadata=metadata,
        native=SimpleNamespace(schema_version=1, status="COMPLETE",
            capital_flows=np.asarray(flows, dtype=np.int64).reshape(-1),
            order_execution=SimpleNamespace(original_fill_count=fills)),
        observation_history=SimpleNamespace(buffers=b, header=dict(schema_version=1,
            complete=complete, issues=tuple(() for _ in rows) if issues is None else issues)))


def _daily(values=(110.0, 132.0, 132.0), *, opening=100.0, **changes):
    request = _request(len(values), **changes)
    rows = [_row(0, 0, opening)]
    rows += [_row(4, (n + 1) * DAY, value) for n, value in enumerate(values)]
    rows += [_row(5, len(values) * DAY, values[-1] if values else opening)]
    return request, _result(request, rows)


def _score(result, request):
    return score_financial_wfo(result, request, request.observation_plan.grid_times, 0)


def _capital(*, payload=(-1, 0, 0, 50), pre=110.0, post=160.0, close=176.0,
             fees=(), accounts=(0,), currencies=None, fx=None, orders=None, days=2):
    op = FinancialOperation(operation_id=10, source_event_id=110, kind="capital", payload=payload,
        economic_at=DAY // 2, available_at=DAY // 2, fees=fees)
    changes = dict(operations=(op,), accounts=accounts, order_bundle=orders)
    if orders is not None:
        changes.update(instruments=(FinancialInstrument(0, "1"),), marks=(FinancialPrice(100.0, 0, 0),))
    if currencies is not None:
        changes.update(currencies=currencies, fx=fx)
    request = _request(days, **changes)
    ident = (10, 110, 0) if orders is None else (10, 0, 0)
    rows = [_row(0, 0, 100.0), _row(2, DAY // 2, pre, 0, ident),
            _row(3, DAY // 2, post, 1, ident)]
    rows.extend(_row(4, day * DAY, close, 1) for day in range(1, days + 1))
    rows.append(_row(5, days * DAY, close, 1))
    flows = ((10, DAY // 2, *payload),)
    return request, _result(request, rows, flows)


def _orders():
    profile = OrderExecutionProfile(revision=1, maximum_orders=4, maximum_reports_per_order=4,
        maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0)
    instrument = OrderExecutionInstrument(symbol=0, definition_revision=0, kind="position",
        instrument=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=100, minimum_quote_notional_count=0)
    return OrderExecutionBundle(profile=profile, instruments=(instrument,))


def test_literal_sharpe_uses_opening_flat_days_365_and_sample_variance():
    request, result = _daily()
    score = _score(result, request)
    assert score.status is Status.VALID
    np.testing.assert_allclose(score.returns, (0.1, 0.2, 0.0), atol=1e-15)
    assert score.sample_count == 3
    assert score.opening_nav == 100.0
    assert score.raw_sharpe == pytest.approx(math.sqrt(365))
    assert score.mean_return == pytest.approx(0.1)
    assert score.total_return == pytest.approx(0.32)
    assert score.max_drawdown == 0.0
    assert score.metric_identity == "quantbt.financial_wfo.daily_nav.v1"
    assert score.schema_version == 1


def test_literal_loss_and_drawdown_are_not_hidden_by_positive_sharpe():
    request, result = _daily((110.0, 99.0, 99.0))
    score = _score(result, request)
    np.testing.assert_allclose(score.returns, (0.1, -0.1, 0.0), atol=1e-15)
    assert score.raw_sharpe == pytest.approx(0.0, abs=1e-13)
    assert score.total_return == pytest.approx(-0.01)
    assert score.max_drawdown == pytest.approx(0.1)


@pytest.mark.parametrize(
    "clocks, valid",
    [
        ((20, 10, 20, 30), True),
        ((19, 10, 20, 30), False),
        ((20, 10, 20, 19), False),
    ],
    ids=["exchange_before_client_receipt", "sample_before_availability", "receipt_before_availability"],
)
def test_exchange_observation_uses_availability_clock(clocks, valid):
    request = _request(2)
    rows = [
        _row(0, 0, 100.0),
        _row(1, clocks[0], 99.0, identity=(1, 71, 1), clocks=clocks),
        _row(4, DAY, 110.0),
        _row(4, 2 * DAY, 105.0),
        _row(5, 2 * DAY, 105.0),
    ]
    result = _result(request, rows)
    if not valid:
        with pytest.raises(ContractError, match="invalid sampled/economic/available/received ordering") as error:
            _score(result, request)
        assert error.value.code == "FINANCIAL_WFO_EVIDENCE_INVALID"
        assert error.value.field == "clocks"
        return
    score = _score(result, request)
    assert score.status is Status.VALID
    assert (score.physical_times_ns[1], score.physical_nav[1]) == (20, 99.0)
    np.testing.assert_array_equal(result.observation_history.buffers["clocks"][1], clocks)


@pytest.mark.parametrize("values,status", [((90.0,), Status.INSUFFICIENT),
    ((100.0, 100.0), Status.ZERO_VARIANCE), ((), Status.INSUFFICIENT)])
def test_short_and_flat_panels_are_typed_not_zero_sharpe(values, status):
    request, result = _daily(values)
    score = _score(result, request)
    assert score.status is status
    assert score.raw_sharpe is None
    if values == (90.0,):
        assert score.returns[0] == pytest.approx(-0.1)


@pytest.mark.parametrize("payload,pre,post,close,accounts", [
    ((-1, 0, 0, 50), 110.0, 160.0, 176.0, (0,)),
    ((0, -1, 0, 55), 110.0, 55.0, 60.5, (0,)),
    ((0, 1, 0, 50), 110.0, 110.0, 121.0, (0, 1)),
])
def test_literal_exact_deposit_withdrawal_and_full_scope_transfer(payload, pre, post, close, accounts):
    request, result = _capital(payload=payload, pre=pre, post=post, close=close, accounts=accounts)
    score = _score(result, request)
    assert score.status is Status.VALID
    np.testing.assert_allclose(score.unit_nav, (121.0, 121.0), atol=1e-12)
    np.testing.assert_allclose(score.returns, (0.21, 0.0), atol=1e-15)
    assert score.raw_sharpe == pytest.approx(math.sqrt(365 / 2))
    assert score.total_return == pytest.approx(0.21)
    np.testing.assert_equal(score.physical_nav, result.observation_history.buffers["nav"])
    assert score.nav[0] == close


@pytest.mark.parametrize(("days", "close"), [(1, 0.), (2, 0.), (2, -7.)],
                         ids=["only-sample", "later-zero", "later-deficit"])
def test_full_redemption_censors_the_declared_scope(days, close):
    request, result = _capital(payload=(0, -1, 0, 110), post=0., close=close, days=days)
    score = _score(result, request)

    assert score.status is Status.CENSORED
    assert score.reason == "FULL_REDEMPTION_SCOPE_END_REQUIRED"
    assert score.bankruptcy_at_ns is None
    assert score.sample_status == (Status.CENSORED,) * days
    assert score.sample_reasons == (score.reason,) * days
    assert score.returns[0] == pytest.approx(.1)
    assert score.unit_nav[0] == 110.
    assert np.isnan(score.returns[1:]).all()
    assert score.nav[-1] == close
    np.testing.assert_array_equal(score.physical_nav[:3], (100., 110., 0.))
    assert score.reporting is None and score.raw_sharpe is None


def test_overdrawn_capital_withdrawal_has_an_invalid_scope():
    request, result = _capital(payload=(0, -1, 0, 111), post=-1., close=-7.)
    score = _score(result, request)

    assert score.status is Status.INVALID
    assert score.reason == "INVALID_REDEMPTION_CAPITAL"
    assert score.bankruptcy_at_ns is None
    assert score.sample_status == (Status.INVALID, Status.CENSORED)
    assert score.sample_reasons == (score.reason, score.reason)
    assert score.returns[0] == pytest.approx(.1) and np.isnan(score.returns[1])
    assert score.physical_nav[2] == -1. and score.nav[-1] == -7.
    assert score.reporting is None and score.raw_sharpe is None


def test_fee_deficit_at_full_redemption_keeps_bankruptcy():
    request, result = _capital(payload=(0, -1, 0, 110), post=-1., close=-1., fees=((0, 1, 7),))
    score = _score(result, request)

    assert score.status is Status.BANKRUPT
    assert score.bankruptcy_at_ns == DAY // 2
    assert score.sample_status == (Status.BANKRUPT, Status.CENSORED)
    assert score.physical_nav[2] == -1. and np.isnan(score.returns[1])


def test_ordered_same_time_capital_changes_are_not_net_aggregated():
    at = DAY // 2
    operations = (FinancialOperation(10, 110, "capital", (-1, 0, 0, 50), at, at),
        FinancialOperation(11, 111, "capital", (0, -1, 0, 20), at, at))
    request = _request(2, operations=operations)
    rows = [_row(0, 0, 100.0), _row(2, at, 100.0, 0, (10, 110, 0)),
        _row(3, at, 150.0, 1, (10, 110, 0)), _row(2, at, 150.0, 1, (11, 111, 0)),
        _row(3, at, 130.0, 2, (11, 111, 0)), _row(4, DAY, 143.0, 2),
        _row(4, 2 * DAY, 143.0, 2), _row(5, 2 * DAY, 143.0, 2)]
    result = _result(request, rows, ((10, at, -1, 0, 0, 50), (11, at, 0, -1, 0, 20)))
    score = _score(result, request)
    np.testing.assert_allclose(score.returns, (0.1, 0.0), atol=1e-15)
    np.testing.assert_allclose(score.unit_nav, (110.0, 110.0), atol=1e-12)


@pytest.mark.parametrize("fee", [(0, 10, 7), (0, -10, 7), (1, 10, 7)])
def test_attached_flow_fee_and_rebate_use_post_capital_units(fee):
    currencies = (FinancialCurrency("1"), FinancialCurrency("0.01"))
    cost = fee[1] * (1.0 if fee[0] == 0 else 0.02)
    post, close = 160.0-cost, (160.0-cost)*1.1
    request, result = _capital(fees=(fee,), post=post, close=close,
        currencies=currencies, fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(2.0, 0, 0)))
    b = result.observation_history.buffers
    n = len(b["nav"])
    for name in ("price_keys", "price_clocks", "price_revisions", "price_values"):
        b[name] = np.repeat(b[name], 2, axis=0)
    b["price_offsets"] = np.arange(n+1, dtype=np.int64)*2
    b["price_keys"][1::2, 1] = 1
    b["price_values"][1::2] = 2.0
    score = _score(result, request)
    assert score.status is Status.VALID
    np.testing.assert_allclose(score.returns, (close*110/160/100-1, 0.), atol=2e-15)
    np.testing.assert_equal(score.physical_nav, (100.0, 110.0, post, close, close, close))


def test_attached_fee_does_not_waive_unexplained_post_flow_loss():
    request, result = _capital(fees=((0, 1, 7),), post=150.0)
    score = _score(result, request)
    assert score.status is Status.INVALID and score.reason == "FLOW_FEE_RECONCILIATION_FAILED"
    assert score.raw_sharpe is None


def test_zero_fee_in_other_currency_does_not_block_capital():
    request, result = _capital(fees=((1, 0, 7),),
        currencies=(FinancialCurrency("1"), FinancialCurrency("0.01")),
        fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(2.0, 0, 0)))
    assert _score(result, request).status is Status.VALID


def test_unexplained_capital_cost_is_not_waived_as_investment_event():
    request, result = _capital(post=150.0, close=165.0)
    score = _score(result, request)
    assert score.status is Status.INVALID
    assert score.sample_reasons[0] == "FLOW_VALUATION_RECONCILIATION_FAILED"
    assert score.sample_status[1] is Status.CENSORED
    assert np.isnan(score.returns).all()


def test_native_currency_counts_use_exact_quantum_and_boundary_fx():
    currencies = (FinancialCurrency("1"), FinancialCurrency("0.01"))
    request, result = _capital(payload=(-1, 0, 1, 5000), pre=100.0, post=200.0, close=220.0,
        currencies=currencies, fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(2.0, 0, 0)))
    b = result.observation_history.buffers
    b["price_keys"][:, 1] = 1
    b["price_values"][:] = 2.0
    score = _score(result, request)
    np.testing.assert_allclose(score.returns, (0.1, 0.0), atol=1e-15)
    np.testing.assert_allclose(score.unit_nav, (110.0, 110.0), atol=1e-12)


@pytest.mark.parametrize("change", ["missing", "stale", "future", "changed_revision"])
def test_boundary_fx_witness_missing_or_causally_ineligible_cannot_score(change):
    request, result = _capital(payload=(-1, 0, 1, 50),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(1.0, 0, 0)))
    b = result.observation_history.buffers
    b["price_keys"][:, 1] = 1
    if change == "missing":
        b["price_keys"][:, 1] = 0
    elif change == "stale":
        b["price_clocks"][:, 2] = 1
    elif change == "future":
        b["price_clocks"][:, :2] = DAY
    else:
        b["price_revisions"][2] = 1
        with pytest.raises(ContractError):
            _score(result, request)
        return
    score = _score(result, request)
    assert score.status is Status.INVALID
    assert "FLOW_FX_WITNESS" in score.reason
    assert np.isnan(score.returns).all()


@pytest.mark.parametrize("name", ["identities", "clocks", "flow_counts", "capital_scope",
    "capital_currency", "capital_count", "capital_economic", "capital_duplicate", "capital_dtype"])
def test_malformed_native_flow_binding_rejects(name):
    request, result = _capital()
    b = result.observation_history.buffers
    if name == "identities":
        b[name][1:3, 1] = 111
    elif name == "clocks":
        b[name][1:3] += 1
    elif name == "flow_counts":
        b[name][2] = 0
    elif name == "capital_duplicate":
        result.native.capital_flows = np.tile(result.native.capital_flows, 2)
    elif name == "capital_dtype":
        result.native.capital_flows = result.native.capital_flows.astype(np.float64)
    else:
        column, value = {"capital_scope": (3, 7), "capital_currency": (4, 7),
            "capital_count": (5, 51), "capital_economic": (1, 1)}[name]
        result.native.capital_flows[column] = value
    with pytest.raises(ContractError):
        _score(result, request)


def test_missing_prepost_evidence_is_typed_invalid_not_reconstructed_from_positions():
    request, result = _capital()
    result.observation_history.buffers["kinds"][1:3] = 1
    score = _score(result, request)
    assert score.status is Status.INVALID
    assert score.reason == "MISSING_EXACT_CAPITAL_FLOW_BOUNDARIES"
    assert np.isnan(score.returns).all()


def test_carry_clock_identity_uses_native_source_zero_and_original_operation_index():
    request, _ = _capital(orders=_orders())
    prior = FinancialOperation(8, 108, "fee", (0,), 1, 1)
    request = replace(request, operations=(prior, prior, request.operations[0]))
    rows = [_row(0, 0, 100.0), _row(1, 1, 100.0, identity=(8, 0, 0)),
        _row(2, DAY // 2, 110.0, 0, (10, 0, 2)), _row(3, DAY // 2, 160.0, 1, (10, 0, 2)),
        _row(4, DAY, 176.0, 1), _row(4, 2 * DAY, 176.0, 1), _row(5, 2 * DAY, 176.0, 1)]
    result = _result(request, rows, ((10, DAY // 2, -1, 0, 0, 50),))
    assert _score(result, request).status is Status.VALID
    result.observation_history.buffers["identities"][2:4, 1] = 110
    with pytest.raises(ContractError):
        _score(result, request)


@pytest.mark.parametrize("change", ["grid", "opening", "incomplete", "missing_history", "bad_mark"])
def test_missing_daily_or_native_valuation_evidence_is_not_zero_filled(change):
    request, result = _daily()
    b = result.observation_history.buffers
    if change == "grid":
        b["kinds"][2] = 1
    elif change == "opening":
        b["kinds"][0] = 1
    elif change == "incomplete":
        result.observation_history.header["complete"] = False
    elif change == "missing_history":
        result.observation_history = None
    else:
        b["nav"][2] = np.nan
        b["valid"][2] = False
        b["account_nav"][2] = np.nan
        b["account_valid"][2] = False
        result.observation_history.header["issues"] = ((), (), ("StaleMark(0)",), (), ())
    score = _score(result, request)
    assert score.status is Status.INVALID
    assert score.raw_sharpe is None
    assert not score.valid.all()
    assert np.isnan(score.returns[~score.valid]).all()


@pytest.mark.parametrize("values", [(0.0, 120.0), (-10.0, 120.0)])
def test_nonpositive_nav_loss_is_retained_and_later_returns_censored(values):
    request, result = _daily(values)
    score = _score(result, request)
    assert score.status is Status.BANKRUPT
    assert score.sample_status == (Status.BANKRUPT, Status.CENSORED)
    assert score.returns[0] == pytest.approx(values[0] / 100 - 1)
    assert np.isnan(score.returns[1])
    assert score.bankruptcy_at_ns == DAY
    assert score.nav[1] == 120.0
    assert score.raw_sharpe is None


@pytest.mark.parametrize("first_close", [120.0, np.nan])
def test_intraday_bankruptcy_survives_later_positive_or_invalid_marks(first_close):
    request = _request(2)
    rows = [_row(0, 0, 100.0), _row(1, DAY // 2, -10.0, identity=(4, 4, 0)),
        _row(1, DAY // 2 + 1, np.nan, identity=(5, 5, 0)), _row(4, DAY, first_close),
        _row(4, 2 * DAY, 130.0), _row(5, 2 * DAY, 130.0)]
    score = _score(_result(request, rows), request)
    assert score.status is Status.BANKRUPT
    assert score.returns[0] == pytest.approx(-1.1)
    assert score.bankruptcy_at_ns == DAY // 2
    assert np.isnan(score.returns[1])


@pytest.mark.parametrize("intraday", [False, True], ids=["daily", "intraday"])
def test_terminal_return_overflow_preserves_bankruptcy_evidence(intraday):
    request = _request(3)
    event_time = DAY + DAY // 2 if intraday else 2 * DAY
    loss, recovered_mark = -50., 120.
    rows = [_row(0, 0, 100.), _row(4, DAY, 1e-308)]
    if intraday:
        rows.append(_row(1, event_time, loss, identity=(4, 4, 0)))
    rows.extend((_row(4, 2 * DAY, recovered_mark if intraday else loss),
                 _row(4, 3 * DAY, recovered_mark), _row(5, 3 * DAY, recovered_mark)))
    score = _score(_result(request, rows), request)

    assert score.status is Status.BANKRUPT
    assert score.bankruptcy_at_ns == event_time
    assert score.sample_status == (Status.VALID, Status.BANKRUPT, Status.CENSORED)
    assert score.sample_reasons == (
        None, "UNITIZATION_NUMERIC_OVERFLOW", "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT",
    )
    assert score.valid.tolist() == [True, False, False]
    assert score.returns[0] == -1. and np.isnan(score.returns[1:]).all()
    assert score.unit_nav[1] == loss
    assert score.physical_nav[score.physical_times_ns == event_time].tolist() == [loss]
    assert score.nav[-1] == recovered_mark and score.raw_sharpe is None
    score.validate_snapshot()


def test_activity_uses_original_native_fills_only_for_orders():
    request, result = _daily(opening_positions=((0, 0, 1, 100.0, 0),),
        instruments=(FinancialInstrument(0, "1"),), marks=(FinancialPrice(100.0, 0, 0),))
    result.native.order_execution.original_fill_count = 17
    score = _score(result, request)
    assert score.original_fill_count is None
    assert score.activity_status == "UNAVAILABLE"
    request = replace(request, order_bundle=_orders(), instruments=(FinancialInstrument(0, "1"),))
    result.metadata["financial_wfo_request_identity"] = financial_wfo_request_identity(request)
    result.metadata["instrument_units"] = ((0, 0, "1", "1", "linear", "positive"),)
    score = _score(result, request)
    assert score.original_fill_count == 17
    assert score.activity_status == "AVAILABLE"


@pytest.mark.parametrize("change", ["opening", "operation", "fx", "revision", "account", "instrument"])
def test_independent_request_mix_same_dates_and_units_rejects(change):
    request, result = _daily()
    changes = {"opening": dict(opening_balances=((0, 0, (999, 0, 0, 0, 0, 0, 0)),)),
        "operation": dict(operations=(FinancialOperation(8, 108, "capital", (-1, 0, 0, 1), 1, 1),)),
        "fx": dict(fx=(FinancialPrice(1.0, 0, 0, revision=2),)),
        "revision": dict(profile_revision=1), "account": dict(accounts=(1,)),
        "instrument": dict(instruments=(FinancialInstrument(0, "1"),))}[change]
    mixed = replace(request, **changes)
    with pytest.raises(ContractError):
        _score(result, mixed)


@pytest.mark.parametrize("field", ["financial_wfo_request_identity", "currency_units", "instrument_units"])
def test_absent_result_signature_blocks_and_wrong_signature_rejects(field):
    request, result = _daily()
    del result.metadata[field]
    assert _score(result, request).status is Status.INVALID
    result.metadata[field] = "wrong"
    with pytest.raises(ContractError):
        _score(result, request)


@pytest.mark.parametrize("grid,opening", [((DAY, 3 * DAY), 0), ((float(DAY),), 0),
    ((DAY,), False), ((DAY + 1,), 1), ((2 * DAY,), 0)])
def test_complete_utc_daily_grid_rejects_partial_or_rounded_times(grid, opening):
    request, result = _daily()
    with pytest.raises(ContractError):
        score_financial_wfo(result, request, grid, opening)


@pytest.mark.parametrize("clone", [copy, deepcopy, lambda x: pickle.loads(pickle.dumps(x))])
def test_score_copy_pickle_own_immutable_bytes_and_private_headers(clone):
    request, result = _daily()
    score = _score(result, request)
    restored = clone(score)
    assert restored.identity == score.identity
    for name in ("end_times_ns", "nav", "unit_nav", "returns", "valid", "physical_times_ns",
                 "physical_nav", "physical_kinds", "physical_valid"):
        array = getattr(restored, name)
        assert array is not getattr(score, name)
        assert not array.flags.writeable
        with pytest.raises(ValueError):
            array.setflags(write=True)
    restored.returns.shape = (1, 3)
    with pytest.raises(ValueError, match="header changed"):
        restored.validate_snapshot()
    score.validate_snapshot()


def test_scoring_detaches_mutable_source_buffers():
    request, result = _daily()
    score = _score(result, request)
    result.observation_history.buffers["nav"][:] = 999.0
    np.testing.assert_equal(score.nav, (110.0, 132.0, 132.0))
    np.testing.assert_equal(score.physical_nav, (100.0, 110.0, 132.0, 132.0, 132.0))
    assert score.raw_sharpe == pytest.approx(math.sqrt(365))
