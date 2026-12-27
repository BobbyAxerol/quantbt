"""AG558. bar1m funding episode delay inversion."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close

from tests.q12116.test_oma_bar1m_active_maintenance import C2, C3, END, ENTRY, RECEIPT
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    opening_operation,
    with_later_fixing,
)
from tests.q12116.test_oma_bar1m_intraminute_funding import SCHEMA, Actor, execute, market, request as make_request

SEED = 20261558


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG558",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("entry_after_entitlement", [False, True])
@pytest.mark.parametrize("delay_order", ["bill_first", "fix_first"])
@pytest.mark.parametrize("cut_shift", [1, 6])
def test_ag558_h1a_funding_episode_receipt_delay_inversion(
    request, feedback, entry_after_entitlement: bool, delay_order: str, cut_shift: int
):
    if delay_order == "bill_first":
        fixing_at = RECEIPT + 6
        inputs = with_later_fixing(market(entry_after_entitlement=entry_after_entitlement), fixing_at)
    else:
        fixing_at = RECEIPT
        inputs = with_later_fixing(market(entry_after_entitlement=entry_after_entitlement, payment_received=RECEIPT + 6), fixing_at)
    cutoff = RECEIPT + cut_shift
    prepared = prepare_bar1m_close(make_request(), inputs, feedback_policy=feedback)
    result, views = execute(inputs, feedback)
    (funded,) = episodes(result)
    assert_cash_custody(result, [funded])
    exp_lots = 0 if entry_after_entitlement else 10
    exp_amt = 0 if entry_after_entitlement else -2
    got = {
        "eligible_lots": int(funded["eligible_lots"]),
        "amount_count": int(funded["amount_count"]),
        "opening_matches": funded["opening_operation_id"] == (None if entry_after_entitlement else opening_operation(result, ENTRY)),
        "fixing_recv": int(funded["fixing"]["source_received_at"]),
    }
    exp = {
        "eligible_lots": exp_lots,
        "amount_count": exp_amt,
        "opening_matches": True,
        "fixing_recv": fixing_at,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert episodes(warm.result(finalize=True)) == [funded]
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        rest = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(rest)
        assert episodes(cold.result(finalize=True)) == [funded]

    mut = deepcopy(got)
    mut["amount_count"] += 1
    assert _first_diff(mut, exp) == "root.amount_count"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "entry_after": entry_after_entitlement, "delay_order": delay_order, "cut_shift": cut_shift},
        "clock": {"fixing_at": fixing_at, "cutoff": cutoff, "c3": C3},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.amount_count"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("entry_after_entitlement", [False, True])
def test_ag558_h1b_bill_delay_keeps_fixing_lots_invariant(request, feedback, entry_after_entitlement: bool):
    i_a = with_later_fixing(market(entry_after_entitlement=entry_after_entitlement, payment_received=RECEIPT + 6), RECEIPT)
    i_b = with_later_fixing(market(entry_after_entitlement=entry_after_entitlement, payment_received=RECEIPT + 9), RECEIPT)
    assert i_a != i_b
    r_a, _ = execute(i_a, feedback)
    r_b, _ = execute(i_b, feedback)
    (fa,) = episodes(r_a)
    (fb,) = episodes(r_b)
    got_a = {"lots": int(fa["eligible_lots"]), "amt": int(fa["amount_count"])}
    got_b = {"lots": int(fb["eligible_lots"]), "amt": int(fb["amount_count"])}
    assert _first_diff(got_a, got_b) is None
    mut = deepcopy(got_a)
    mut["amt"] += 1
    assert _first_diff(mut, got_b) == "root.amt"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback), "entry_after": entry_after_entitlement},
        "clock": {"payment_received": [RECEIPT + 6, RECEIPT + 9]},
        "got": got_a,
        "exp": got_b,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.amt"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag558_h2_regression_late_fixing(request, feedback):
    fixing_at = RECEIPT + 6
    inputs = with_later_fixing(market(), fixing_at)
    result, _ = execute(inputs, feedback)
    (funded,) = episodes(result)
    assert (funded["eligible_lots"], funded["amount_count"]) == (10, -2)
    assert funded["fixing"]["source_received_at"] == fixing_at
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"regression": "test_late_fixing_holds_both_fill_and_funding_reports_until_received"},
        "got": {"lots": int(funded["eligible_lots"]), "amt": int(funded["amount_count"])},
        "exp": {"lots": 10, "amt": -2},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("drop_cap", [True, False])
def test_ag558_h3_missing_capability_guard(request, monkeypatch, drop_cap: bool):
    feedback = FEEDBACK_POLICIES[0]
    fixing_at = RECEIPT + 6
    prepared = prepare_bar1m_close(make_request(), with_later_fixing(market(), fixing_at), feedback_policy=feedback)
    err_type = None
    cap_present = None
    if drop_cap:
        handshake = prepared.request.handshake
        pred = replace(handshake, required_capabilities=tuple(c for c in handshake.required_capabilities if c != BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY))
        monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(pred)))
        with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY}") as exc:
            Bar1MCloseStreamV1(prepared, horizon=C2)
        err_type = type(exc.value).__name__
        cap_present = False
    else:
        ctrl = prepare_bar1m_close(make_request(), with_later_fixing(market(payment_received=fixing_at), fixing_at), feedback_policy=feedback)
        cap_present = BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY in ctrl.request.handshake.required_capabilities
        assert not cap_present
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"drop_cap": drop_cap},
        "clock": {"guard": "BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY"},
        "got": {"cap_present": cap_present, "error_type": err_type},
        "exp": {"cap_present": False, "error_type": "ContractError" if drop_cap else None},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": drop_cap},
    })
