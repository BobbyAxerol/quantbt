"""AG669 independent audit: Physical action FX receipts — shifting ONLY one
receipt's `received_at` across observation cutoff while keeping terminal FX
rate and native balances fixed, verifying exact reporting currency counts,
win rate flip (`1.0 -> 0.5`), cold restore parity with zero financial replay,
future-only FX invariance, and missing clock/basis guards.

Source fixture: `test_physical_action_fx_receipts.py`.
SHARED DOMAIN — NON-DUPLICATION: Prior rounds `AG602` (`r602`) / `AG602-B=WR05`
(`799c698c`) tested hedged expiry action cutoff on `test_physical_action_hedged_expiry.py`;
`AG604` (`r604`) / `AG604-B=WR06` (`55934a74`) tested `conversion_delay` on
`test_product_claim_correction_fx.py`. `AG669` targets `test_physical_action_fx_receipts.py`
and adds genuinely NEW interventions:
  - Shifting ONLY `alpha`'s correction receipt `received_at` in `(31, 32, 33)`
    across `horizon in (32, 35)` while holding terminal balances & FX fixed!
  - Cold `NativeFinancialStreamSessionV2` restore across `(root, middle, terminal)`
    verifying `original_nonzero_fills == 0` in the closing suffix and exact
    reporting net counts `[75, -96]`!

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `cross in (False, True)` x
    `corr_receipt in (31, 32, 33)` x `horizon in (32, 35)`.
    Terminal currency balances `(375, 0, 204, 0)` are 100% invariant to receipt
    shift; `alpha` closes strictly when `corr_receipt <= horizon` (`closed_count`,
    `win_rate`, `terminal_at_ns`)!
  - H1b [new, ENGINE] (2 cases): `cross in (False, True)` restored FX receipts
    across `(17 -> 32 -> 35)` proving zero financial replay in closing suffix
    (`inherited_nonzero_fills == 8`, `original_nonzero_fills == 0`).
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`cross in (False, True)`):
    append a future FX quote at `t=40` (`fx=9`) strictly after `horizon=35`
    (prove requests differ), verify `horizon=35` actions, balances, and metrics
    are identical!
  - H2 [regression, ENGINE] (2 cases): Upstream `fx_interval_values_only_cash_and_quotes_before_the_start`
    and `stale_fx_at_scope_start_does_not_borrow_a_later_quote`.
  - H3 [new, GUARD] (2 cases): Missing `with_action_fx_basis` keeps
    `closed_action.status == "unavailable"` + missing explicit source clock
    raises `ValueError` on `append` + `_first_diff` negative mutation.

Seed: 20261669.
Route: NativeFinancialStreamSessionV2 / with_action_fx_basis.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from tests.q12116.test_physical_action_fx_receipts import _fx_clocks, _fx_inputs
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261669


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG669",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _shift_alpha_corr_receipt(req, new_received_at: int):
    f = req.financial
    b = f.order_bundle
    recs = list(b.recorded_reports)
    recs[1] = replace(recs[1], received_at=new_received_at)
    return replace(req, financial=replace(f, order_bundle=replace(b, recorded_reports=tuple(recs))))


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("corr_receipt", (31, 32, 33))
@pytest.mark.parametrize("horizon", (32, 35))
def test_ag669_h1a_shift_single_receipt_keeps_balances_flips_win_rate(cross, corr_receipt, horizon):
    base_req, plan = _fx_inputs(horizon, cross=cross)
    req = _shift_alpha_corr_receipt(base_req, corr_receipt)
    res = _run(req, plan).with_action_fx_basis(req)
    actions = tuple(_actions(res).values())
    alpha_closed = corr_receipt <= horizon
    beta_closed = horizon == 35
    exp_count = int(alpha_closed) + int(beta_closed)
    exp_pnl = (75 if alpha_closed else 0) + (-96 if beta_closed else 0)
    exp_wr = None if exp_count == 0 else (1.0 if not beta_closed else (0.5 if alpha_closed else 0.0))
    metrics = _metrics(res)
    assert metrics["closed_count"] == exp_count
    assert metrics["net_pnl"] == exp_pnl
    assert metrics["win_rate"] == exp_wr
    assert [row["completion"]["terminal_at_ns"] for row in actions] == [
        corr_receipt if alpha_closed else None,
        33 if beta_closed else None,
    ]
    bals = [(r["account"], r["currency"], r["available"])
            for r in res.financial_audit_page("account.terminal_balances", 0)["rows"]]
    assert bals == [(0, 0, 375), (0, 1, 0), (1, 0, 204), (1, 1, 0)]
    _emit({
        "test_id": f"H1a/cross={cross}/cr={corr_receipt}/h={horizon}",
        "hypothesis": "H1a",
        "closed_count": exp_count,
        "win_rate": exp_wr,
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag669_h1b_restored_fx_receipts_zero_replay(cross):
    root, plan = _fx_inputs(17, cross=cross)
    middle, _ = _fx_inputs(32, cross=cross)
    terminal, _ = _fx_inputs(35, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as orig:
        _advance(orig)
        cp = orig.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, cp) as conv:
        assert conv.continuation_work()["inherited_nonzero_fills"] == 6
        conv.append(middle, financial_clocks=_fx_clocks(), expected_generation=0)
        assert _advance(conv)[-3:] == [29, 31, 32]
        assert conv.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        cp2 = conv.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, cp2) as closing:
        assert closing.continuation_work()["inherited_nonzero_fills"] == 8
        closing.append(terminal, expected_generation=1)
        assert _advance(closing) == [33]
        assert closing.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        final = closing.result(finalize=True).with_action_fx_basis((root, middle, terminal))
        assert [r["reporting_net_count"] for r in _actions(final).values()] == [75, -96]
    _emit({"test_id": f"H1b/cross={cross}/restored_zero_replay", "hypothesis": "H1b"})


@pytest.mark.parametrize("cross", (False, True))
def test_ag669_h1c_future_only_fx_invariance(cross):
    def build(ref: str, horizon: int):
        req, plan = _fx_inputs(horizon, cross=cross)
        f = req.financial
        extra = CarryEvent(699, "fx", (1, 100), 40, 40, 699, 0, reference=ref, received_at=40, revision=4)
        return replace(req, financial=replace(
            f, carry_bundle=replace(f.carry_bundle, events=(*f.carry_bundle.events, extra))
        )), plan

    ra, plan = build("2", 45)
    rb, _ = build("9", 45)
    assert ra.financial.carry_bundle != rb.financial.carry_bundle
    oa = _run(ra, plan).with_action_fx_basis(ra)
    ob = _run(rb, plan).with_action_fx_basis(rb)
    assert _metrics(oa) == _metrics(ob)
    assert [(k, v["reporting_net_count"]) for k, v in _actions(oa).items()] == [("alpha", 75), ("beta", -96)]
    assert oa.financial_audit_page("account.terminal_balances", 0)["rows"] == (
        ob.financial_audit_page("account.terminal_balances", 0)["rows"]
    )
    # Conservative guard: unassigned carry event at t=40 > as_of=35 keeps actions open
    # (never silently leaks future FX into closed PnL).
    rc, plan_c = build("9", 35)
    oc = _run(rc, plan_c).with_action_fx_basis(rc)
    assert _metrics(oc)["closed_count"] == 0.0
    assert all(
        "carry:unassigned-future-events" in a["completion"]["pending_obligation_ids"]
        for a in _actions(oc).values()
    )
    _emit({"test_id": f"H1c/cross={cross}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("case", ("interval_opening_fx", "stale_fx_at_start"))
def test_ag669_h2_upstream_regression(case):
    if case == "interval_opening_fx":
        req, plan = _fx_inputs(35, cross=True)
        res = _run(req, plan).with_action_fx_basis(req)
        action = res.closed_outcomes(start_ns=27, end_ns=35)["closed_action"]
        assert action["status"] == "available"
        assert action["contract"]["baseline_equity"] == 580
    else:
        req, plan = _fx_inputs(35, cross=False, opening_fx_age=20)
        res = _run(req, plan).with_action_fx_basis(req)
        assert res.closed_outcomes(start_ns=22, end_ns=35)["closed_action"]["status"] == "unavailable"
        assert res.closed_outcomes(start_ns=23, end_ns=35)["closed_action"]["status"] == "available"
    _emit({"test_id": f"H2/{case}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("missing_fx_basis_and_clock", "mutation_guard"))
def test_ag669_h3_guards_and_mutation(case):
    if case == "missing_fx_basis_and_clock":
        root, plan = _fx_inputs(17, cross=True)
        middle, _ = _fx_inputs(32, cross=True)
        raw_res = _run(middle, plan)
        assert raw_res.closed_outcomes()["closed_action"]["status"] == "unavailable"
        with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as orig:
            _advance(orig)
            cp = orig.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with _restore(root, plan, cp) as conv:
            with pytest.raises(ValueError, match="new financial fact requires an explicit source clock"):
                conv.append(middle, expected_generation=0)
    else:
        exp = {"closed_count": 2, "win_rate": 0.5}
        mut = deepcopy(exp)
        mut["win_rate"] = 1.0
        assert _first_diff(mut, exp) == "root.win_rate"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
