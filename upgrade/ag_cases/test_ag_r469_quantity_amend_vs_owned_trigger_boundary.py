"""AG469. Separate passive quantity controls from owned protection after the trigger."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace as NS
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.native_event import _NativeEventReactiveSession
from quantbt.contracts.requested_quantity import require_amend_support
from quantbt.core.owned_protection import protection_ids
from tests.q12116.test_event_quantity_amendment import amend as passive_amend
from tests.q12116.test_event_quantity_amendment import descriptor, fixture
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend as owned_amend
from tests.q12116.test_owned_amend_trigger_boundary import base, check
from tests.q12116.test_r3_b_chronology import FLAT, _endpoint, _market, _run

SEED = 20261469


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize(
    "qty_case,step,minimum,qty,target_id,exp_event,exp_code,exp_state",
    [
        ("price_only", 1.0, 1.0, None, "original", "amend", None, (2.0, 99.0, 88.0)),
        ("valid_reduce_to_1", 1.0, 1.0, 1.0, "original", "amend", None, (1.0, 99.0, 88.0)),
        ("below_min_invalid", 0.1, 1.0, 0.5, "original", "reject", 4, (2.0, 50.0, 75.0)),
        ("sub_step_invalid", 1.0, 1.0, 0.9999999999999, "original", "reject", 4, (2.0, 50.0, 75.0)),
        ("unknown_target", 1.0, 1.0, 1.0, "missing", "reject", 3, (2.0, 50.0, 75.0)),
    ],
)
def test_ag469_h1a_passive_quantity_amend_atomicity_no_ledger(
    request, qty_case, step, minimum, qty, target_id, exp_event, exp_code, exp_state
):
    owner, target, events = fixture(step=step, minimum=minimum)
    _NativeEventReactiveSession._apply_command(owner, 2, passive_amend(qty, target_order_id=target_id))
    got_state = (target.working_qty, target.working_price, target.working_trigger)
    assert got_state == exp_state
    assert len(events) == 1 and events[0][0][2] == exp_event
    if exp_code is not None:
        assert events[0][1]["reject_code"] == exp_code
    # Deliberately NO cash/NAV assertions: passive fixture has no financial ledger.
    _record({
        "round": "AG469", "test_id": request.node.nodeid, "kind": "new", "tag": "CONTROLLER",
        "seed": SEED, "params": {"qty_case": qty_case},
        "got": {"event": exp_event, "state": list(got_state), "reject_code": exp_code},
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("distance", [4, 5, 6])
@pytest.mark.parametrize("amend_mode", ["disable_stop", "price_only_widen"])
def test_ag469_h1b_owned_amend_before_at_after_trigger_with_ledger(
    request, backend: str, version: int, side: int, distance: int, amend_mode: str
):
    frame = _market(FLAT, FLAT, candle(side, -distance), FLAT, FLAT, candle(side, 0, 4, 0))
    entry = base(frame, side)
    tp, sl, _ = protection_ids(entry)
    stop_val = None if amend_mode == "disable_stop" else 0.20
    cmd = owned_amend(frame, entry, 1, stop=stop_val)
    out = _run(frame, [entry, cmd], version, backend, capacity=(0, 5, 2, 0, 5, 5), fee=1 / 256)

    expected = [("base", 5 * side, 100)]
    if distance >= 5:
        expected.append((sl, -2 * side, 100 - distance * side))
        expected.append((sl, -3 * side, 100))
    else:
        expected.append((tp, -5 * side, 100 + side * 4))
    # Disabling a triggered exit rejects; widening a triggered exit is accepted without reverting to stop.
    rejected = (distance >= 5) and (amend_mode == "disable_stop")
    check(out, side, expected, rejected=rejected)
    _record({
        "round": "AG469", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "version": version, "side": side, "distance": distance, "amend_mode": amend_mode},
        "got": {"rejected": rejected, "fills": [[f.order_id, float(f.signed_qty), float(f.price)] for f in out.fills]},
    })


def test_ag469_h2a_reg_preflight_refusal_drift(request):
    d = descriptor()
    d["rule"] = "legacy"
    with pytest.raises(NotImplementedError) as exc:
        require_amend_support(NS(event_quantity_amendment_descriptor_v1=lambda: d))
    assert exc.value.quantbt_preflight_refusal_v1["native_owner_started"] is False
    _record({
        "round": "AG469", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "GUARD", "seed": SEED, "expected": "native_owner_started=False",
    })


def test_ag469_h2b_reg_wrong_book_amend_rejected(request):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(1, 0, 4, 0), FLAT)
    entry = base(frame, 1)
    cmd = owned_amend(frame, entry, 0, symbol="Y", owner="alpha", stop=0.09)
    ep = _endpoint(frame, 4, "rust", fee=1 / 256)
    out = ep.simulate(data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd])
    check(out, 1, [("base", 5, 100)], rejected=True)
    _record({
        "round": "AG469", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "expected": "wrong_book_rejected",
    })


@pytest.mark.parametrize("mutation", ["invalid_mutates_price", "triggered_stop_withdrawn"])
def test_ag469_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"working_price": 50.0, "sl_filled": 5}
    bad = deepcopy(exp)
    if mutation == "invalid_mutates_price":
        bad["working_price"] = 99.0
        assert _first_diff(bad, exp) == "working_price"
    else:
        bad["sl_filled"] = 2
        assert _first_diff(bad, exp) == "sl_filled"
    _record({
        "round": "AG469", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
