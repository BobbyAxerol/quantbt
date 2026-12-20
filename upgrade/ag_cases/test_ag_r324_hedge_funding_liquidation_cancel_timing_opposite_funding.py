"""AG324 independent audit: Hedge funding liquidation — canceling a reducing
order on one side (`long`) while the opposite side (`short`) has a concurrent
funding payment on the same clock, shifting cancel effective time around the
mandate clock (`cancel_at in (12, 13, 14)`) with delayed ACK receipt, checking
released side, exact bills, IM/MM/shortfall, and shared cash after IOC.

Hypotheses:
  - H1 [ENGINE] (new, 12 cases): cancel_at in (12, 13, 14),
    pay_rate in ("0.01", "-0.01"), cut in (13, 16).
    Verifies cancel effectiveness gates mandate 301 execution, exact short-side
    funding bill (`+600` or `-600`), IM/MM/shortfall, shared wallet, and cold
    restore parity.
  - H2 [ENGINE] (regression, 4 cases): `test_side_funding_and_actual_reductions`
    (1) + `test_maintenance_waits_for_same_side_cancel_to_be_effective` (2) +
    `test_maintenance_reduces_only_the_authorized_side` (`short-buys-ask`, 1).
  - H3 [GUARD] (new, 1 case): single-field mutation on `maintenance_shortfall`
    caught by comparator.

Seed: 20261324.
Route: native Q121 hedge lifecycle + funding + maintenance (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import funding_entitlement_by_side
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_hedge_funding_liquidation import (
    _assert_funded_book,
    _funded_case,
    _ledger,
    _maintenance_case,
    _risk,
    run_hedge,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261324


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cash", "ioc_filled", "short_bill", "gross_exposure", "maintenance_shortfall"):
        if got[k] != exp[k]:
            return k
    return None


def _cancel_plus_short_funding(cancel_at: int, pay_rate: str, horizon: int = 40):
    working_id = 302
    working = _command(working_id, 11, 0, -1, 1, 100, reduce_only=True)
    req = _maintenance_case(
        "long",
        -1,
        65,
        60,
        at=15,
        horizon=horizon,
        feedback=3,
        commands=(working, cancel(303, working_id, cancel_at)),
        sides=((working_id, "long"),),
    )
    f = req.financial
    # Add short-side funding fixing at t=11 and payment effective at t=15 (received at t=21)
    fix_s = funding_entitlement_by_side(
        _event(511, 11, "funding_entitlement", (0, 0, 97), reference="100"), "short"
    )
    pay_s = replace(
        _event(512, 15, "funding_payment", (511,), rate=pay_rate, received=21, causes=(511,)),
        source_id=1_000_512,
        source_sequence=0,
    )
    evs = tuple(e for e in (*f.carry_bundle.events, fix_s, pay_s) if e.available_at <= horizon)
    return replace(req, financial=replace(f, carry_bundle=CarryBundle(evs)))


@pytest.mark.parametrize("cancel_at", [12, 13, 14])
@pytest.mark.parametrize("pay_rate", ["0.01", "-0.01"])
@pytest.mark.parametrize("cut", [13, 16])
def test_ag324_h1_cancel_timing_with_opposite_side_funding_restore(
    request, cancel_at: int, pay_rate: str, cut: int
):
    full = _cancel_plus_short_funding(cancel_at, pay_rate, horizon=40)
    direct = run_hedge(full)
    # Cold restore check
    prefix = _cancel_plus_short_funding(cancel_at, pay_rate, horizon=cut)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema="qbt.ag324.v1", caller_state=b"v1")
    cold, state = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="qbt.ag324.v1"
    )
    assert state == b"v1"
    with cold:
        cold.append(full, expected_generation=0)
        _advance(cold)
        restored = cold.result(finalize=True)
    assert _ledger(restored) == _ledger(direct)
    assert _risk(restored) == _risk(direct)

    # Short side has -6 lots @ ref 100 -> rate=+0.01 credits +600; rate=-0.01 debits -600.
    short_bill = 600 if pay_rate == "0.01" else -600
    # Cancel latency is 2? (12 effective before 15, 14 effective after 15; verify 13!).
    # Wait: test_maintenance_waits_for_same_side_cancel_to_be_effective showed 12 -> 2700, 14 -> 9800.
    # So cancel_latency = 2 ns: 12+2=14 < 15 (fills!), 13+2=15 == 15 (after or tie!), 14+2=16 > 15 (no fill!).
    ioc_filled = any(r["order_id"] == 301 for r in fills(direct))
    exp_cash = (2700 if ioc_filled else 9800) + short_bill
    exp_gross = 840 if ioc_filled else 960
    exp_nav = (7 if ioc_filled else -2) + short_bill / 100.0
    exp_mm = exp_gross / 100.0
    exp_sf = round(max(0.0, exp_mm - exp_nav), 6)

    got_risk = _risk(direct)
    got = {
        "cash": int(_ledger(direct)[0][0]),
        "ioc_filled": ioc_filled,
        "short_bill": short_bill,
        "gross_exposure": float(got_risk[1]),
        "maintenance_shortfall": round(float(got_risk[4]), 6),
    }
    exp = {
        "cash": exp_cash,
        "ioc_filled": cancel_at <= 13,
        "short_bill": short_bill,
        "gross_exposure": float(exp_gross),
        "maintenance_shortfall": exp_sf,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["maintenance_shortfall"] += 0.5
    assert _first_diff(bad, exp) == "maintenance_shortfall"

    _record(
        {
            "round": "AG324",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cancel_at": cancel_at, "pay_rate": pay_rate, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


def test_ag324_h2_reg_side_funding_book(request):
    _assert_funded_book(run_hedge(_funded_case()))
    _record({"round": "AG324", "test_id": request.node.nodeid, "hypothesis": "H2", "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"case": "funded_book"}})


@pytest.mark.parametrize("cancel_at,exp_cash", [(12, 2700), (14, 9800)])
def test_ag324_h2_reg_cancel_waits_for_effective(request, cancel_at: int, exp_cash: int):
    working = _command(302, 11, 0, -1, 1, 100, reduce_only=True)
    res = run_hedge(_maintenance_case("long", -1, 65, 60, at=15, commands=(working, cancel(303, 302, cancel_at)), sides=((302, "long"),)))
    assert _ledger(res)[0] == (exp_cash, 0, 0, 0)
    _record({"round": "AG324", "test_id": request.node.nodeid, "hypothesis": "H2", "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"cancel_at": cancel_at}})


def test_ag324_h2_reg_short_buys_ask(request):
    res = run_hedge(_maintenance_case("short", 1, 55, 60))
    assert _ledger(res) == ((20700, 0, 0, 0), {"long": (10, 100.0, 0), "short": (-4, 110.0, 11000)})
    _record({"round": "AG324", "test_id": request.node.nodeid, "hypothesis": "H2", "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"case": "short_buys_ask"}})


def test_ag324_h3_comparator_catches_shortfall_mutation(request):
    exp = {"cash": 3300, "ioc_filled": True, "short_bill": 600, "gross_exposure": 840.0, "maintenance_shortfall": 0.0}
    bad = deepcopy(exp)
    bad["maintenance_shortfall"] = 1.4
    assert _first_diff(bad, exp) == "maintenance_shortfall"
    _record({"round": "AG324", "test_id": request.node.nodeid, "hypothesis": "H3", "kind": "new", "tag": "GUARD", "seed": SEED})
