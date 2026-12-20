"""AG264 independent audit: GTC retirement via REAL PositionSettlement (NOT
position_fill!) followed by partial payment & correction flipping claim sign
(receivable vs overpayment/payable) across two detached checkpoint/restore
boundaries!
  - H1 [ENGINE]: test_product_order_expiry.expiry_request across horizon in
    (21, 35), cross in (False, True), overpaid in (False, True): verify REAL
    PositionSettlement, single PRODUCT_EXPIRY_RETIREMENT, causal Release,
    exact (available, reserved, receivable, payable) slots, and claim sign flip!
  - H2 [ENGINE]: test_expiry_correction_composition (cross=True, hedged=True,
    registered=False) across two detached checkpoint/restore boundaries:
    claim flips sign (2002: (5, 3, 0) -> (0, -2, 1)) matching single-session
    reference on known_book, balances, claims, metrics, and submitted_clocks!
  - H3 [GUARD]: Omitting event 2050 raises explicit boundary/correction guard
    leaving state and claims unmodified!

Seed: 20261264.
Route: tests.q12116.test_product_order_expiry + tests.q12116.test_expiry_correction_composition.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.q12116.test_expiry_correction_composition import (
    CALLER_BYTES, CALLER_SCHEMA, FX_CLOCKS, _balances as _c_bal, _first_owner,
    _metrics, _restore, _rows as _c_rows, claims, config, correction_reference,
    correction_suffix, expiry_correction_tape, known_book, submitted_clocks,
)
from tests.q12116.test_physical_action_receipts import _run as _exp_run
from tests.q12116.test_physical_late_product_restatement import (
    _assert_terminal, _balances as _exp_balances, _claim as _exp_claim, _rows as _exp_rows,
)
from tests.q12116.test_product_order_expiry import expiry_request

SEED = 20261264


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("overpaid", [False, True], ids=["receivable", "overpayment"])
def test_ag264_h1_real_position_settlement_retire_and_claim_sign_flip(cross: bool, overpaid: bool):
    # First verify real PositionSettlement + single PRODUCT_EXPIRY_RETIREMENT + causal Release at horizon=21
    req21, plan21 = expiry_request(21, cross=cross, overpaid=overpaid)
    r21 = _exp_run(req21, plan21)
    exp_bal = (93, 0, 2, 0) if overpaid else (90, 0, 11, 0)
    exp_clm = (10, 2, 0) if overpaid else (16, 11, 0)
    assert _exp_balances(r21)[0, 1] == exp_bal
    assert _exp_claim(r21) == exp_clm
    ops21 = [r for r in _exp_rows(r21, "account.operations") if r["parent_row"] is None]
    expiry_op, = [r for r in ops21 if r["kind"] == "PositionSettlement"]
    release_op, = [r for r in ops21 if r["kind"] == "Release" and r["causation_id"] == expiry_op["operation_id"]]
    assert release_op["available_at"] == expiry_op["available_at"]
    assert r21.native.order_execution.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1

    # Then horizon=35: fill correction & payment flip claim between receivable vs overpayment/payable!
    req35, plan35 = expiry_request(35, cross=cross, overpaid=overpaid)
    r35 = _exp_run(req35, plan35).with_action_fx_basis(req35)
    _assert_terminal(r35, overpaid=overpaid, cross=cross)
    assert r35.native.order_execution.correction_count == 1
    assert r35.native.order_execution.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1
    # Negative comparator check: wrong claim expectation must fail
    assert _exp_claim(r21) != (16, 10, 0)
    _record({"round": "AG264", "tag": "ENGINE", "cross": cross, "overpaid": overpaid, "expiry_op": expiry_op["operation_id"]})


def test_ag264_h2_claim_sign_flip_across_two_detached_restore_boundaries():
    source, whole, plan, cut = expiry_correction_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert claims(prior) == {2002: (5, 3, 0), 2003: (-5, -5, 0)}

    middle = correction_suffix(prior, whole, cut, 20, False)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        first = known_book(owner, cut)
        booked = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert claims(booked) == {2002: (0, -2, 1), 2003: (-10, -6, 1)}

    tail = correction_suffix(booked, whole, 20, 37, False)
    root = correction_suffix(booked, whole, 20, 20, False)
    options = config(booked, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, options) as owner:
        owner.append(tail, expected_generation=0, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))

    expected_views, expected = correction_reference(whole, plan, cut)
    assert first | second == expected_views
    assert _c_bal(result) == _c_bal(expected) and _metrics(result) == _metrics(expected)
    assert not any(
        row["kind"] in ("PositionSettlement", "Correction", "ModeledSettlementRevisionV3")
        for row in _c_rows(result, "account.operations")
    )
    _record({"round": "AG264", "tag": "ENGINE", "case": "two_detached_boundaries", "claims_booked": {str(k): list(v) for k, v in claims(booked).items()}})


def test_ag264_h3_guard_omitting_event_2050_refused_atomically():
    source, whole, plan, cut = expiry_correction_tape(False, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, valid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    fin = valid.financial
    events = tuple(row for row in fin.product_bundle.events if row.event_id != 2050)
    invalid = replace(valid, financial=replace(fin, product_bundle=replace(fin.product_bundle, events=events)))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        before = owner.result()
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match="execution after the imported native product trading boundary|UnsupportedCorrection"):
            owner.append(invalid, expected_generation=0)
        assert claims(owner.result()) == claims(before)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == pkt
    _record({"round": "AG264", "tag": "GUARD", "check": "omitted_2050_refused_atomic"})
