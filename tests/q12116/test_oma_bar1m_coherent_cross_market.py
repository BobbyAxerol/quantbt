"""Two actual linear markets in one BAR1M shared-settlement risk cohort."""

import base64
from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MCrossMarketInputsV1, Bar1MExecutableQuoteV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.contracts.point_risk import PointRiskMarketInputsV1, PointRiskSourceBindingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import MarginParameters
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_bar1m_active_maintenance import (
    C2, C3, ENTRY, FX_ID, MARK_ID, RECEIPT, REDUCTION, SECOND, active_request, derivative_bundle,
    endpoint, maintenance_inputs,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_bar1m_cross_margin import POOL
from .test_oma_bar1m_multi_close import C4
from .test_oma_bar1m_public_close import ASSETS
from .test_oma_joint_funding_risk import _clock, _rows


HEDGE_ORDER = 80
HEDGE_MARK = 700
HEDGE_ID = "BTC"
HEDGE_BASE = "asset-btc"
EARLY = 601
CALLER = "test.bar1m.coherent-cross.v1"


def _trade_tape(name, instrument, asset, minutes):
    bars = []
    for index in range(minutes):
        opening = START + C2 + index * MINUTE
        bar = row(name, opening, opening + MINUTE, opening + MINUTE + (1 if index == minutes - 1 else MINUTE),
                  index=index, price="100", volume="20")
        bar["instrument_id"] = instrument
        if index:
            bar["payload"].update(high="160", low="40")
        bars.append(bar)
    return derivative_bundle(name, (bars,), assets=(asset, ASSETS[1]))


def _points(instrument, marks, *, offset=20, reverse_layers=False):
    hedge = instrument == HEDGE_ID
    kinds = (("mark", "mark_price", "quote_per_base", HEDGE_MARK if hedge else MARK_ID, marks),)
    if not hedge:
        kinds += (("fx", "conversion", "report_per_quote", FX_ID, ("2",) * len(marks)),)
    if reverse_layers:
        kinds = kinds[::-1]
    groups, binding_terms = [], []
    first = START + C2 + offset * SECOND
    for kind, role, unit, identity, values in kinds:
        group = []
        delay = 2 if kind == "fx" else 1
        for index, value in enumerate(values):
            at = first + index * MINUTE
            point = row(f"joint-{instrument}-{kind}", 0, at, at + MINUTE, index=index, price=value,
                        kind=kind, role=role, unit=unit, clock_role="financial_assessment")
            point.update(instrument_id=instrument, available_ns=at + delay, received_ns=at + delay + 3)
            group.append(point)
        groups.append(group)
        binding_terms.append((int(kind == "fx" or hedge), identity))
    source = bundle(f"joint-{instrument}-points", tuple(groups))
    return PointRiskMarketInputsV1(source=source, clock_origin_ns=START,
        risk_interval=DataIntervalV1(first, first + len(marks) * MINUTE),
        bindings=tuple(PointRiskSourceBindingV1(requirement=need, native_id=target, source_id=10_000 + identity,
            first_event_id=identity, first_revision=2)
            for need, (target, identity) in zip(source.request.requirements, binding_terms, strict=True)))


def _mandate(identity, at, causes, *, event_id, account):
    return maintenance_check(event_id=event_id, at=at, account=account, symbol=0,
        order_id=identity, task_id=identity, command_id=identity, source_id=10_000 + event_id,
        source_sequence=0, maximum_lots=10, limit_ticks=95, causes=tuple(causes))


def coherent_cross_case(*, mode="basis", depth=4, quote_side=-1, path="OHLC", reverse=False,
                        missing_mark=False, stale_mark=False, trading_account=0):
    if mode == "common":
        left = right = ("100", "110", "90", "100")
    else:
        left = ("100", "90")
        right = ("100", "100" if mode == "staggered-healthy" else "110")
    minutes = len(left)
    close = C2 + minutes * MINUTE
    horizon = close + 100
    market = maintenance_inputs()
    market = replace(market, modeled_path=path,
        execution_interval=DataIntervalV1(START + C2, START + close),
        execution_minutes=_trade_tape("joint-primary", market.instrument_id, ASSETS[0], minutes),
        cross_margin_pool_id=POOL,
        cross_market=Bar1MCrossMarketInputsV1(instrument_id=HEDGE_ID, base_asset_id=HEDGE_BASE,
            execution_minutes=_trade_tape("joint-hedge", HEDGE_ID, HEDGE_BASE, minutes),
            mark_points=_points(HEDGE_ID, right[:1] if missing_mark else right,
                                offset=24 if mode.startswith("staggered") else 20)))
    quote = replace(_quote(95, C3 + 26 * SECOND, quote_side, depth, 95),
                    available_at=C3 + 26 * SECOND + 2, received_at=C3 + 26 * SECOND + 3,
                    maximum_age_ns=10 * SECOND) if depth and mode in {"basis", "staggered"} else None
    quotes = () if quote is None else (Bar1MExecutableQuoteV1(event=quote, known_at=quote.economic_at + 1,
                                                             source_record_id="joint-executable-95"),)
    checks = []
    if mode.startswith("staggered"):
        checks.append(_mandate(EARLY, C3 + 22 * SECOND, (MARK_ID + 1, FX_ID + 1, HEDGE_MARK),
                               event_id=900, account=trading_account))
    if mode != "staggered-healthy":
        for index in range(1, minutes):
            causes = (MARK_ID + index, FX_ID + index, HEDGE_MARK + index)
            if quote is not None:
                causes += (quote.event_id,)
            checks.append(_mandate(REDUCTION + index - 1, C2 + index * MINUTE + 30 * SECOND,
                                  causes[::-1] if reverse else causes,
                                  event_id=900 + index, account=trading_account))
    active = replace(market.active_maintenance,
        point_risk=_points(market.instrument_id, left, reverse_layers=reverse), executable_quotes=quotes,
        maintenance=checks[0], additional_checks=tuple(checks[1:]))

    component = active_request().financial
    orders = component.order_bundle
    primary, = orders.instruments
    hedge = replace(primary, symbol=1, instrument=1)
    task, = orders.algorithm_bundle.tasks
    policy = replace(task.policy, stop=LevelSpecV1("distance_ticks", 98), stop_limit=LevelSpecV1("distance_ticks", 99),
                     take_profits=tuple(replace(tp, trigger=LevelSpecV1("distance_ticks", 70),
                         limit=LevelSpecV1("distance_ticks", 75)) for tp in task.policy.take_profits))
    task = replace(task, policy=policy, deadline_at=horizon + 10,
                   template=replace(task.template, account=trading_account))
    risk = orders.initial_risk
    primary_mark = replace(risk.frame.marks[0], maximum_age_ns=horizon + MINUTE)
    marks = (primary_mark, replace(primary_mark, maximum_age_ns=2 * SECOND) if stale_mark else primary_mark)
    fx = tuple(replace(price, maximum_age_ns=horizon + MINUTE) for price in component.fx)
    trader = replace(risk.profiles[0], account=trading_account,
                     margin=MarginParameters(.05, .01), maximum_age_ns=horizon + MINUTE)
    risk = replace(risk, profiles=(trader, replace(trader, account=1)), frame=replace(risk.frame, marks=marks, fx=fx))
    entry = _command(HEDGE_ORDER, C2 - 5, trading_account, -1, 10, 100)
    entry = replace(entry, command=replace(entry.command, symbol=1))
    orders = replace(orders, instruments=(primary, hedge), scheduled_commands=(entry,), initial_risk=risk,
        decision_times=(C3 + 19, close + 19), algorithm_bundle=replace(orders.algorithm_bundle, tasks=(task,)))
    balances = ((trading_account, 1, (200, 0, 0, 0, 0, 0, 0)), (1, 1, (10, 0, 0, 0, 0, 0, 0)))
    request = FinancialExecutionRequestV1(financial=replace(component, accounts=(trading_account, 1), as_of=horizon,
        opening_balances=balances[::-1] if reverse else balances, order_bundle=orders,
        instruments=(component.instruments[0], component.instruments[0]), marks=marks, fx=fx,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon))))
    return request, replace(market, active_maintenance=active)


class CrossActor:
    def __init__(self, views=None, *, trading_account=0):
        self.views = [] if views is None else views
        self.trading_account = trading_account

    def on_order_event(self, context):
        trader = self.trading_account
        cash = sum(context.known_balance_count(trader, 1, bucket) or 0 for bucket in range(3))
        self.views.append([context.received_at, context.known_position_count(trader, 0) or 0,
                           context.known_position_count(trader, 1) or 0, cash, context.known_balance_count(1, 1, 0)])


def _execute(request, market, feedback):
    actor = CrossActor()
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=actor,
                                 feedback_policy=feedback)
    return result, actor


def _pool_oracle(result, *, cash, lots, realized, nav, mm, headroom, trading_account=0):
    assert [(row["account"], row["available"], row["reserved"]) for row in _rows(result, "account.terminal_balances")
            if row["currency"] == 1] == sorted([(trading_account, cash, 0), (1, 10, 0)])
    assert [(row["account"], row["instrument"], row["lots"], row["realized_native_count"])
            for row in _rows(result, "account.terminal_positions")] == [
                (trading_account, 0, lots, realized), (trading_account, 1, -10, 0),
            ]
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["physical_accounts"] == [trading_account, 1]
    assert result.nav == pytest.approx(2 * nav)
    assert pool["maintenance_margin"] == pytest.approx(2 * mm)
    assert pool["eligible_collateral"] - pool["maintenance_margin"] == pytest.approx(2 * headroom)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode,depth,side", (("common", 0, -1), ("basis", 4, -1), ("basis", 0, -1),
                                               ("basis", 4, 1), ("staggered", 4, -1), ("staggered-healthy", 0, -1)))
def test_coherent_pool_uses_both_marks_and_independent_execution_depth(feedback, mode, depth, side):
    request, market = coherent_cross_case(mode=mode, depth=depth, quote_side=side)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY in prepared.request.handshake.required_capabilities
    result, actor = _execute(request, market, feedback)
    assert result.metadata["bar1m_close_v1"]["native_cross_market_maintenance"] == MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY
    material = fills(result)
    assert sorted((fill["order_id"], fill["side"], fill["fill_price_ticks"], fill["fill_delta_lots"])
                  for fill in material[:2]) == [(HEDGE_ORDER, -1, 100, 10), (ENTRY, 1, 100, 10)]
    assert {_clock(fill) for fill in material[:2]} == {(C3, C3, RECEIPT)}
    assert all(view[1:3] == [0, 0] for view in actor.views if view[0] == C3 + 19)
    opening_views = [view[1:] for view in actor.views if view[0] == RECEIPT]
    assert opening_views[-1] == [10, -10, 196, 10]
    if feedback == "SEALED_BATCH_FEEDBACK":
        assert all(view == opening_views[-1] for view in opening_views)
    assert not any(report["order_id"] == EARLY for report in reports(result))
    reduced = mode in {"basis", "staggered"} and depth == 4 and side == -1
    assert [row["count"] for row in _rows(result, "account.fees")] == ([2, 2, 2] if reduced else [2, 2])
    if reduced:
        reduction, = material[2:]
        assert (reduction["order_id"], reduction["side"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (
            REDUCTION, -1, 95, 4)
        assert _clock(reduction) == (C4, C4, C4 + 20)
        _pool_oracle(result, cash=174, lots=6, realized=-20, nav=24, mm=16.4, headroom=7.6)
    elif mode == "common":
        _pool_oracle(result, cash=196, lots=10, realized=0, nav=206, mm=20, headroom=186)
    elif mode == "staggered-healthy":
        _pool_oracle(result, cash=196, lots=10, realized=0, nav=106, mm=19, headroom=87)
    else:
        assert any(row["order_id"] == REDUCTION and row["reason"] == "NO_TRADABLE_REMAINDER" for row in reports(result))
        _pool_oracle(result, cash=196, lots=10, realized=0, nav=6, mm=20, headroom=-14)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_each_common_mark_cohort_has_its_independent_pool_valuation(feedback):
    request, market = coherent_cross_case(mode="common")
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3) as owner:
        owner.drain(actor)
        for generation, margin in enumerate((22., 18., 20.)):
            owner.append(C4 + generation * MINUTE + 20, expected_generation=generation)
            owner.drain(actor)
            result = owner.result()
            _pool_oracle(result, cash=196, lots=10, realized=0, nav=206, mm=margin, headroom=206 - margin)
            assert len(fills(result)) == 2


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_joint_cohort_permutation_and_restore_match_committed_owner(feedback):
    request, market = coherent_cross_case(mode="staggered", path="OLHC")
    expected, expected_actor = _execute(request, market, feedback)
    reordered, reordered_actor = _execute(*coherent_cross_case(mode="staggered", path="OLHC", reverse=True), feedback)
    assert _rows(reordered, "account.cash_postings") == _rows(expected, "account.cash_postings")
    assert _rows(reordered, "account.terminal_positions") == _rows(expected, "account.terminal_positions")
    assert reordered_actor.views == expected_actor.views

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    for cutoff in (C3, C4 + 19):
        with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
            actor = CrossActor()
            warm.drain(actor)
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
            warm.append(request.financial.as_of, expected_generation=0)
            warm.drain(actor)
            assert facts(warm.result(finalize=True)) == facts(expected)
            assert actor.views == expected_actor.views
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        restored, state = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint,
                                                    caller_schema=CALLER)
        with restored:
            actor = CrossActor(json.loads(state))
            restored.append(request.financial.as_of, expected_generation=0)
            restored.drain(actor)
            assert facts(restored.result(finalize=True)) == facts(expected)
            assert actor.views == expected_actor.views


def detached_cross_market_reader():
    import quantbt
    from _quantbt_native import _quantbt_native as native

    record = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == record["core"]
    assert str(Path(native.__file__).resolve()) == record["native"]
    trading_account = record["trading_account"]
    request, market = coherent_cross_case(mode="staggered", trading_account=trading_account)
    prepared = prepare_bar1m_close(request, market, feedback_policy=record["feedback"])
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(record["manifest"], base64.b64decode(record["packet"]))
    restored, state = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=record["seal"],
                                                caller_schema=CALLER)
    with restored:
        actor = CrossActor(json.loads(state), trading_account=trading_account)
        restored.append(request.financial.as_of, expected_generation=0)
        restored.drain(actor)
        result = restored.result(finalize=True)
        _pool_oracle(result, cash=174, lots=6, realized=-20, nav=24, mm=16.4, headroom=7.6,
                     trading_account=trading_account)
        assert len(fills(result)) == 3
        assert actor.views[-1][1:] == [6, -10, 174, 10]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_joint_cross_market_packet_recovers_in_detached_process(feedback):
    import quantbt
    from _quantbt_native import _quantbt_native as native

    trading_account = 9
    request, market = coherent_cross_case(mode="staggered", trading_account=trading_account)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3) as owner:
        actor = CrossActor(trading_account=trading_account)
        owner.drain(actor)
        checkpoint = owner.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        owner.append(request.financial.as_of, expected_generation=0)
        owner.drain(actor)
        result = owner.result(finalize=True)
        _pool_oracle(result, cash=174, lots=6, realized=-20, nav=24, mm=16.4, headroom=7.6,
                     trading_account=trading_account)
        assert len(fills(result)) == 3
        assert actor.views[-1][1:] == [6, -10, 174, 10]
    record = dict(manifest=checkpoint.manifest(), seal=checkpoint.fingerprint, feedback=feedback,
                  trading_account=trading_account,
                  packet=base64.b64encode(checkpoint.packet).decode("ascii"),
                  core=str(Path(quantbt.__file__).resolve()), native=str(Path(native.__file__).resolve()))
    admitted_paths = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted_paths, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_cross_market_reader; detached_cross_market_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
                            text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr


def test_joint_mark_scope_and_old_native_fail_before_action(monkeypatch):
    feedback = FEEDBACK_POLICIES[0]
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(*coherent_cross_case(missing_mark=True), feedback_policy=feedback)
    with pytest.raises(ValueError, match="BAR1M_RISK_PRICE_COVERAGE"):
        prepare_bar1m_close(*coherent_cross_case(stale_mark=True), feedback_policy=feedback)
    prepared = prepare_bar1m_close(*coherent_cross_case(), feedback_policy=feedback)
    descriptor = prepared.request.handshake
    old = replace(descriptor, required_capabilities=tuple(cap for cap in descriptor.required_capabilities
        if cap != MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(old)))
    with pytest.raises(ContractError, match=MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY):
        Bar1MCloseStreamV1(prepared, horizon=C2 - 6)
