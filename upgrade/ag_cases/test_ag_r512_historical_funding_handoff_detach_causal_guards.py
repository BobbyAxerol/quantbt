"""AG512. Delayed entitlement across a funding handoff."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from tests.q12116.test_historical_funding_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _actions,
    _balances,
    _causal_tape,
    _client_views,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    at_horizon,
    config,
    funding_suffix,
    historical_requests,
    historical_tape,
    reference,
    submitted_clocks,
    with_financial,
)

SEED = 20261512


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize(
    "cut,economic_at,predeclared",
    [(23, 3, False), (23, 3, True), (8, 8, False)],
)
def test_ag512_h1a_delayed_entitlement_after_detach(
    request, cross: bool, cut: int, economic_at: int, predeclared: bool
):
    prior, root, tail, whole, plan = historical_requests(
        cut, cross, economic_at=economic_at, predeclared=predeclared
    )
    views, expected = reference(whole, plan, cut)
    assert not any(row["account"] == 0 and row["lots"] for row in _rows(prior, "account.terminal_positions"))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == int(cut == 8)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    entitlement, = _rows(result, "carry.entitlements")
    payment, = _rows(result, "carry.funding_payments")
    assert (entitlement["lots"], payment["amount"], payment["revision"]) == (1, -2, 1)
    assert _balances(result) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert [row["completion"]["terminal_at_ns"] for row in _actions(result).values()] == [33, 31]
    assert _metrics(result) == _metrics(expected)
    assert submitted_clocks(result, {1001, 1002, 1003}) == submitted_clocks(expected, {1001, 1002, 1003})
    _record(
        {
            "round": "AG512",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "cut": cut, "economic_at": economic_at, "predeclared": predeclared},
            "clock": {"cut": cut, "economic_at": economic_at, "available_at": 25},
            "currency": "minor_units_int",
            "got": {
                "entitlement_lots": int(entitlement["lots"]),
                "payment_amount": int(payment["amount"]),
                "revision": int(payment["revision"]),
            },
            "exp": {"entitlement_lots": 1, "payment_amount": -2, "revision": 1},
        }
    )


@pytest.mark.parametrize("hedge", [False, True], ids=["net-fx-correction", "hedge-long"])
@pytest.mark.parametrize("caused,lots", [(True, 5), (False, 3)])
def test_ag512_h1b_causal_fixing_two_stage_restore_and_mutation(
    request, hedge: bool, caused: bool, lots: int
):
    def req(horizon, *, availability=7):
        return _causal_tape(horizon, availability=availability, caused=caused, hedge=hedge)

    prefix, paid, final = (req(h) for h in (6, 8, 10))
    schema = "test.ag512.causal"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        before = owner.checkpoint(caller_schema=schema, caller_state=b"pre")
        owner.append(paid, expected_generation=0)
        assert owner.advance_orders() is None
    cold, st = NativeFinancialStreamSessionV2.restore(
        prefix, before, expected_sha256=sha256(before).hexdigest(), caller_schema=schema
    )
    with cold:
        assert st == b"pre"
        cold.append(paid, expected_generation=0)
        assert cold.advance_orders() is None
        after = cold.checkpoint(caller_schema=schema, caller_state=b"paid")
    resumed, st = NativeFinancialStreamSessionV2.restore(
        prefix, after, expected_sha256=sha256(after).hexdigest(), caller_schema=schema
    )
    with resumed:
        assert st == b"paid"
        resumed.append(final, expected_generation=1)
        assert resumed.advance_orders() is None
        cold_final = resumed.result(finalize=True)

    imm = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req(10, availability=5)
    )
    revision = 0 if hedge else 1
    exp_amount = -lots * (1 + revision)
    for res in (imm, cold_final):
        pay, = _rows(res, "carry.funding_payments")
        assert int(pay["amount"]) == exp_amount
        assert int(pay["revision"]) == revision
    got_wallet, = _rows(cold_final, "account.terminal_balances")
    exp_avail = 1000 + exp_amount
    assert int(got_wallet["available"]) == exp_avail
    mutated = deepcopy([exp_amount, revision])
    mutated[0] -= 1
    diff = _first_diff(mutated, [exp_amount, revision])
    assert diff
    _record(
        {
            "round": "AG512",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"hedge": hedge, "caused": caused, "lots": lots},
            "clock": {"fixing_econ": 5, "fixing_avail_late": 7, "payment": 8},
            "currency": "minor_units_int",
            "got": {"amount": exp_amount, "revision": revision, "wallet_avail": int(got_wallet["available"]), "mutation_diff": diff},
            "exp": {"amount": exp_amount, "revision": revision, "wallet_avail": exp_avail},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag512_h2_regression_two_detachments(request, cross: bool):
    first_cut, second_cut = 8, 23
    source, whole, plan = historical_tape(first_cut, cross, economic_at=8, predeclared=True)
    initial = _first_owner(source, plan).with_action_fx_basis((source,))
    first_suffix = funding_suffix(initial, at_horizon(whole, second_cut), first_cut)
    with NativeFinancialStreamSessionV2(first_suffix, **config(initial, plan)) as owner:
        _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first_suffix,))
    final_suffix = funding_suffix(middle, whole, second_cut)
    with NativeFinancialStreamSessionV2(final_suffix, **config(middle, plan)) as owner:
        _client_views(owner)
        res = owner.result(finalize=True).with_action_fx_basis((final_suffix,))
    _, expected = reference(whole, plan, first_cut)
    assert _balances(res) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    entitlement, = _rows(res, "carry.entitlements")
    assert int(entitlement["lots"]) == 1
    _record(
        {
            "round": "AG512",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross},
            "clock": {"first_cut": 8, "second_cut": 23},
            "currency": "minor_units_int",
            "got": {"entitlement_lots": int(entitlement["lots"])},
            "exp": {"entitlement_lots": 1},
        }
    )


@pytest.mark.parametrize("guard", ["unproved_same_clock", "payment_predates_fixing"])
def test_ag512_h3_guard_causal_and_clock(request, guard: str):
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    if guard == "unproved_same_clock":
        req = _causal_tape(10, availability=7, caused=True, hedge=False, unproved=True)
        with pytest.raises(ValueError, match="proved same-clock causal history") as exc:
            ep.simulate(financial_request=req)
    else:
        typed = _causal_tape(8, availability=7, caused=True, hedge=False)
        carry = typed.financial.carry_bundle
        rows = tuple(
            replace(row, economic_at=4) if row.event_id == 202 else row
            for row in carry.events if row.event_id != 203
        )
        bad = with_financial(typed, replace(typed.financial, carry_bundle=replace(carry, events=rows)))
        with pytest.raises(ValueError, match="payment economic clock precedes its fixing") as exc:
            ep.simulate(financial_request=bad)
    _record(
        {
            "round": "AG512",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
