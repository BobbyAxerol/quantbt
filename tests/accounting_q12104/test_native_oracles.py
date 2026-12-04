"""Independent Decimal prefixes against the actual typed native batch adapter."""
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest, run_financial_replay,
)
from reference_oracle import load_fixture, verify_case

FIXTURES = Path(__file__).parent / "fixtures"
CASES = [case for path in sorted(FIXTURES.glob("*.json")) for case in load_fixture(path)["cases"]]
PACKS = {case["case_id"]: load_fixture(path) for path in sorted(FIXTURES.glob("*.json"))
         for case in load_fixture(path)["cases"]}


def count(value, quantum):
    amount = Decimal(value) / Decimal(quantum)
    assert amount == amount.to_integral_value(), "fixture must be quantum-exact"
    return int(amount)


def price(value, now):
    return FinancialPrice(float(value), now, now, maximum_age_ns=10**12)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["case_id"])
def test_independent_hand_expectations(case):
    trace = verify_case(case)
    assert len(trace) == len(case["events"]) + 1


def native_prefixes(case):
    pack = PACKS[case["case_id"]]
    quanta = pack["posting_quantum"]
    assets = list(quanta)
    ids = {name: index for index, name in enumerate(assets)}
    currencies = tuple(FinancialCurrency(quanta[name], principal_limit=count("1000000", quanta[name])) for name in assets)
    profiles = case.get("linear_instruments", {})
    instruments = tuple(FinancialInstrument(ids[p["settlement_asset"]], "1", p["multiplier"]) for p in profiles.values())
    symbols = {name: i for i, name in enumerate(profiles)}
    shared_capital = case["case_id"] in {"capital_parent_scope", "capital_A_scope", "capital_B_scope"}
    scope = case.get("scope_members", ["A"])
    members = tuple({"A": 0, "B": 1}[name] for name in scope)
    opening = []
    for asset in assets:
        source = case["opening"]
        owned = count(source.get("assets", {}).get(asset, "0"), quanta[asset])
        reserve = count(source.get("reserved", {}).get(asset, "0"), quanta[asset])
        fields = [owned-reserve, reserve, 0]
        fields.extend(count(source.get(name, {}).get(asset, "0"), quanta[asset]) for name in ("principal", "interest", "receivable", "payable"))
        opening.append((0, ids[asset], tuple(fields)))
    if shared_capital:
        # The pack explicitly registers physical A600+B400, not independent sleeves.
        opening = [(0, ids["USD"], (60000, 0, 0, 0, 0, 0, 0)), (1, ids["USD"], (40000, 0, 0, 0, 0, 0, 0))]
    opening_positions = tuple((0, symbols[name], int(Decimal(p["quantity"])), float(p["basis"]), 0)
                              for name, p in case.get("opening_positions", {}).items())
    fx = {case["reporting_asset"]: "1", **case.get("fx", {})}
    marks = dict(case.get("marks", {}))
    operations, seen = [], {}
    remaining = 0
    all_events = [None, *case["events"]]
    for step, event in enumerate(all_events):
        now = 0 if event is None else event["timestamp_ns"]
        if event is not None:
            kind = event["kind"]
            source = event.get("source_event_id", event["operation_id"])
            if kind == "fx":
                fx[event["asset"]] = event["reporting_per_unit"]
            elif kind == "mark":
                marks[event["instrument"]] = event["price"]
            elif kind in {"audit_failure", "precommit_failure", "proposal_rejected"}:
                # Native fault/admission hooks are exercised separately in Rust;
                # do not fabricate a financial event from an oracle control row.
                pass
            elif source in seen:
                operations.append(seen[source])
            else:
                payload, native_kind, resources, reservation = (), kind, (), None
                if kind == "capital_flow":
                    native_kind = "capital"
                    payload = (-1 if event["source"] == "OUTSIDE" else {"A": 0, "B": 1}[event["source"]],
                               -1 if event["destination"] == "OUTSIDE" else {"A": 0, "B": 1}[event["destination"]],
                               ids[event["asset"]], count(event["amount"], quanta[event["asset"]]))
                elif kind == "spot_fill":
                    payload = (0, ids[event["base"]], ids[event["quote"]], count(event["quantity"], quanta[event["base"]]))
                    if "release_reserved" in event:
                        remaining -= count(event["release_reserved"], quanta[event["quote"]])
                        reservation, resources = 1, ((ids[event["quote"]], remaining),) if remaining else ()
                elif kind == "linear_fill":
                    native_kind, payload = "position_fill", (0, symbols[event["instrument"]], int(Decimal(event["quantity"])))
                elif kind == "reserve":
                    remaining = count(event["amount"], quanta[event["asset"]])
                    payload, resources = (0, 1, 1, 1), ((ids[event["asset"]], remaining),)
                elif kind == "release":
                    payload, remaining = (1,), 0
                else:
                    native_kind = {"repay_principal": "repay", "recognize_receivable": "accrue_receivable", "pay_receivable": "settle_receivable"}.get(kind, kind)
                    payload = (0, ids[event["asset"]], count(event["amount"], quanta[event["asset"]]))
                fee = event.get("fee_amount", "0")
                fees = ((ids[event["fee_asset"]], count(fee, quanta[event["fee_asset"]]), 10000+step),) if Decimal(fee) else ()
                operation = FinancialOperation(step, 1000+step, native_kind, payload, now, now,
                    price=event.get("price", "0"), fees=fees, resources=resources, reservation_id=reservation)
                operations.append(operation)
                seen[source] = operation
        request = FinancialReplayRequest((0, 1) if shared_capital else (0,), currencies, tuple(operations), now,
            ids[case["reporting_asset"]], tuple(None if name not in fx else price(fx[name], now) for name in assets),
            instruments=instruments, opening_balances=tuple(opening), opening_positions=opening_positions,
            marks=tuple(None if name not in marks else price(marks[name], now) for name in profiles), retention="audit")
        yield request, assets, members


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["case_id"])
def test_actual_native_prefixes_match_independent_financial_state(case):
    reference = verify_case(case)
    pack = PACKS[case["case_id"]]
    for expected, (request, assets, members) in zip(reference, native_prefixes(case)):
        result = run_financial_replay(request)
        rows = dict(zip(map(tuple, result.balance_keys.reshape(-1, 2)), result.balance_counts.reshape(-1, 7)))
        for i, asset in enumerate(assets):
            totals = sum((rows.get((member, i), np.zeros(7, dtype=np.int64)) for member in members), start=np.zeros(7, dtype=np.int64))
            quantum = pack["posting_quantum"][asset]
            values = {"assets": int(totals[0])+int(totals[1])+int(totals[2]), "reserved": int(totals[1]),
                      "available": int(totals[0]), "principal": int(totals[3]), "interest": int(totals[4]),
                      "receivable": int(totals[5]), "payable": int(totals[6])}
            for field, actual in values.items():
                assert actual == count(str(expected.get(field, {}).get(asset, 0)), quantum), (case["case_id"], expected["operation_id"], field, asset)
        account_nav = dict(zip(result.account_ids.tolist(), zip(result.account_nav.tolist(), result.account_nav_valid.tolist())))
        selected = [account_nav[member] for member in members]
        actual_nav = sum(value for value, valid in selected) if all(valid for _, valid in selected) else None
        if expected["nav"] is None:
            assert actual_nav is None
        else:
            assert actual_nav == pytest.approx(float(expected["nav"]), abs=1e-9, rel=1e-12)


def request(operations=(), **kwargs):
    base = FinancialReplayRequest((0,), (FinancialCurrency("0.01"), FinancialCurrency("0.001")), tuple(operations),
        100, 0, (price(1, 100), price(100, 100)), opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),))
    return replace(base, **kwargs)


def test_native_retention_owned_buffers_and_failure_prefix():
    fill = FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 10), 1, 1, price="100")
    rows = [run_financial_replay(request([fill], retention=level)) for level in ("score", "compact", "audit")]
    assert [row.nav for row in rows] == [100, 100, 100]
    assert [row.audit_posting_rows for row in rows[:2]] == [0, 0]
    assert rows[2].audit_posting_rows > 0
    for row in rows:
        np.testing.assert_array_equal(row.balance_counts, rows[0].balance_counts)
        with pytest.raises(ValueError):
            row.balance_counts.setflags(write=True)
    bad = replace(fill, operation_id=2, source_event_id=2, kind="repay", payload=(0, 0, 1), price="0", economic_at=2, available_at=2)
    with pytest.raises(ValueError) as caught:
        run_financial_replay(request([fill, bad]))
    partial = caught.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE" and partial.last_committed_operation == 1
    assert partial.accepted_operations == 1 and partial.duplicate_operations is None
    np.testing.assert_array_equal(partial.balance_counts, rows[0].balance_counts)


@pytest.mark.parametrize("field,value", [("operation_id", True), ("source_event_id", -1), ("revision", -1), ("economic_at", True)])
def test_typed_request_rejects_ambiguous_ids(field, value):
    operation = FinancialOperation(1, 1, "fee", (0,), 1, 1)
    with pytest.raises((TypeError, ValueError, OverflowError)):
        run_financial_replay(request([replace(operation, **{field: value})]))
