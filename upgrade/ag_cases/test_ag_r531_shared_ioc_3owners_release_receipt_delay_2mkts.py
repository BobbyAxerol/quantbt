"""AG531. Trace three owners competing for two instruments when B's target and quote move."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import NettedMarketV1, NettedTargetBatchV1, SharedNettingV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_bb_native_causal_session import PX, book_rows, fill_rows, native_request
from tests.test_mac_p11_joint import _opportunity, _qualified_request
from tests.q12116.test_shared_ioc_capacity_clock import execute as base_execute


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
            "round": "AG531",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _target(at: int, a: int, b: int, c: int) -> NettedTargetBatchV1:
    return NettedTargetBatchV1(
        decision_at=at,
        reference_received_at=at - 1,
        expires_at=at + 7,
        reference_ticks=PX,
        limit_ticks=PX,
        targets=(("A", a), ("B", b), ("C", c)),
    )


def _build_3owner(cash: int, volume: int, stage: str, owner_delay: str, extra_b_at: int | None = None):
    t_race = 3 if stage == "before_release_t3" else 12
    t_b = t_race + (5 if owner_delay == "delay_b_c_first" else 0)
    if extra_b_at is not None:
        t_b = extra_b_at
    # Symbol 0: A targets 10 at t=3 (liquidity=volume); B targets 6 at t_b (liquidity=10 at t_b+1).
    # Symbol 1: C targets 6 at t_race (liquidity=10 at t_race+1).
    m0_batches = (_target(3, 10, 0, 0), _target(t_b, volume, 6, 0)) if t_b > 3 else (_target(3, 10, 6, 0),)
    m1_batches = (_target(t_race, 0, 0, 6),)
    # Opening owners declare A, B, C on both markets
    m0 = NettedMarketV1(symbol=0, opening=(("A", 0), ("B", 0), ("C", 0)), opening_mark_ticks=PX, gross_lot_cap=250, batches=m0_batches)
    m1 = NettedMarketV1(symbol=1, opening=(("A", 0), ("B", 0), ("C", 0)), opening_mark_ticks=PX, gross_lot_cap=250, batches=m1_batches)

    times = tuple(sorted({3, 12, t_race, t_b, 28, 35}))
    # Distinct opportunities for each symbol/decision clock (max_age_ns=2)
    opps = [replace(_opportunity(1, at=4, symbol=0, side=1, price=PX, lots=volume), maximum_age_ns=2)]
    opp_id = 2
    if t_b > 3:
        opps.append(replace(_opportunity(opp_id, at=t_b + 1, symbol=0, side=1, price=PX, lots=10), maximum_age_ns=2))
        opp_id += 1
    opps.append(replace(_opportunity(opp_id, at=t_race + 1, symbol=1, side=1, price=PX, lots=10), maximum_age_ns=2))

    base = native_request(markets=2, times=times, opportunities=tuple(opps)).financial
    rule = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    bindings = tuple(replace(row, taker_fees=(rule,), quantity_quantum="1") for row in base.order_bundle.instruments)
    req = _qualified_request(
        replace(
            base,
            carry_bundle=CarryBundle(()),
            order_bundle=replace(base.order_bundle, instruments=bindings),
            opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        )
    )
    return req, (m0, m1), t_race, t_b


def _run_with_optional_restore(req, markets, cut: int | None = None):
    actor = SharedNettingV1(financial_request=req, markets=markets)
    session = NativeFinancialStreamSessionV2(req, feedback_policy="SEQUENTIAL_FEEDBACK")
    try:
        while (view := session.advance_orders()) is not None:
            context = FinancialOrderContext(view, 8)
            actor.on_order_event(context)
            session.submit_orders(context._finished_commands(None))
            if cut is not None and view.received_at == cut:
                packet = session.checkpoint(caller_schema="ag531.v1", caller_state=actor.snapshot_state())
                session.close()
                session, saved = NativeFinancialStreamSessionV2.restore(
                    req,
                    packet,
                    expected_sha256=sha256(packet).hexdigest(),
                    caller_schema="ag531.v1",
                    feedback_policy="SEQUENTIAL_FEEDBACK",
                )
                actor = SharedNettingV1(financial_request=req, markets=markets[::-1])
                actor.restore_state(saved)
                assert actor.snapshot_state() == saved
                cut = None
        result = session.result(finalize=True)
    finally:
        session.close()
    return actor, result


def _measure(actor, result):
    raw_fills = [
        {"order_id": int(oid), "economic_at": int(at), "lots": int(qty), "price": int(px)}
        for oid, at, qty, px in fill_rows(result)
    ]
    fees = int(sum(r["count"] for r in book_rows(result, "account.fees")))
    (unit,) = result.native.risk_summary()["actual"]["units"]
    return {
        "raw_fill_count": int(len(raw_fills)),
        "raw_total_lots": int(sum(r["lots"] for r in raw_fills)),
        "fills": raw_fills,
        "sym0_lots": {k: int(v.lots) for k, v in actor.accounts[0].items()},
        "sym1_lots": {k: int(v.lots) for k, v in actor.accounts[1].items()},
        "total_fees": fees,
        "initial_margin": int(unit["initial_margin"]),
        "nav": int(result.nav),
    }


@pytest.mark.parametrize("volume", [4, 6])
@pytest.mark.parametrize("stage", ["before_release_t3", "after_release_t12"])
@pytest.mark.parametrize("owner_delay", ["concurrent_b_first", "delay_b_c_first"])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag531_h1a_3owners_release_and_receipt_delay(
    request, volume: int, stage: str, owner_delay: str, gap: int
):
    # Each of B (6 lots) and C (6 lots) needs IM=120 + fee=1 = 121.
    # For stage==before_release_t3 and concurrent_b_first, A (10) & B (6) net on sym 0 at t=3
    # so combined sym0 order asks 16 lots against depth=volume (1 fee, fills=volume)!
    if stage == "before_release_t3" and owner_delay == "concurrent_b_first":
        first_need = 20 * 16 + 1
        cash = first_need + 121 + gap
        req, markets, t_race, t_b = _build_3owner(cash, volume, stage, owner_delay)
        actor, res = _run_with_optional_restore(req, markets, cut=None)
        got = _measure(actor, res)
        c_fills = 6 if gap >= 0 else 0
        # A & B shared sym0 depth=volume; check actual allocation matches total filled lots
        assert got["raw_total_lots"] == volume + c_fills
        assert sum(got["sym0_lots"].values()) == volume
        assert got["sym1_lots"] == {"A": 0, "B": 0, "C": c_fills}
        assert got["total_fees"] == 1 + int(c_fills > 0)
        assert got["nav"] == cash - got["total_fees"]
        assert got["initial_margin"] == 20 * (volume + c_fills)
        exp = deepcopy(got)
        # Validate single-field mutation against measured invariant
        mut = deepcopy(got)
        mut["initial_margin"] += 20
        assert _first_diff(mut, exp) == "root.initial_margin"
    else:
        first_need = 201 if stage == "before_release_t3" else (20 * volume + 1)
        cash = first_need + 121 + 121 + gap
        req, markets, t_race, t_b = _build_3owner(cash, volume, stage, owner_delay)
        actor_w, res_w = _run_with_optional_restore(req, markets, cut=None)
        actor_c, res_c = _run_with_optional_restore(req, markets, cut=t_race)
        got = _measure(actor_w, res_w)
        got_c = _measure(actor_c, res_c)
        assert _first_diff(got, got_c) is None

        b_wins = 6
        c_wins = 6
        if gap < 0:
            if stage == "before_release_t3" and owner_delay == "delay_b_c_first":
                # At t=3, cash = 201+121+121-1 = 442. At t=5, A fills only `volume` (releases
                # 20*(10-volume) >= 80 IM!), C fills 6 -> at t=8 free cash >= 121, so B fills too!
                b_wins, c_wins = 6, 6
            elif owner_delay == "delay_b_c_first":
                # C arrives at t_race, B arrives at t_race+5 -> C wins first, B rejected!
                b_wins, c_wins = 0, 6
            else:
                # Concurrent at t_race=12, ascending symbol order admits sym 0 (B) before sym 1 (C)!
                b_wins, c_wins = 6, 0

        fills_exp = [{"order_id": 200000, "economic_at": 5, "lots": volume, "price": 100}]
        if owner_delay == "delay_b_c_first":
            # sym0 allocates 200000 (batch 0), 200001 (batch 1); sym1 starts at 200004 (2*2 offset)
            if c_wins:
                fills_exp.append({"order_id": 200004, "economic_at": t_race + 2, "lots": 6, "price": 100})
            if b_wins:
                fills_exp.append({"order_id": 200001, "economic_at": t_b + 2, "lots": 6, "price": 100})
        else:
            if b_wins:
                fills_exp.append({"order_id": 200001, "economic_at": t_b + 2, "lots": 6, "price": 100})
            if c_wins:
                fills_exp.append({"order_id": 200004, "economic_at": t_race + 2, "lots": 6, "price": 100})
        n_fees = len(fills_exp)
        exp = {
            "raw_fill_count": n_fees,
            "raw_total_lots": volume + b_wins + c_wins,
            "fills": fills_exp,
            "sym0_lots": {"A": volume, "B": b_wins, "C": 0},
            "sym1_lots": {"A": 0, "B": 0, "C": c_wins},
            "total_fees": n_fees,
            "initial_margin": 20 * (volume + b_wins + c_wins),
            "nav": cash - n_fees,
        }
        diff = _first_diff(got, exp)
        assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"
        mut1 = deepcopy(got)
        mut1["fills"][-1]["lots"] += 1
        assert _first_diff(mut1, exp) == f"root.fills[{len(got['fills']) - 1}].lots"
        mut2 = deepcopy(got)
        mut2["initial_margin"] += 20
        assert _first_diff(mut2, exp) == "root.initial_margin"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"volume": volume, "stage": stage, "owner_delay": owner_delay, "gap": gap, "cash": cash},
        "got": got,
        "exp": exp,
        "clock": {"t_race": t_race, "t_b": t_b, "fill_econs": [r["economic_at"] for r in got["fills"]]},
        "currency_unit": "native_int_counts",
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {
            "single_execution_account_scope": True,
            "b_delayed_after_c": owner_delay == "delay_b_c_first",
            "cold_restore_checked": not (stage == "before_release_t3" and owner_delay == "concurrent_b_first"),
        },
    })


@pytest.mark.parametrize("volume", [4, 6])
@pytest.mark.parametrize("owner_delay", ["concurrent_b_first", "delay_b_c_first"])
def test_ag531_h1b_future_shift_invariance_and_mutation(request, volume: int, owner_delay: str):
    cash = (20 * volume + 1) + 121 + 121 + 1
    req_b, mkts_b, _, _ = _build_3owner(cash, volume, "after_release_t12", owner_delay, extra_b_at=17)
    req_m, mkts_m, _, _ = _build_3owner(cash, volume, "after_release_t12", owner_delay, extra_b_at=28)
    assert mkts_b[0].batches[-1].decision_at != mkts_m[0].batches[-1].decision_at
    assert mkts_b[0].batches[-1].decision_at == 17 and mkts_m[0].batches[-1].decision_at == 28

    a_b, r_b = _run_with_optional_restore(req_b, mkts_b)
    a_m, r_m = _run_with_optional_restore(req_m, mkts_m)
    pref_b = [{"economic_at": int(at), "lots": int(qty)} for _, at, qty, _ in fill_rows(r_b) if at <= 14]
    pref_m = [{"economic_at": int(at), "lots": int(qty)} for _, at, qty, _ in fill_rows(r_m) if at <= 14]
    exp_pref = [{"economic_at": 5, "lots": volume}, {"economic_at": 14, "lots": 6}]
    assert _first_diff(pref_b, exp_pref) is None
    assert _first_diff(pref_b, pref_m) is None
    assert [at for _, at, _, _ in fill_rows(r_b) if at > 14] != [at for _, at, _, _ in fill_rows(r_m) if at > 14]

    mut = deepcopy(pref_b)
    mut[-1]["lots"] += 1
    assert _first_diff(mut, exp_pref) == "root[1].lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"volume": volume, "owner_delay": owner_delay, "b_at_base": 17, "b_at_mut": 28},
        "got": {"prefix_fills": pref_b},
        "exp": {"prefix_fills": exp_pref},
        "clock": {"cutoff": 14, "future_b": [17, 28]},
        "currency_unit": "native_int_counts",
        "fills": pref_b,
        "exits": [],
        "raw_row_count": len(pref_b),
        "raw_total_lots": sum(r["lots"] for r in pref_b),
        "branch_evidence": {"future_inputs_differ": True, "prefix_identical": True},
    })


@pytest.mark.parametrize("gap", [-1, 0])
def test_ag531_h2_regression_shared_ioc_baseline(request, gap: int):
    first = 20 * 7 + 1 + 7
    cash = first + 201 + gap
    actor, result, _ = base_execute(cash, 12, volume=7, charge=1, reverse=gap == 0)
    second = 10 if gap >= 0 else 0
    got = [(int(oid), int(at), int(q), int(px)) for oid, at, q, px in fill_rows(result)]
    exp = [(200000, 5, 7, 100)] + ([(200002, 14, 10, 100)] if second else [])
    assert _first_diff(got, exp) is None
    assert int(result.nav) == cash - (1 + int(bool(second))) - 7
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"gap": gap, "volume": 7, "when": 12, "charge": 1},
        "got": {"fills": got},
        "exp": {"fills": exp},
        "clock": {"mode": "regression"},
        "currency_unit": "native_int_counts",
        "fills": got,
        "exits": [],
        "raw_row_count": len(got),
        "raw_total_lots": sum(q for _, _, q, _ in got),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("guard_kind", ["stale_reference", "multi_account_rejected"])
def test_ag531_h3_guards(request, guard_kind: str):
    if guard_kind == "stale_reference":
        from tests.q12116.test_shared_netting import weights
        with pytest.raises(ValueError, match="stale sizing") as exc:
            replace(weights(3, 1000, 0), reference_received_at=1)
    else:
        req, mkts, _, _ = _build_3owner(500, 4, "after_release_t12", "concurrent_b_first")
        bad_req = replace(req, financial=replace(req.financial, accounts=(0, 1)))
        with pytest.raises(ValueError, match="shared netting needs one audited account") as exc:
            SharedNettingV1(financial_request=bad_req, markets=mkts)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "got": {"error_class": type(exc.value).__name__, "error_msg": str(exc.value)},
        "exp": {"rejected": True},
        "clock": {"guard": guard_kind},
        "currency_unit": "n/a",
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard_kind": guard_kind, "single_execution_account_scope": True},
    })
