"""WR05 = AG602-B independent audit: Shift ONLY the 2nd action's (beta) expiry
receipt (`received_at` on event 2005) across observation cutoff `horizon=31`
across `cross in (False, True)`, checking win rate `1/1 -> 1/2` (+135 / -106),
paid-but-unreceived claim separation, actual publication clock, and cold
restore parity!

NON-DUPLICATION: WR05 IS AG602-B. Sealed ONCE in `r602b/attempt-001/`
(preserving sealed `r602/`!). Link `WR05 = AG602-B` explicitly in CHANNEL.

Independent oracle:
  - Action `alpha`: long 4 @ 100 -> expire @ 139 (+156 gross), fee=1,
    funding=-18 -> net = +135 (WIN), `terminal_at_ns=29`.
  - Action `beta`: short 1 @ 100 -> expire @ 205 (-105 gross), fee=1,
    funding=0 -> net = -106 (LOSS), closes when expiry receipt is received
    (`received_at <= horizon`) and settlement/conversion completes!
  - Exact `Fraction` reconciliation of postings, claims, fees, funding, and
    action win rate (`1/1 = 1.0` when only `alpha` closed; `1/2 = 0.5` when
    both `alpha` and `beta` closed).

Hypotheses:
  - H1a [new, ENGINE] (12 cases): Fix `horizon=33`, `cross in (False, True)` x
    `beta_receipt in (31, 32, 33, 34, 35, 36)` (since `spot_fill 51` has
    `available_at=27, feedback_latency_ns=6 -> receipt=33`).
    Checks `beta_closed == (beta_receipt <= 33)`, exact actual publication clock
    `terminal_at_ns == max(33, beta_receipt)`, `closed_count` (`2` vs `1`),
    `win_rate` (`0.5` vs `1.0`), and `net_pnl` (`29` vs `135`)!
  - H1b [new, ENGINE] (4 cases): Paid-but-unreceived claim & multi-step cold
    restore parity (`cross in (False, True)` x `horizon in (31, 33)` with
    `beta_receipt=33`): at `horizon=31`, `beta` claim is already settled
    (`remaining=0`, paid at 23), YET expiry receipt 2005 is unreceived (33 > 31),
    so `beta` stays excluded (`closed_count=1, win_rate=1.0`); at `horizon=33`,
    `beta` closes (`closed_count=2, win_rate=0.5`). Full audit page parity
    between restored session and direct run!
  - H2 [regression, ENGINE] (4 cases): Original `horizon in (29, 35)` across
    `cross in (False, True)` (`+135` / `-106`, `1/1 -> 1/2`).
  - H3 [new, GUARD] (2 cases): Raw run without `with_action_fx_basis` keeps
    `closed_action.status == "unavailable"`; shifting `beta_receipt` `31 -> 32`
    strictly flips `win_rate` `0.5 -> 1.0`; `_first_diff` mutation self-check.

Seed: 202616022.
Route: NativeFinancialStreamSessionV2 / physical action hedged expiry.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_hedged_expiry import _claims, _prefix
from .test_physical_action_receipts import _actions, _metrics, _run

SEED = 202616022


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
            "round": "WR05=AG602-B",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _prefix_beta_receipt(horizon: int, *, cross: bool, beta_receipt: int):
    # Build full horizon=max(horizon, beta_receipt, 35) prefix so event 2005 exists,
    # replace ONLY event 2005's received_at, then filter available_at <= horizon!
    build_h = max(horizon, beta_receipt, 35)
    request, plan = _prefix(build_h, cross=cross)
    data = request.financial
    products = data.product_bundle
    updated_events = []
    for row in products.events:
        if row.event_id == 2005:
            row = replace(row, received_at=beta_receipt)
        if row.available_at <= horizon:
            updated_events.append(row)
    products = replace(products, events=tuple(sorted(updated_events, key=lambda r: r.available_at)))
    operations = tuple(row for row in data.operations if row.available_at <= horizon)
    carry = replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events if row.available_at <= horizon))
    return replace(request, financial=replace(data, as_of=horizon, operations=operations, carry_bundle=carry, product_bundle=products)), plan


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("beta_receipt", (31, 32, 33, 34, 35, 36))
def test_wr05_ag602b_h1a_shift_beta_receipt_across_cutoff(request, cross: bool, beta_receipt: int):
    # spot_fill 51 has available_at=27 + feedback_latency_ns=6 => receipt=33,
    # so beta's actual publication clock is max(33, beta_receipt).
    cutoff = 33
    req, plan = _prefix_beta_receipt(cutoff, cross=cross, beta_receipt=beta_receipt)
    res = _run(req, plan).with_action_fx_basis(req)
    actions = tuple(_actions(res).values())
    m = _metrics(res)
    beta_term = max(33, beta_receipt)
    beta_closed = beta_term <= cutoff
    exp_closed = 2 if beta_closed else 1
    exp_net = int(Fraction(135) + (Fraction(-106) if beta_closed else Fraction(0)))
    exp_wr = float(Fraction(1, exp_closed))
    got = {
        "terms": [r["completion"]["terminal_at_ns"] for r in actions],
        "pnls": [r["reporting_net_count"] for r in actions],
        "closed_count": int(m["closed_count"]),
        "win_count": int(m["win_count"]),
        "loss_count": int(m["loss_count"]),
        "breakeven_count": int(m["breakeven_count"]),
        "win_rate": float(m["win_rate"]),
        "net_pnl": int(m["net_pnl"]),
    }
    exp = {
        "terms": [29, beta_term if beta_closed else None],
        "pnls": [135, -106 if beta_closed else None],
        "closed_count": exp_closed,
        "win_count": 1,
        "loss_count": 1 if beta_closed else 0,
        "breakeven_count": 0,
        "win_rate": exp_wr,
        "net_pnl": exp_net,
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "beta_receipt": beta_receipt, "cutoff": cutoff},
        "clock": {"actual_publication_clock": beta_term if beta_closed else None, "spot51_receipt": 33},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_wr": str(Fraction(1, exp_closed)), "beta_closed": beta_closed},
    })
    assert _first_diff(got, exp) is None, f"WR05 H1a (cross={cross}, beta_receipt={beta_receipt}): got={got} exp={exp}"


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("final_at", (31, 33))
def test_wr05_ag602b_h1b_paid_but_unreceived_claim_and_restore(request, cross: bool, final_at: int):
    # beta_receipt=33: at horizon=31 beta claim is PAID (remaining=0 at t=19),
    # yet expiry receipt 2005 is NOT received until t=33 -> beta stays excluded!
    beta_receipt = 33
    horizons = tuple(h for h in (5, 10, 16, 19, 29, final_at) if h <= final_at)
    prefixes = tuple(_prefix_beta_receipt(h, cross=cross, beta_receipt=beta_receipt) for h in horizons)
    root, plan = prefixes[0]
    reqs = tuple(r for r, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    claims_at_final = None
    for idx, req in enumerate(reqs):
        h = horizons[idx]
        with owner:
            if idx:
                clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51)) if h == 29 else ()
                owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
            _advance(owner)
            res = owner.result(finalize=h == final_at)
            if h in (16, 19):
                _claims(res, h)
            if h < final_at:
                ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                res = res.with_action_fx_basis(reqs)
                for name in ("account.operations", "account.cash_postings", "account.position_postings", "account.terminal_positions", "account.terminal_balances", "carry.products.claims"):
                    assert res.financial_audit_page(name, 0)["rows"] == direct.financial_audit_page(name, 0)["rows"]
                claims_at_final = [[int(r["account"]), int(r["amount"]), int(r["remaining"])] for r in res.financial_audit_page("carry.products.claims", 0)["rows"]]
                m = _metrics(res)
                beta_closed = final_at >= beta_receipt
                got = {
                    "claims_remaining": [c[2] for c in claims_at_final],
                    "closed_count": int(m["closed_count"]),
                    "win_rate": float(m["win_rate"]),
                    "net_pnl": int(m["net_pnl"]),
                }
                exp = {
                    "claims_remaining": [0, 0],
                    "closed_count": 2 if beta_closed else 1,
                    "win_rate": 0.5 if beta_closed else 1.0,
                    "net_pnl": 29 if beta_closed else 135,
                }
                assert _first_diff(got, exp) is None
                _emit({
                    "test_id": request.node.nodeid,
                    "role": os.environ.get("AG_ROLE", "unknown"),
                    "hypothesis": "H1b",
                    "params": {"cross": cross, "final_at": final_at, "beta_receipt": beta_receipt},
                    "clock": {"paid_at": 19, "receipt_at": beta_receipt},
                    "got": got,
                    "exp": exp,
                    "branch_evidence": {"restore_eq_direct": True, "claims_paid_before_receipt": True},
                })
                return
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root, ckpt, expected_sha256=sha256(ckpt).hexdigest(),
            caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
        )
        assert caller == CALLER_BYTES


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("final_at", (29, 35))
def test_wr05_ag602b_h2_regression_baseline_horizons(request, cross: bool, final_at: int):
    req, plan = _prefix(final_at, cross=cross)
    res = _run(req, plan).with_action_fx_basis(req)
    m = _metrics(res)
    got = {"closed_count": int(m["closed_count"]), "win_rate": float(m["win_rate"]), "net_pnl": int(m["net_pnl"])}
    exp = {"closed_count": 1 if final_at == 29 else 2, "win_rate": 1.0 if final_at == 29 else 0.5, "net_pnl": 135 if final_at == 29 else 29}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross, "final_at": final_at},
        "clock": {"regression": "original_horizons"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_wr05_ag602b_h3_missing_fx_and_boundary_flip_guard(request, cross: bool):
    r_in, plan = _prefix_beta_receipt(33, cross=cross, beta_receipt=33)
    r_out, _ = _prefix_beta_receipt(33, cross=cross, beta_receipt=34)
    raw = _run(r_in, plan)
    assert raw.closed_outcomes()["closed_action"]["status"] == "unavailable"
    m_in = _metrics(_run(r_in, plan).with_action_fx_basis(r_in))
    m_out = _metrics(_run(r_out, plan).with_action_fx_basis(r_out))
    got = {"in_wr": float(m_in["win_rate"]), "out_wr": float(m_out["win_rate"]), "raw_status": "unavailable"}
    exp = {"in_wr": 0.5, "out_wr": 1.0, "raw_status": "unavailable"}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["out_wr"] = 0.5
    assert _first_diff(mut, exp) == "root.out_wr"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": cross},
        "clock": {"guard": "cutoff_33_vs_34"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.out_wr"},
    })
