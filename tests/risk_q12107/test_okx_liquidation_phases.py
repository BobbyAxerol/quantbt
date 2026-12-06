"""Native OKX phase selection, quote ownership and joint scoped closeout."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_maintenance import OKX_LIQUIDATION_PHASE_CAPABILITY, OKX_LIQUIDATION_SEARCH_CAPABILITY
from quantbt.core.risk import OkxStressFrameV1
from quantbt.core.venue_liquidation import (
    OkxLiquidationLegV1,
    OkxLiquidationPhaseV1,
    OkxLiquidationSearchV1,
    bind_okx_liquidation_phases,
)
from tests.q12116.test_modeled_immediate_match_frontier import _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .test_venue_account_successor import account_policy, okx_point


def _request(phase, *, budget=2, cash=36, target=None, side=1,
             second_fee=1, horizon=30, authorize=True, option_held=True):
    basis = phase == "basis"
    base = account_policy(cash=cash, horizon=horizon).financial
    book = base.order_bundle
    initial = book.initial_risk
    owner, = initial.profiles
    grid, = owner.grids
    option, future = grid.anchor.marks
    marks = (option, future, future) if basis else (option, future)
    anchor = replace(grid.anchor, marks=marks)
    losses = {"ddh1": 7, "ddh2": 1, "basis": 4}
    target = losses[target or phase]
    if basis:
        shocked = option, replace(future, value=91.), replace(future, value=106.)
    else:
        shocked = replace(option, value=20.), replace(future, value=105.)
    scenarios = tuple(replace(row, frame=replace(anchor, marks=shocked if row.scenario_id == target else marks))
                      for row in grid.scenarios)
    stress = OkxStressFrameV1(anchor=anchor, scenarios=scenarios, deltas=(.5, None, None) if basis else (.5, None))
    contracts = tuple(unit.contracts[0] for unit in owner.units)
    if basis:
        contracts += (replace(contracts[-1], instrument=2),)
    unit = replace(owner.units[0], contracts=contracts)
    owner = replace(owner, units=(unit,), grids=(stress,), policy_sha256=content_digest((unit, stress)))
    initial = replace(initial, profiles=(owner,), frame=anchor)
    terminal = replace(initial, frame=replace(anchor, as_of=horizon))
    instruments = base.instruments
    bindings = book.instruments
    if basis:
        instruments += (instruments[-1],)
        first_fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
        last_fee = replace(first_fee, rate=str(second_fee))
        bindings = (bindings[0], replace(bindings[1], taker_fees=(first_fee,)),
                    replace(bindings[1], symbol=2, instrument=2, taker_fees=(last_fee,)))
        positions = ((0, 1, 4, 100., 0), (0, 2, -4, 100., 0))
    else:
        positions = ((0, 0, -2, 10., 0),) if option_held else ((0, 1, -4, 100., 0),)
    book = replace(book, initial_risk=initial, instruments=bindings)
    result = FinancialExecutionRequestV1(financial=replace(
        base, order_bundle=book, instruments=instruments, marks=marks, opening_positions=positions,
        risk_request=terminal,
    ))
    if not authorize:
        return result
    legs = []
    rows = ((1, -1, 2, 1000), (2, 1, budget, 2000)) if basis else ((1, side, budget, 0),)
    for order_id, (symbol, side, capacity, expiry) in enumerate(rows, 51):
        quote = replace(_quote(order_id, 8, side, capacity, 100), symbol=symbol, maximum_age_ns=8)
        legs.append(OkxLiquidationLegV1(quote=quote, order_id=order_id, task_id=order_id,
                                        command_id=order_id, lots=2, expiry_at_ns=expiry))
    step = OkxLiquidationPhaseV1(phase=phase, unit_id=unit.unit_id, at_ns=10, check_event_id=951,
                               legs=tuple(legs))
    return bind_okx_liquidation_phases(result, source_id=1200, account=0, phases=(step,))


@pytest.mark.parametrize("phase,metric", (("ddh1", "MR9"), ("ddh2", "MR1")))
def test_okx_dominant_stress_can_open_a_funded_hedge(phase, metric):
    request = _request(phase)
    assert OKX_LIQUIDATION_PHASE_CAPABILITY in request.handshake.required_capabilities
    before = okx_point(_simulate(_request(phase, authorize=False)))
    result = _simulate(request)
    after = okx_point(result)
    assert before.liquidation_headroom == -4.
    assert dict(before.venue_components)[f"unit_1_{metric}_usd"] == 20.
    assert _fills(result) == [(51, 0, 10, 2, "100")]
    assert after.position_lots == ((0, -2), (1, 2))
    assert dict(after.venue_components)[f"unit_1_{metric}_usd"] == 10.
    assert after.liquidation_headroom == 6.


@pytest.mark.parametrize("cash,target", ((45, "ddh1"), (36, "ddh2")))
def test_okx_healthy_or_wrong_component_does_not_trade(cash, target):
    result = _simulate(_request("ddh1", cash=cash, target=target))
    assert _fills(result) == []
    assert okx_point(result).position_lots == ((0, -2),)


def test_okx_ddh2_requires_actual_option_exposure_in_the_dominant_risk_unit():
    result = _simulate(_request("ddh2", cash=18, option_held=False))
    assert _fills(result) == []
    point = okx_point(result)
    assert point.position_lots == ((1, -4),)
    assert point.liquidation_headroom == -2.
    assert dict(point.venue_components)["unit_1_MR1_usd"] == 20.


def test_okx_harmful_ddh_quote_fills_in_preview_only():
    result = _simulate(_request("ddh1", side=-1))
    assert _fills(result) == []
    assert not _rows(result, "account.fees")
    point = okx_point(result)
    assert point.position_lots == ((0, -2),)
    assert dict(point.venue_components)["unit_1_MR9_usd"] == 20.


@pytest.mark.parametrize("capacity", (1, 2))
def test_okx_basis_closes_both_expiries_at_one_clock_or_post_nothing(capacity):
    request = _request("basis", cash=45, budget=capacity)
    result = _simulate(request)
    after = okx_point(result)
    if capacity == 1:
        assert _fills(result) == []
        assert after.position_lots == ((1, 4), (2, -4))
        assert not _rows(result, "account.fees")
        assert dict(after.venue_components)["unit_1_MR4_usd"] == 60.
    else:
        assert _fills(result) == [(51, 0, 10, -2, "100"), (52, 0, 10, 2, "100")]
        assert after.position_lots == ((1, 2), (2, -2))
        assert [(fee["currency"], fee["count"]) for fee in _rows(result, "account.fees")] == [(1, 2), (1, 2)]
        assert dict(after.venue_components)["unit_1_MR4_usd"] == 30.
    prefix = _request("basis", cash=45, horizon=6, authorize=False)
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        packet = session.checkpoint(caller_schema="test.okx.phases", caller_state=b"prior")
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet, expected_sha256=sha256(packet).hexdigest(),
                                                         caller_schema="test.okx.phases")
    with cold:
        assert state == b"prior"
        cold.append(request, expected_generation=0)
        _advance(cold)
        assert _fills(cold.result(finalize=True)) == _fills(result)


def test_okx_basis_late_leg_funding_failure_discards_the_private_first_fill():
    result = _simulate(_request("basis", cash=45, second_fee=30))
    assert _fills(result) == []
    assert not _rows(result, "account.fees")
    assert okx_point(result).position_lots == ((1, 4), (2, -4))


def test_okx_phase_binder_rejects_future_quote_and_unpaired_expiry_authority():
    request = _request("basis", cash=45, authorize=False)
    quote = replace(_quote(51, 8, -1, 2, 100), symbol=1, maximum_age_ns=8)
    first = OkxLiquidationLegV1(quote=quote, order_id=51, task_id=51, command_id=51,
                                lots=2, expiry_at_ns=1000)
    second_quote = replace(_quote(52, 8, 1, 2, 100), symbol=2, maximum_age_ns=8)
    second = replace(first, quote=second_quote, order_id=52, task_id=52, command_id=52)
    step = OkxLiquidationPhaseV1(phase="basis", unit_id=1, at_ns=10, check_event_id=951,
                                legs=(first, second))
    with pytest.raises(ValueError, match="distinct future expiries"):
        bind_okx_liquidation_phases(request, source_id=1200, account=0, phases=(step,))
    second = replace(second, expiry_at_ns=2000, quote=replace(second_quote, received_at=11))
    with pytest.raises(ValueError, match="current received taker quote"):
        bind_okx_liquidation_phases(request, source_id=1200, account=0, phases=(replace(step, legs=(first, second)),))


def _search_root(phase, *, horizon=30, weaker_future=5., funded=True):
    basis = phase == "basis"
    base = _request(phase, cash=45 if basis else 36, authorize=False, horizon=horizon).financial
    book = base.order_bundle
    initial = book.initial_risk
    owner, = initial.profiles
    grid, = owner.grids
    option, future = grid.anchor.marks[:2]
    moves = (-9., 6., 1.) if basis else (weaker_future, 8.)
    marks = (option, *(future for _ in moves))
    anchor = replace(grid.anchor, marks=marks)
    target = {"ddh1": 7, "ddh2": 1, "basis": 4}[phase]
    shocked = (option if basis else replace(option, value=20.),
               *(replace(future, value=100. + change) for change in moves))
    scenarios = tuple(replace(row, frame=replace(anchor, marks=shocked if row.scenario_id == target else marks))
                      for row in grid.scenarios)
    stress = replace(grid, anchor=anchor, scenarios=scenarios, deltas=(.5, *(None for _ in moves)))
    original, = owner.units
    unit = replace(original, contracts=(original.contracts[0], *(
        replace(original.contracts[1], instrument=i) for i in range(1, len(marks)))))
    owner = replace(owner, units=(unit,), grids=(stress,), policy_sha256=content_digest((unit, stress)))
    initial = replace(initial, profiles=(owner,), frame=anchor)
    terminal = replace(initial, frame=replace(anchor, as_of=horizon))
    native = base.instruments[1]
    instruments = (base.instruments[0], *(replace(native, multiplier="2" if basis and i == 2 else "1")
                                            for i in range(1, len(marks))))
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    bindings = (book.instruments[0], *(
        replace(book.instruments[1], symbol=i, instrument=i, maximum_lots=256, taker_fees=(
            (replace(fee, rate="80"),) if i == 2 and not funded else (fee,) if basis else ()
        ))
        for i in range(1, len(marks))
    ))
    positions = ((0, 1, 4, 100., 0), (0, 2, -2, 100., 0), (0, 3, -2, 100., 0)) if basis else base.opening_positions
    return FinancialExecutionRequestV1(financial=replace(
        base, instruments=instruments, marks=marks, opening_positions=positions,
        order_bundle=replace(book, initial_risk=initial, instruments=bindings),
        risk_request=terminal,
    ))


def _search(phase, request, *, candidates, step=1, reverse=False):
    legs = []
    for symbol, side, depth, cap, expiry in candidates:
        order_id = 60 + symbol
        quote = replace(_quote(order_id, 8, side, depth, 100), symbol=symbol, maximum_age_ns=16)
        legs.append(OkxLiquidationLegV1(quote=quote, order_id=order_id, task_id=order_id,
                                        command_id=order_id, lots=cap, expiry_at_ns=expiry))
    search = OkxLiquidationSearchV1(phase=phase, unit_id=1, at_ns=10, check_event_id=970,
                                   candidates=tuple(reversed(legs)) if reverse else tuple(legs),
                                   size_step=step)
    return bind_okx_liquidation_phases(request, source_id=1300, account=0, phases=(search,))


_DDH_QUOTED = ((1, 1, 2, 4, 0), (2, 1, 3, 5, 0))
_BASIS_QUOTED = ((1, -1, 2, 4, 1000), (2, 1, 1, 2, 2000), (3, 1, 2, 2, 3000))


@pytest.mark.parametrize("phase,stress", (("ddh1", "MR9"), ("ddh2", "MR1")))
def test_okx_search_picks_better_instrument_and_smaller_size_on_native_risk(phase, stress):
    request = _search(phase, _search_root(phase), candidates=_DDH_QUOTED)
    assert OKX_LIQUIDATION_SEARCH_CAPABILITY in request.handshake.required_capabilities
    assert OKX_LIQUIDATION_PHASE_CAPABILITY not in request.handshake.required_capabilities
    result = _simulate(request)
    # Market 2 can trade three lots, but a third lot increases the minimum
    # native margin charge. Market 1 has weaker stress reduction at two lots.
    assert _fills(result) == [(62, 0, 10, 2, "100")]
    point = okx_point(result)
    assert point.liquidation_headroom == 8.
    assert dict(point.venue_components)[f"unit_1_{stress}_usd"] == 4.


def test_okx_search_ties_use_stable_quote_identity_and_stale_candidate_cannot_execute():
    root = _search_root("ddh1", weaker_future=8.)
    forward = _search("ddh1", root, candidates=_DDH_QUOTED)
    reverse = _search("ddh1", root, candidates=_DDH_QUOTED, reverse=True)
    assert _fills(_simulate(forward)) == _fills(_simulate(reverse)) == [(61, 0, 10, 2, "100")]
    replacement = replace(_quote(99, 9, 1, 10, 100), symbol=1, maximum_age_ns=8)
    book = replace(root.financial.order_bundle, opportunities=(replacement,))
    superseded = FinancialExecutionRequestV1(financial=replace(root.financial, order_bundle=book))
    request = _search("ddh1", superseded, candidates=_DDH_QUOTED)
    assert _fills(_simulate(request)) == [(62, 0, 10, 2, "100")]


@pytest.mark.parametrize("funded", (True, False))
def test_okx_basis_search_picks_a_funded_expiry_pair_and_exact_native_lot_ratio(funded):
    request = _search("basis", _search_root("basis", funded=funded), candidates=_BASIS_QUOTED)
    result = _simulate(request)
    # One contract of market 2 covers two contracts of market 1. When its
    # fee is unfunded, market 3 can still improve the joint portfolio.
    expected = [(61, 0, 10, -2, "100"), (62 if funded else 63, 0, 10, 1 if funded else 2, "100")]
    assert _fills(result) == expected
    assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [
        (1, 2), (1, 1 if funded else 2),
    ]
    point = okx_point(result)
    assert dict(point.venue_components)["unit_1_MR4_usd"] == (32. if funded else 42.)
    prefix = _search_root("basis", funded=funded, horizon=6)
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        packet = session.checkpoint(caller_schema="test.okx.search", caller_state=b"prior")
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet, expected_sha256=sha256(packet).hexdigest(),
                                                         caller_schema="test.okx.search")
    with cold:
        assert state == b"prior"
        cold.append(request, expected_generation=0)
        _advance(cold)
        assert _fills(cold.result(finalize=True)) == expected


def test_okx_search_requires_an_explicit_step_when_live_lattice_exceeds_budget():
    root = _search_root("ddh1")
    candidates = ((2, 1, 129, 129, 0),)
    broad = _search("ddh1", root, candidates=candidates)
    with pytest.raises(ValueError, match="OKX liquidation search exceeds the authorized preview budget"):
        _simulate(broad)
    bounded = _search("ddh1", root, candidates=candidates, step=2)
    assert _fills(_simulate(bounded)) == [(62, 0, 10, 2, "100")]
