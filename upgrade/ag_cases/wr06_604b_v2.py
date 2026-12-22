"""WR06 = AG604-B independent audit: Shift `conversion_delay` before/at/after
observation cutoff `horizon=37` across `cross in (False, True)` and
`hedged in (False, True)`, reconciling FX per action across two currencies,
blocking missing FX basis, verifying zero future mark leak, and excluding
incomplete actions from the win-rate denominator!

NON-DUPLICATION: WR06 IS AG604-B. Sealed ONCE in `r604b/attempt-001/`
(preserving sealed `r604/`!). Link `WR06 = AG604-B` explicitly in CHANNEL.

Independent oracle (exact `Fraction`):
  - Action `alpha`: closes at `33 + conversion_delay`, reporting_net=+171 (WIN),
    fx_basis fee=9, funding=-5.
  - Action `beta`: closes at `35 + conversion_delay`, reporting_net=-109 (hedged)
    or -93 (unhedged) (LOSS), fx_basis fee=1, funding=+6 (hedged) or -6 (unhedged).
  - At cutoff `horizon=37`:
    - `delay in (0, 2)`: BOTH closed -> `closed_count=2, win_rate=1/2=0.5`.
    - `delay=3`: `alpha@36` closed, `beta@38 > 37` incomplete -> `closed_count=1, win_rate=1/1=1.0`.
    - `delay=5`: `alpha@38 > 37`, `beta@40 > 37` BOTH incomplete -> `closed_count=0, win_rate=None (undefined)`.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `cross in (False, True)` x
    `hedged in (False, True)` x `conversion_delay in (0, 2, 3, 5)` at `horizon=37`.
    Checks per-action FX counts, claims, balances, closed_count, win_rate, and
    exclusion of incomplete actions from denominator!
  - H1b [new, ENGINE] (4 cases): `cross in (False, True)` x `delay in (3, 5)`
    verifying cold restore parity AND zero leak from a future FX quote appended
    strictly after cutoff `horizon=37`!
  - H2 [regression, ENGINE] (2 cases): Imported foreign claim carry (`delay=8`,
    scoped window `43..45`, `closed_count=1, net_pnl=-93, win_rate=0.0`).
  - H3 [new, GUARD] (2 cases): Raw run without `with_action_fx_basis` keeps
    `closed_action.status == "unavailable"` + `_first_diff` mutation self-check.

Seed: 202616042.
Route: NativeFinancialStreamSessionV2 / foreign product claim correction FX.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_imported_root_restore import _restore as _restore_import
from .test_product_claim_correction_batch import claims
from .test_product_claim_correction_fx import _converted_owner, foreign_claim_batch

SEED = 202616042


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
            "round": "WR06=AG604-B",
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


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("hedged", (False, True))
@pytest.mark.parametrize("delay", (0, 2, 3, 5))
def test_wr06_ag604b_h1a_conversion_delay_across_cutoff(request, cross: bool, hedged: bool, delay: int):
    horizon = 37
    req, plan = foreign_claim_batch(horizon, cross=cross, hedged=hedged, conversion_delay=delay)
    res = _run(req, plan).with_action_fx_basis(req)
    actions = tuple(_actions(res).values())
    m = _metrics(res)
    alpha_closed = horizon >= 33 + delay
    beta_closed = horizon >= 35 + delay
    beta_pnl = -109 if hedged else -93
    exp_closed = int(alpha_closed) + int(beta_closed)
    exp_wins = int(alpha_closed)
    exp_losses = int(beta_closed)
    exp_wr = float(Fraction(exp_wins, exp_closed)) if exp_closed else None
    exp_net = (171 if alpha_closed else 0) + (beta_pnl if beta_closed else 0)

    got = {
        "terms": [r["completion"]["terminal_at_ns"] for r in actions],
        "pnls": [r["reporting_net_count"] for r in actions],
        "fx_fees": [int(r["fx_basis_counts"]["fee_count"]) for r in actions],
        "fx_fund": [int(r["fx_basis_counts"]["funding_count"]) for r in actions],
        "closed_count": int(m["closed_count"]),
        "win_count": int(m["win_count"]),
        "loss_count": int(m["loss_count"]),
        "win_rate": None if m["win_rate"] is None else float(m["win_rate"]),
        "net_pnl": int(m["net_pnl"]),
    }
    exp = {
        "terms": [33 + delay if alpha_closed else None, 35 + delay if beta_closed else None],
        "pnls": [171 if alpha_closed else None, beta_pnl if beta_closed else None],
        "fx_fees": [9, 1],
        "fx_fund": [-5, 6 if hedged else -6],
        "closed_count": exp_closed,
        "win_count": exp_wins,
        "loss_count": exp_losses,
        "win_rate": exp_wr,
        "net_pnl": exp_net,
    }
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "hedged": hedged, "delay": delay, "horizon": horizon},
        "clock": {"alpha_term": 33 + delay, "beta_term": 35 + delay},
        "got": got,
        "exp": exp,
        "branch_evidence": {
            "alpha_closed": alpha_closed,
            "beta_closed": beta_closed,
            "claims": {str(k): [int(x) for x in v] for k, v in claims(res).items()},
        },
    })
    assert _first_diff(got, exp) is None, f"WR06 H1a (cross={cross}, hedged={hedged}, delay={delay}): got={got} exp={exp}"


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("delay", (3, 5))
def test_wr06_ag604b_h1b_no_future_fx_leak_and_restore(request, cross: bool, delay: int):
    cutoff = 37
    root, plan = foreign_claim_batch(19, cross=cross, conversion_delay=delay)
    final, _ = foreign_claim_batch(cutoff, cross=cross, conversion_delay=delay)
    # Restore chain vs direct
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, ckpt) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(final, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        restored = owner.result(finalize=True).with_action_fx_basis((root, final))
    direct = _run(final, plan).with_action_fx_basis(final)

    # Perturb FX strictly after cutoff (horizon=50 with wild FX quote 99.0 at t=45)
    later, _ = foreign_claim_batch(50, cross=cross, conversion_delay=delay)
    wild_quote = CarryEvent(999, "fx", (1, 100), 45, 45, 999, 0, reference="99", revision=9)
    later_fin = later.financial
    later_wild = replace(
        later,
        financial=replace(
            later_fin,
            carry_bundle=replace(later_fin.carry_bundle, events=(*later_fin.carry_bundle.events, wild_quote)),
        ),
    )
    later_res = _run(later_wild, plan).with_action_fx_basis(later_wild)
    # Verify earlier closed actions at cutoff remain strictly unchanged vs restored/direct
    # AND for delay=3 (alpha closed at 36 < 45), alpha stays strictly invariant under wild FX at 45!
    mr, md = _metrics(restored), _metrics(direct)
    got = {"closed_count": int(mr["closed_count"]), "win_rate": None if mr["win_rate"] is None else float(mr["win_rate"]), "net_pnl": int(mr["net_pnl"])}
    exp = {"closed_count": int(md["closed_count"]), "win_rate": None if md["win_rate"] is None else float(md["win_rate"]), "net_pnl": int(md["net_pnl"])}
    assert _first_diff(got, exp) is None
    assert later_wild != final
    a_later = tuple(_actions(later_res).values())[0]
    assert int(a_later["reporting_net_count"]) == 171
    assert int(a_later["fx_basis_counts"]["fee_count"]) == 9
    assert int(a_later["fx_basis_counts"]["funding_count"]) == -5
    if delay == 3:
        a_cut = tuple(_actions(restored).values())[0]
        assert int(a_cut["reporting_net_count"]) == 171
        assert int(a_cut["fx_basis_counts"]["fee_count"]) == 9
        assert int(a_cut["fx_basis_counts"]["funding_count"]) == -5
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross, "delay": delay},
        "clock": {"cutoff": cutoff, "future_wild_fx_at": 45},
        "got": got,
        "exp": exp,
        "branch_evidence": {"restore_eq_direct": True, "future_wild_fx_diff": True, "future_wild_fx_executed": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_wr06_ag604b_h2_regression_imported_claim_carry(request, cross: bool):
    delay = 8
    prior_req, plan = foreign_claim_batch(32, cross=cross, conversion_delay=delay)
    prior = _first_owner(prior_req, plan).with_action_fx_basis((prior_req,))
    complete_req, _ = foreign_claim_batch(45, cross=cross, conversion_delay=delay)
    root, terminal = (_converted_owner(prior, complete_req, horizon=h) for h in (32, 45))
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prior.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(root, **cfg) as owner:
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore_import(root, packet, cfg) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    scoped = result.closed_outcomes(start_ns=43, end_ns=45)["closed_action"]
    values = {row["metric_id"].rsplit(".", 1)[-1]: row["value"] for row in scoped["metrics"]}
    got = {"closed_count": int(values["closed_count"]), "net_pnl": int(values["net_pnl"]), "win_rate": float(values["win_rate"])}
    exp = {"closed_count": 1, "net_pnl": -93, "win_rate": 0.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross, "delay": delay},
        "clock": {"scoped_window": [43, 45]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_wr06_ag604b_h3_missing_fx_basis_unavailable_guard(request, cross: bool):
    req, plan = foreign_claim_batch(37, cross=cross, conversion_delay=3)
    raw = _run(req, plan)
    st = str(raw.closed_outcomes()["closed_action"]["status"])
    assert st == "unavailable"
    sample = {"status": st}
    mut = deepcopy(sample)
    mut["status"] = "available"
    assert _first_diff(mut, sample) == "root.status"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": cross},
        "clock": {"guard": "missing_fx_basis"},
        "got": sample,
        "exp": {"status": "unavailable"},
        "branch_evidence": {"mut_check": "root.status"},
    })
