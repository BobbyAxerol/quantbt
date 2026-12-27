"""AG353 independent audit: Physical action hedged expiry — isolates FX
observation reference (`ev 1004.reference`) from actual conversion price
(`op 50.price` / `op 51.price`), plus post-settlement FX `1007` with
`revision=5` at `t=28` (strictly after `t=23` and `t=27`, active for both
`final_at=29` and `final_at=35`). Splits restore at `t=25` between `op 50`
and `op 51`: `horizons = (5, 10, 16, 19, 25, 29, 35)` -> actual restore count
is `5` for `final_at=29` and `6` for `final_at=35`.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): cross in (False, True), final_at in (29, 35),
    fx_case in ("ref_only_1004", "price_only_50", "at_settlement_short", "post_only_1007_rev5").
    Verifies exact `reporting_net_counts`, `cash_a0`, `cash_a1`, `posting_50_q`,
    `posting_51_q`, `net_pnl`, `restore_count`, `t=25` split balances,
    changed/frozen request fields, full audit page parity, and real-`got` mutation.
  - H2 [regression, ENGINE] (2 cases): baseline `("3", "1")` at `final_at=35`
    (`cross in (False, True)`).
  - H3 [new, GUARD] (2 cases): corrupted checkpoint SHA-256 rejected on restore
    (`cross in (False, True)`).

Seed: 20261353.
Route: native Q121 NativeFinancialStreamSessionV2 (5/6 detached restores with t=25 split).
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
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_hedged_expiry import _claims, _prefix, _risk
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261353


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


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("final_at", [29, 35])
@pytest.mark.parametrize("fx_case", ["ref_only_1004", "price_only_50", "at_settlement_short", "post_only_1007_rev5"])
def test_ag353_h1_fx_post_vs_at_settlement_with_posting_identity(
    request, cross: bool, final_at: int, fx_case: str
):
    horizons = (5, 10, 16, 19, 25, 29, 35)
    raw_prefixes = tuple(_prefix(h, cross=cross) for h in horizons if h <= final_at)
    prefixes = []
    for req, pl in raw_prefixes:
        d = req.financial
        ops = d.operations
        cevs = d.carry_bundle.events
        if fx_case == "ref_only_1004":
            cevs = tuple(replace(e, reference="4") if e.event_id == 1004 else e for e in cevs)
        elif fx_case == "price_only_50":
            ops = tuple(replace(op, price="4") if op.operation_id == 50 else op for op in ops)
        elif fx_case == "at_settlement_short":
            ops = tuple(replace(op, price="2") if op.operation_id == 51 else op for op in ops)
        elif fx_case == "post_only_1007_rev5" and d.as_of >= 28:
            # Append a post-settlement FX observation (t=28 > t=23, t=27) with revision=5 (lineage after 1006 rev=4).
            fx_template = next(e for e in cevs if e.event_id == 1006)
            late_fx = replace(
                fx_template, event_id=1007, source_id=fx_template.source_id,
                source_sequence=fx_template.source_sequence + 1, revision=5,
                economic_at=28, available_at=28, received_at=28, reference="9",
            )
            cevs = (*cevs, late_fx)
        prefixes.append((replace(req, financial=replace(d, operations=ops, carry_bundle=CarryBundle(cevs))), pl))
    prefixes = tuple(prefixes)
    root, plan = prefixes[0]
    requests = tuple(req for req, _ in prefixes)
    final_d = requests[-1].financial
    assert next(o for o in final_d.operations if o.operation_id == 50).price == ("4" if fx_case == "price_only_50" else "3")
    assert next(o for o in final_d.operations if o.operation_id == 51).price == ("2" if fx_case == "at_settlement_short" else "1")
    assert next(e for e in final_d.carry_bundle.events if e.event_id == 1004).reference == ("4" if fx_case == "ref_only_1004" else "3")
    assert next(e for e in final_d.carry_bundle.events if e.event_id == 1006).reference == "1"
    assert any(e.event_id == 1007 and e.revision == 5 and e.economic_at == 28 and e.reference == "9" for e in final_d.carry_bundle.events) == (fx_case == "post_only_1007_rev5")

    long_delta = 112 if fx_case == "price_only_50" else 0
    short_delta = 95 if fx_case == "at_settlement_short" else 0
    exp_restores = 5 if final_at == 29 else 6
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    got = None
    restores = 0
    for idx, req in enumerate(requests):
        horizon = horizons[idx]
        with owner:
            if idx:
                if horizon == 25:
                    clocks = (FinancialInputClockV2(operation_id=50, source_id=50, source_sequence=0),)
                elif horizon == 29:
                    clocks = (FinancialInputClockV2(operation_id=51, source_id=51, source_sequence=0),)
                else:
                    clocks = ()
                owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
            _advance(owner)
            result = owner.result(finalize=horizon == final_at)
            if horizon == 5:
                _risk(result, cross)
            if horizon in (16, 19):
                _claims(result, horizon)
            if horizon == 25:
                ops_25 = [o["operation_id"] for o in result.financial_audit_page("account.operations", 0)["rows"]]
                tb_25 = {(r["account"], r["currency"]): int(r["available"]) for r in result.financial_audit_page("account.terminal_balances", 0)["rows"]}
                assert 50 in ops_25 and 51 not in ops_25
                assert tb_25[(0, 0)] == 1335 + long_delta
                assert tb_25[(1, 0)] == 1000
            if horizon < final_at:
                ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                result = result.with_action_fx_basis(requests)
                for name in (
                    "account.operations", "account.cash_postings", "account.position_postings",
                    "account.terminal_positions", "account.terminal_balances", "carry.products.claims",
                ):
                    assert result.financial_audit_page(name, 0)["rows"] == direct.financial_audit_page(name, 0)["rows"]
                actions = tuple(_actions(result).values())
                m = _metrics(result)
                tb = {
                    (r["account"], r["currency"]): int(r["available"])
                    for r in result.financial_audit_page("account.terminal_balances", 0)["rows"]
                }
                cp = result.financial_audit_page("account.cash_postings", 0)["rows"]
                p50 = [r["after_count"] - r["before_count"] for r in cp if r["operation_id"] == 50 and r["currency"] == 0 and r["after_count"] - r["before_count"] > 0]
                p51 = [r["after_count"] - r["before_count"] for r in cp if r["operation_id"] == 51 and r["currency"] == 0 and r["after_count"] - r["before_count"] > 0]
                got = {
                    "closed_count": int(m["closed_count"]),
                    "net_pnl": int(m["net_pnl"]),
                    "reporting_net_counts": [r["reporting_net_count"] for r in actions],
                    "cash_a0": tb[(0, 0)],
                    "cash_a1": tb[(1, 0)],
                    "posting_50_q": p50,
                    "posting_51_q": p51,
                    "restore_count": restores,
                }
        if horizon < final_at:
            owner, caller = NativeFinancialStreamSessionV2.restore(
                root, ckpt, expected_sha256=sha256(ckpt).hexdigest(),
                caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
            )
            assert caller == CALLER_BYTES
            restores += 1

    exp = (
        {
            "closed_count": 1,
            "net_pnl": 135 + long_delta,
            "reporting_net_counts": [135 + long_delta, None],
            "cash_a0": 1335 + long_delta,
            "cash_a1": 1094 + short_delta,
            "posting_50_q": [336 + long_delta],
            "posting_51_q": [95 + short_delta],
            "restore_count": exp_restores,
        }
        if final_at == 29
        else {
            "closed_count": 2,
            "net_pnl": 29 + long_delta + short_delta,
            "reporting_net_counts": [135 + long_delta, -106 + short_delta],
            "cash_a0": 1335 + long_delta,
            "cash_a1": 1094 + short_delta,
            "posting_50_q": [336 + long_delta],
            "posting_51_q": [95 + short_delta],
            "restore_count": exp_restores,
        }
    )
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["posting_50_q"] = [bad["posting_50_q"][0] + 1]
    assert _first_diff(bad, exp) == "posting_50_q"

    _record(
        {
            "round": "AG353",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "final_at": final_at, "fx_case": fx_case},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag353_h2_reg_baseline_hedged_expiry(request, cross: bool):
    req, plan = _prefix(35, cross=cross)
    m = _metrics(_run(req, plan).with_action_fx_basis(req))
    assert [m[k] for k in ("closed_count", "net_pnl", "allocated_fee", "allocated_funding_cost", "win_rate")] == [2, 29, 2, 18, 0.5]
    _record(
        {
            "round": "AG353",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag353_h3_corrupt_checkpoint_sha_rejected(request, cross: bool):
    root, plan = _prefix(5, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        NativeFinancialStreamSessionV2.restore(
            root, ckpt, expected_sha256="a" * 64, caller_schema=CALLER_SCHEMA,
            execution_source="recorded_reports", outcome_plan=plan,
        )
    _record(
        {
            "round": "AG353",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cross": cross},
            "expected": "ValueError",
        }
    )
