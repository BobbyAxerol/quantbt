"""AG533. Verify correction batch rollback and replay with inverted receipts across two markets."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_spot_cross_market_revision_rights import simulate, wallet
from tests.q12116.test_shared_spot_correction_batch import (
    audit_rows,
    check_receipts,
    collect,
    forged,
    original_prefix,
    scenario,
    verify_book,
)


def _first_diff(a, b, path_s: str = "root"):
    if type(a) is not type(b):
        return f"{path_s}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path_s}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path_s}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path_s}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path_s}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path_s
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path_p = Path(p)
        path_p.parent.mkdir(parents=True, exist_ok=True)
        with path_p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG533",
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


def _scenario_inverted(invert_mode: str, perm: tuple[int, int, int], fee: int = 1, retry: bool = False, late_recv: int = 32):
    base = scenario(perm=perm, fee=fee, retry=retry, late=None)
    b = base.order_bundle
    rows = list(b.recorded_reports)
    for i, r in enumerate(rows):
        if getattr(r, "order_id", None) == 11:
            if invert_mode == "swap_21_20":
                rows[i] = replace(r, received_at=21)
            elif invert_mode == "late_11":
                rows[i] = replace(r, received_at=late_recv)
        elif getattr(r, "order_id", None) == 12:
            if invert_mode == "swap_21_20":
                rows[i] = replace(r, received_at=20)
            elif invert_mode == "late_12":
                rows[i] = replace(r, received_at=late_recv)
    return replace(base, order_bundle=replace(b, recorded_reports=tuple(rows)))


def _inject_bad_second_leg(raw, defect: str):
    b = raw.order_bundle
    *prefix, batch = b.recorded_reports
    legs = list(batch.legs)
    leg = legs[1]
    (m,) = leg.members
    op = m.operation
    r = op.replacement
    if defect == "bad_target_op_id":
        r = replace(r, operation_id=99)
    elif defect == "bad_source_event_id":
        r = replace(r, source_event_id=99)
    else:
        first_op_id = legs[0].members[0].operation.operation_id
        op = replace(op, operation_id=first_op_id)
    legs[1] = replace(leg, members=(replace(m, operation=replace(op, replacement=r)),))
    return replace(raw, order_bundle=replace(b, recorded_reports=(*prefix, replace(batch, legs=tuple(legs)))))


@pytest.mark.parametrize("invert_mode", ["swap_21_20", "late_11", "late_12"])
@pytest.mark.parametrize("defect", ["bad_target_op_id", "bad_source_event_id", "dup_op_id"])
@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
def test_ag533_h1a_inverted_receipt_bad_second_leg_rollback_retry_restore(
    request, invert_mode: str, defect: str, perm: tuple[int, int, int]
):
    fee = 1 if perm[0] < perm[1] else -1
    bad_src = _scenario_inverted(invert_mode, perm, fee=fee, retry=False)
    clean_base = _scenario_inverted(invert_mode, perm, fee=fee, retry=True)
    bad = _inject_bad_second_leg(bad_src, defect)

    # (1) Bad second leg must reject atomically with ZERO half-batch writes!
    with pytest.raises(ValueError, match="failed_operation=Some\\(30\\)") as exc:
        simulate(bad)
    partial = exc.value.quantbt_financial_partial
    original_prefix(partial, interest=1)
    assert int(partial.order_execution.correction_count) == 0

    # (2) Clean batch + single duplicate retry commits EXACTLY ONCE across 3 wallets
    out_clean = simulate(clean_base)
    verify_book(out_clean, 9, 1, 1, 1)

    # (3) Verify cold restore parity across ALL 3 invert_modes
    cold_checked = False
    if invert_mode in ("late_11", "late_12"):
        late_oid = 11 if invert_mode == "late_11" else 12
        warm, direct = collect(dict(perm=perm, late=late_oid, fee=fee), (40,))
        cold, restored = collect(dict(perm=perm, late=late_oid, fee=fee, retry=True), (19, 20, 28, 29, 31, 32, 40))
        assert warm == cold
        for page in ("account.operations", "account.cash_postings", "account.terminal_balances"):
            assert audit_rows(direct.native, page) == audit_rows(restored.native, page)
        cold_checked = True
    else:
        from hashlib import sha256
        from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
        from quantbt.core.financial_transport import FinancialExecutionRequestV1

        def _stream_inv(retry_flag: bool, cuts):
            for idx, cut in enumerate(cuts):
                req_c = FinancialExecutionRequestV1(
                    financial=replace(
                        _scenario_inverted(invert_mode, perm, fee=fee, retry=retry_flag),
                        as_of=cut,
                        order_bundle=replace(
                            _scenario_inverted(invert_mode, perm, fee=fee, retry=retry_flag).order_bundle,
                            recorded_reports=tuple(
                                r
                                for r in _scenario_inverted(invert_mode, perm, fee=fee, retry=retry_flag).order_bundle.recorded_reports
                                if r.available_at <= cut
                            ),
                            decision_times=tuple(t for t in range(10, 36) if t <= cut),
                        ),
                    )
                )
                if idx == 0:
                    root = req_c
                    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports")
                else:
                    owner.append(req_c, expected_generation=idx - 1)
                with owner:
                    while owner.advance_orders() is not None:
                        owner.submit_orders(())
                    if cut == cuts[-1]:
                        return owner.result(finalize=True)
                    pkt = owner.checkpoint(caller_schema="dual", caller_state=b"r533")
                owner, caller = NativeFinancialStreamSessionV2.restore(
                    root, pkt, execution_source="recorded_reports", caller_schema="dual", expected_sha256=sha256(pkt).hexdigest()
                )
                assert caller == b"r533"

        direct_sw = _stream_inv(False, (40,))
        cold_sw = _stream_inv(True, (19, 20, 28, 29, 40))
        for page in ("account.operations", "account.cash_postings", "account.terminal_balances"):
            assert audit_rows(direct_sw.native, page) == audit_rows(cold_sw.native, page)
        cold_checked = True

    w = {int(c): [int(a), int(r)] for c, a, r in wallet(out_clean.native)}
    got = {
        "bad_batch_correction_count": int(partial.order_execution.correction_count),
        "clean_correction_count": int(out_clean.native.order_execution.correction_count),
        "original_fill_count": int(out_clean.native.order_execution.original_fill_count),
        "wallets": {"ccy0": w[0], "ccy1": w[1], "ccy2": w[2]},
    }
    exp = {
        "bad_batch_correction_count": 0,
        "clean_correction_count": 3,
        "original_fill_count": 3,
        "wallets": {"ccy0": [1224, 0], "ccy1": [4, 5], "ccy2": [173, 0]},
    }
    diff = _first_diff(got, exp)
    assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"

    mut1 = deepcopy(got)
    mut1["wallets"]["ccy2"][0] += 1
    assert _first_diff(mut1, exp) == "root.wallets.ccy2[0]"
    mut2 = deepcopy(got)
    mut2["clean_correction_count"] += 1
    assert _first_diff(mut2, exp) == "root.clean_correction_count"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"invert_mode": invert_mode, "defect": defect, "perm": list(perm), "fee": fee},
        "got": got,
        "exp": exp,
        "clock": {"batch_recv": 29, "invert_mode": invert_mode},
        "currency_unit": "native_int_counts",
        "fills": [{"order_id": 10, "lots": 9}, {"order_id": 11, "lots": 1}, {"order_id": 12, "lots": 1}],
        "exits": [{"order_id": 11, "lots": 1}, {"order_id": 12, "lots": 1}],
        "raw_row_count": 3,
        "raw_total_lots": 11,
        "branch_evidence": {"zero_half_batch_write": True, "retry_committed_once": True, "cold_restore_checked": cold_checked},
    })


@pytest.mark.parametrize("invert_mode", ["late_11", "late_12"])
@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
def test_ag533_h1b_future_late_receipt_shift_invariance(request, invert_mode: str, perm: tuple[int, int, int]):
    r_b = _scenario_inverted(invert_mode, perm, late_recv=32)
    r_m = _scenario_inverted(invert_mode, perm, late_recv=34)
    target_oid = 11 if invert_mode == "late_11" else 12
    recv_b = next(r.received_at for r in r_b.order_bundle.recorded_reports if getattr(r, "order_id", None) == target_oid)
    recv_m = next(r.received_at for r in r_m.order_bundle.recorded_reports if getattr(r, "order_id", None) == target_oid)
    assert recv_b == 32 and recv_m == 34 and recv_b != recv_m

    w_b = wallet(simulate(r_b).native)
    w_m = wallet(simulate(r_m).native)
    exp_w = [(0, 1224, 0), (1, 4, 5), (2, 173, 0)]
    assert _first_diff([list(x) for x in w_b], [list(x) for x in exp_w]) is None
    assert _first_diff([list(x) for x in w_b], [list(x) for x in w_m]) is None
    mut = deepcopy([list(x) for x in w_b])
    mut[2][1] += 1
    assert _first_diff(mut, [list(x) for x in exp_w]) == "root[2][1]"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"invert_mode": invert_mode, "perm": list(perm), "late_recv_base": 32, "late_recv_mut": 34},
        "got": {"wallets": [list(x) for x in w_b]},
        "exp": {"wallets": [list(x) for x in exp_w]},
        "clock": {"late_recv_base": 32, "late_recv_mut": 34},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": 3,
        "raw_total_lots": 11,
        "branch_evidence": {"future_inputs_differ": True, "wallets_identical": True},
    })


@pytest.mark.parametrize("late", [11, 12])
def test_ag533_h2_regression_receipt_inversion(request, late: int):
    warm, direct = collect(dict(perm=(0, 1, 2), late=late, fee=1), (40,))
    cold, restored = collect(dict(perm=(0, 1, 2), late=late, fee=1, retry=True), (19, 20, 28, 29, 31, 32, 40))
    assert warm == cold
    for clock, money, seen in cold:
        check_receipts(clock, money, seen, late, 1)
    verify_book(restored, 9, 1, 1, 1)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"late": late, "perm": [0, 1, 2]},
        "got": {"correction_count": int(restored.native.order_execution.correction_count)},
        "exp": {"correction_count": 3},
        "clock": {"mode": "regression"},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": 3,
        "raw_total_lots": 11,
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("invert_mode", ["late_11", "late_12"])
def test_ag533_h3_guard_forged_reservation_leg1(request, invert_mode: str):
    raw = _scenario_inverted(invert_mode, (0, 1, 2), fee=1)
    with pytest.raises(ValueError, match="reservation") as exc:
        simulate(forged(raw, 1, ((1, 77),)))
    n = exc.value.quantbt_financial_partial
    original_prefix(n, interest=1)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"invert_mode": invert_mode, "forged_leg": 1},
        "got": {"error_class": type(exc.value).__name__, "correction_count": int(n.order_execution.correction_count)},
        "exp": {"error_class": "ValueError", "correction_count": 0},
        "clock": {"guard": "forged_reservation"},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": 3,
        "raw_total_lots": 0,
        "branch_evidence": {"zero_corrections_committed": True},
    })
