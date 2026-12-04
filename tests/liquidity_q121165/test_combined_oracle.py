"""Independent component/golden tests; no complete native-packet qualification.

These fixtures exercise arithmetic and rejection boundaries, not a replacement
matcher. Whole-packet positive conformance awaits separately admitted packets.
"""
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.limited165 import combined_oracle as oracle
from tools.q121_runtime.limited165.combined_requests import CASES, build, identity
from tools.q121_runtime.limited165.packets import ColdPacket, SCHEMA


def frozen(values, dtype="int64", shape=None):
    array = np.array(values, dtype=dtype)
    array = np.frombuffer(array.tobytes(), dtype=dtype)
    return array if shape is None else array.reshape(shape)


@pytest.mark.parametrize("case", CASES)
def test_exact_request_and_owner_reconciliation(case):
    envelope = build(case)
    r, qualification = oracle._request(case, envelope)
    assert qualification["request_sha256"] == identity(envelope)
    assert oracle._request(case, r)[0] is r
    assert oracle._owner(r, 10000)[0] == "algorithm"
    if case != "D01N":
        assert oracle._owner(r, 100000)[0] == 1
    with pytest.raises(ValueError, match="owner ranges"):
        oracle._owner(r, 80000)
    with pytest.raises(ValueError, match="IDENTITY_CHANGED"):
        oracle._request(case, replace(r, as_of=r.as_of+1))


def test_exact_array_boundary_preserves_public_matrix_and_native_flat_shapes():
    raw = frozen(range(8))
    matrix = raw.reshape(2, 4)
    assert oracle._array(NS(v=matrix), "v", 4, matrix=True) == [(0, 1, 2, 3), (4, 5, 6, 7)]
    assert oracle._array(NS(v=raw), "v", 4) == [(0, 1, 2, 3), (4, 5, 6, 7)]
    for invalid in (matrix, np.arange(8), frozen(range(8), "uint64")):
        with pytest.raises(ValueError, match="exact-dtype"):
            oracle._array(NS(v=invalid), "v", 4)


@pytest.mark.parametrize("case", CASES)
def test_registered_native_units_and_whole_nav_are_independently_reconstructible(case):
    r = build(case).financial
    specifications = {
        "D01N": [(0, 1, 10, 100)],
        "D04": [(0, 1, 6000, 2), (0, 1, 4000, 2)],
        "D05": [(0, 1, 6000, 2)],
        "D06": [(0, 1, 1, 10)],
        "D07": [(0, 1, 1, 10), (0, 1, 4, 10), (1, -1, 6, 8)],
        "D08": [(2, 1, 10000, 1), (0, 1, 30000, 10), (1, -1, 20000, 10),
                  (1, -1, 5000, 10), (1, -1, 5000, 10)],
        "D09": [(2, 1, 10000, 1), (0, 1, 30000, 10), (1, -1, 20000, 10),
                  (1, -1, 5000, 10), (1, 1, 35000, 10)],
    }
    cash = {c: sum(v[:3]) for _, c, v in r.opening_balances}
    position = 0
    for symbol, side, lots, price in specifications[case]:
        changes, delta = oracle._fill_economics(r, dict(symbol=symbol, side=side, lots=lots, price=price))
        for currency, amount in changes.items():
            cash[currency] = cash.get(currency, 0) + amount
        position += delta or 0
    wallet = {c: (cash.get(c, 0), 0, 0, 0, 0, 0, 0) for c in range(len(r.currencies))}
    quote, first, second, expected_position, nav = oracle._EXPECTED[case]
    assert cash[0] == quote and cash.get(1, 0) == first and cash.get(2, 0) == second
    assert position == expected_position
    assert oracle._nav(r, wallet, position, r.as_of) == Fraction(nav)
    if case in ("D08", "D09"):
        changes, delta = oracle._fill_economics(r, dict(symbol=1, side=1, lots=35000, price=10))
        assert changes == {} and delta == 35000  # No exchanged perp principal.


@pytest.mark.parametrize("case", ["D04", "D08"])
def test_nav_cannot_refresh_stale_fx_or_use_future_prices(case):
    r = build(case).financial
    for price in (replace(r.fx[0], maximum_age_ns=0), replace(r.fx[0], available_at=r.as_of+1)):
        with pytest.raises(ValueError, match="FX witness"):
            oracle._nav(replace(r, fx=(price,) + r.fx[1:]), {0: (100, 0, 0, 0, 0, 0, 0)}, 0, r.as_of)


def reservation_fixture():
    n = NS(reservation_resources=frozen([12, 0, 700000]),
           reservation_metadata_u64=frozen([12, 0, 1, 0], "uint64"))
    a = dict(reserve_ids=[(100000, 12)], reserve_ids_valid=[(True, True)],
             reserve_currencies=[(0,)], reserve_counts=[(700000,)])
    orders = {100000: dict(task=1, reservation_valid=True, reservation=12, symbol=0,
                          working=70000, pending=0, price=10, side=1)}
    wallet = {0: (0, 700000, 0, 0, 0, 0, 0)}
    return n, a, orders, wallet


def test_native_reservation_joins_task_not_order_and_retains_pending_exposure():
    r = build("D08").financial
    n, a, orders, wallet = reservation_fixture()
    oracle._reservations(r, n, a, orders, wallet)
    orders[100000].update(working=60000, pending=10000)
    oracle._reservations(r, n, a, orders, wallet)
    n.reservation_metadata_u64 = frozen([12, 0, 100000, 0], "uint64")
    with pytest.raises(ValueError, match="task owner"):
        oracle._reservations(r, n, a, orders, wallet)


@pytest.mark.parametrize("mutation", ["count", "missing", "wallet"])
def test_reservation_disagreement_is_not_repaired(mutation):
    n, a, orders, wallet = reservation_fixture()
    if mutation == "count":
        a["reserve_counts"] = [(699999,)]
    elif mutation == "missing":
        n.reservation_resources = frozen([])
    else:
        wallet[0] = (700000, 0, 0, 0, 0, 0, 0)
    with pytest.raises(ValueError, match="reserve|reserved"):
        oracle._reservations(build("D08").financial, n, a, orders, wallet)


def test_shared_liquidity_and_private_quote_budgets_are_not_reissued():
    r = build("D04").financial
    fills = [dict(id=i, owner=owner, symbol=0, side=1, price=2, lots=lots, clock=(at, at, at))
             for i, owner, lots, at in ((1, "algorithm", 6000, 3), (2, 1, 4000, 5))]
    assert oracle._liquidity("D04", r, fills, 0) == {51: 10000}
    for invalid in ([dict(fills[0], lots=6001), fills[1]], [dict(fills[0], clock=(104, 104, 104)), fills[1]]):
        with pytest.raises(ValueError, match="overdrawn|provenance"):
            oracle._liquidity("D04", r, invalid, 0)
    r = build("D07").financial
    fills = [dict(id=1, owner="algorithm", symbol=0, side=1, price=10, lots=1, clock=(4, 4, 4)),
             dict(id=2, owner=1, symbol=0, side=1, price=10, lots=4, clock=(10, 10, 10)),
             dict(id=3, owner=2, symbol=1, side=-1, price=8, lots=6, clock=(10, 10, 10))]
    assert oracle._liquidity("D07", r, fills, 2) == {54: 1}
    with pytest.raises(ValueError, match="conflated"):
        oracle._liquidity("D07", r, fills, 3)


def test_same_clock_frontier_and_boundary_do_not_erase_actual_reserve():
    r = build("D05").financial
    orders = {10000: dict(symbol=0, side=1, price=2)}
    reports = [dict(oid=10000, clock=(2, 2, 2), quantities=(6000, 0, 6000, 0, 0)),
               dict(oid=10000, clock=(10, 10, 10), quantities=(6000, 6000, 0, 0, 6000))]
    assert oracle._reserve_frontier(r, orders, reports, 3, boundary=True) == {(12000, 0, 0)}
    assert oracle._reserve_frontier(r, orders, reports, 10, boundary=False) == {(12000, 0, 0), (0, 0, 0)}
    assert oracle._reserve_frontier(r, orders, reports, 10, boundary=True) == {(0, 0, 0)}


@pytest.mark.parametrize("case", ["D08", "D09"])
def test_initial_risk_is_not_fabricated_as_terminal_native_report(case):
    r = build(case).financial
    n = NS(risk_unit_keys=frozen([], "uint32"), risk_unit_values=frozen([], "float64"),
           risk_unit_valid=frozen([], "bool"), risk_summary=None)
    terminal = {(0, 0): (0, 700000, 0, 0, 0, 0, 0),
                (0, 1): (30000, 0, 0, 0, 0, 0, 0), (0, 2): (10000, 0, 0, 0, 0, 0, 0)}
    result = oracle._terminal_risk(case, r, n, terminal, -30000 if case == "D08" else 10000)
    assert result["diagnostic_only"] and result["status"] == "TERMINAL_REPORT_NOT_REQUESTED"
    assert result["nav"] == "101"
    assert result["position_initial_margin"] == ("3" if case == "D08" else "1")
    n.risk_summary = {"status": "SolventAndLiquid"}
    with pytest.raises(ValueError, match="unrequested terminal"):
        oracle._terminal_risk(case, r, n, terminal, 0)


@pytest.mark.parametrize("case", ["D08", "D09"])
def test_signed_hedge_residual_separates_physical_received_and_projected(case):
    changed = case == "D09"
    fills = [dict(owner=1, lots=30000, side=1, clock=(10, 10, 12)),
             dict(owner=2, lots=20000, side=-1, clock=(16, 16, 18)),
             dict(owner=2, lots=5000, side=-1, clock=(22, 22, 24)),
             dict(owner=2, lots=35000 if changed else 5000, side=1 if changed else -1,
                  clock=(30, 30, 32) if changed else (28, 28, 30))]
    reports = [dict(oid=200000, kind=3, clock=(16, 16, 18), quantities=(30000, 20000, 10000, 0, 20000)),
               dict(oid=200000, kind=3, clock=(22, 22, 24), quantities=(30000, 25000, 5000, 0, 25000)),
               dict(oid=200000, kind=7, clock=(24, 24, 26), quantities=(30000, 25000, 0, 5000, 25000)),
               dict(oid=200001, kind=3, clock=fills[-1]["clock"], quantities=(35000, 35000, 0, 0, 35000)
                    if changed else (5000, 5000, 0, 0, 5000))]
    commands = {200000: dict(oid=200000, owner=2, kind=0, at=12),
                900000: dict(oid=200000, owner=2, kind=1, at=20),
                200001: dict(oid=200001, owner=2, kind=0, at=26)}
    orders = {200000: dict(owner=2, side=-1, lots=30000),
              200001: dict(owner=2, side=1 if changed else -1, lots=35000 if changed else 5000)}
    a = dict(package_risk=[(0, 0, 0, (49 if changed else 27)*1e-9, 3.5 if changed else 3, 0, 0, 7)],
             package_risk_valid=[(True,)*8], mandate_valid=[(True,)], mandate_ids=[(1, 0, 0)],
             mandate_clocks=[(0, 0, 1000)], mandate_values=[(4 if changed else 0, .00001, .0001)])
    trace = [("HEDGE_REQUEST", 12, -30000), ("HEDGE_REQUEST", 26, 35000 if changed else -5000)]
    package = (NS(adverse_status=["AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE"]), a, trace)
    result = oracle._hedge(case, build(case).financial, package, commands, orders, reports, fills)
    assert Fraction(result["absolute_residual_seconds"]) == Fraction(49 if changed else 27, 10**9)
    physical = dict(result["physical"])
    received = dict(result["received"])
    assert physical[16] == "1" and received[16] == "3"
    if changed:
        assert physical[23] == "-7/2"  # Target changes only on client receipt.
    a["package_risk"] = [(0, 0, 0, 0, 3, 0, 0, 7)]
    with pytest.raises(ValueError, match="integral"):
        oracle._hedge(case, build(case).financial, package, commands, orders, reports, fills)


@pytest.mark.parametrize("case", ["G01", "G02", "G03", "D01", "D02", "D03"])
def test_literal_missing_ingress_is_held_not_mapped_to_variant(case):
    assert oracle.audit_combined(case, None, None)["status"] == "HELD"


@pytest.mark.parametrize("mutation", ["missing", "incomplete", "identity", "exception", "summary"])
def test_whole_packet_negative_boundaries_cannot_pass_on_summary_or_forged_identity(mutation):
    r = build("D04")
    binding = dict(case_id="D04", request_sha256=identity(r))
    manifest = dict(schema=SCHEMA, complete_output=True, binding=binding, provenance=dict(kind="synthetic_test"))
    packet = ColdPacket("0"*64, manifest, NS(exception=None, capture_errors=[], native=NS()))
    if mutation == "missing":
        packet = None
    elif mutation == "incomplete":
        manifest["complete_output"] = False
    elif mutation == "identity":
        binding["request_sha256"] = "f"*64
    elif mutation == "exception":
        packet.result.exception = dict(type="ValueError")
    result = oracle.audit_combined("D04", r, packet)
    assert result["status"] == "FAIL_CLOSED" and not result["native_execution_authorized"]
    assert result["output_admission"] == "HOLD_OUTPUT_BOUND"
