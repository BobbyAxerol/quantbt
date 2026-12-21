"""AG494. Opposite expiry corrections on mixed paid and unpaid claims."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_expiry_correction_composition import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    FX_CLOCKS,
    NativeFinancialStreamSessionV2,
    _balances,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    assert_foreign_outcomes,
    claims,
    config,
    correction_reference,
    correction_suffix,
    foreign_claim_batch,
    known_book,
)
from tests.q12116.test_paid_expiry_correction_composition import paid_expiry_tape

SEED = 20261494


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _zero_sum_tape(cross: bool, paid_mode: str, swap_receipts: bool, *, shift_2053_recv: int | None = None):
    cut = 19

    def build(horizon: int):
        source, plan = foreign_claim_batch(37, cross=cross, hedged=False)
        data = source.financial
        events = []
        for row in data.product_bundle.events:
            if paid_mode == "2002_paid_2003_unpaid":
                if row.event_id == 2004:
                    row = replace(row, payload=(2002, 5))
                elif row.event_id == 2005:
                    continue
                elif row.event_id == 2052:
                    row = replace(row, payload=(2002, 5), received_at=32 if swap_receipts else 31)
                elif row.event_id == 2053:
                    recv = shift_2053_recv if shift_2053_recv is not None else (31 if swap_receipts else 32)
                    row = replace(row, payload=(2003, 10), received_at=recv)
            else:
                if row.event_id == 2004:
                    continue
                elif row.event_id == 2005:
                    row = replace(row, payload=(2003, 5), received_at=21 if swap_receipts else 22)
                elif row.event_id == 2052:
                    continue
                elif row.event_id == 2053:
                    recv = shift_2053_recv if shift_2053_recv is not None else (31 if swap_receipts else 32)
                    row = replace(row, payload=(2003, 5), received_at=recv)
            if row.available_at <= horizon:
                events.append(row)
        req = replace(
            source,
            financial=replace(
                data,
                as_of=horizon,
                product_bundle=replace(data.product_bundle, events=tuple(events)),
                operations=tuple(r for r in data.operations if r.available_at <= horizon),
                carry_bundle=replace(
                    data.carry_bundle,
                    events=tuple(r for r in data.carry_bundle.events if r.available_at <= horizon),
                ),
                order_bundle=replace(
                    data.order_bundle,
                    recorded_reports=tuple(r for r in data.order_bundle.recorded_reports if r.available_at <= horizon),
                ),
            ),
        )
        return req, plan

    src, plan = build(cut)
    whole, _ = build(37)
    return src, whole, plan, cut


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("paid_mode", ["2002_paid_2003_unpaid", "2002_unpaid_2003_paid"])
@pytest.mark.parametrize("swap_receipts", [False, True])
@pytest.mark.parametrize("restore_stage", ["after_corr_20", "between_payments_25"])
def test_ag494_h1a_mixed_zero_sum_correction_receipt_swap_restore(
    request, cross: bool, paid_mode: str, swap_receipts: bool, restore_stage: str
):
    src, whole, plan, cut = _zero_sum_tape(cross, paid_mode, swap_receipts)
    prior = _first_owner(src, plan).with_action_fx_basis((src,))
    exp_prior_claims = (
        {2002: (5, 0, 0), 2003: (5, 5, 0)}
        if paid_mode == "2002_paid_2003_unpaid"
        else {2002: (5, 5, 0), 2003: (5, 0, 0)}
    )
    assert claims(prior) == exp_prior_claims
    exp_corr_claims = (
        {2002: (0, -5, 1), 2003: (10, 10, 1)}
        if paid_mode == "2002_paid_2003_unpaid"
        else {2002: (0, 0, 1), 2003: (10, 5, 1)}
    )

    options = config(prior, plan)
    root = correction_suffix(prior, whole, cut, cut, False)
    stop_at = 20 if restore_stage == "after_corr_20" else 25
    mid = correction_suffix(prior, whole, cut, stop_at, False)
    tail = correction_suffix(prior, whole, cut, 37, False)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        owner.append(mid, expected_generation=0)
        first_views = known_book(owner, cut)
        got_mid_claims = claims(owner.result())
        if restore_stage == "after_corr_20":
            assert got_mid_claims == exp_corr_claims
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        second_views = known_book(owner, stop_at)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))

    views, expected = correction_reference(whole, plan, cut)
    assert first_views | second_views == views
    assert _balances(final) == _balances(expected)
    assert _metrics(final) == _metrics(expected)
    assert claims(final) == claims(expected) == {2002: (0, 0, 1), 2003: (10, 0, 1)}
    assert_foreign_outcomes(final, horizon=37, hedged=False)

    revs = [
        (int(r["settlement_id"]), int(r["previous_total"]), int(r["revised_total"]), int(r["previous_remaining"]), int(r["revised_remaining"]))
        for r in _rows(final, "account.operations")
        if r["parent_row"] is None and r["kind"] == "ModeledSettlementRevisionV3"
    ]
    assert sum(rev[2] - rev[1] for rev in revs) == 0
    _record(
        {
            "round": "AG494",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "paid_mode": paid_mode, "swap_receipts": swap_receipts, "restore_stage": restore_stage},
            "clock": {"cut": cut, "stop_at": stop_at, "horizon": 37},
            "currency": "dual_0_and_1",
            "got": {
                "prior_claims": {str(k): list(v) for k, v in claims(prior).items()},
                "mid_claims": {str(k): list(v) for k, v in got_mid_claims.items()},
                "final_claims": {str(k): list(v) for k, v in claims(final).items()},
                "revisions": revs,
                "balances": {f"{k[0]}:{k[1]}": list(v) for k, v in _balances(final).items()},
            },
            "exp": {"zero_sum_delta": 0, "final_claims": {"2002": [0, 0, 1], "2003": [10, 0, 1]}},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag494_h1b_future_receipt_invariance_and_mutation(request, cross: bool):
    src_a, whole_a, plan, cut = _zero_sum_tape(cross, "2002_paid_2003_unpaid", False, shift_2053_recv=32)
    src_b, whole_b, _, _ = _zero_sum_tape(cross, "2002_paid_2003_unpaid", False, shift_2053_recv=36)
    p_a = _first_owner(src_a, plan).with_action_fx_basis((src_a,))
    p_b = _first_owner(src_b, plan).with_action_fx_basis((src_b,))
    assert claims(p_a) == claims(p_b) and _balances(p_a) == _balances(p_b)
    got_claims = {str(k): list(v) for k, v in claims(p_a).items()}
    mutated = deepcopy(got_claims)
    mutated["2003"][1] -= 1
    diff = _first_diff(mutated, got_claims)
    assert diff and "2003[1]" in diff
    _record(
        {
            "round": "AG494",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "future_2053_recv": [32, 36]},
            "clock": {"cut": cut},
            "currency": "dual_0_and_1",
            "got": {"prior_claims": got_claims, "mutation_diff": diff},
            "exp": {"prefix_equal": True},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag494_h2_regression_mixed_paid_and_unpaid_claims(request, cross: bool):
    src, whole, plan, cut = paid_expiry_tape(cross, True, False, mixed=True)
    prior = _first_owner(src, plan).with_action_fx_basis((src,))
    assert claims(prior) == {2002: (5, 3, 0), 2003: (-5, 0, 0)}
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        owner.append(mid, expected_generation=0)
        known_book(owner, cut)
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    _, expected = correction_reference(whole, plan, cut)
    assert _balances(final) == _balances(expected)
    assert _metrics(final) == _metrics(expected)
    assert_foreign_outcomes(final, horizon=37, hedged=True)
    _record(
        {
            "round": "AG494",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross, "mixed": True},
            "clock": {"cut": cut, "horizon": 37},
            "currency": "dual_0_and_1",
            "got": {"claims": {str(k): list(v) for k, v in claims(final).items()}},
            "exp": {"claims": {"2002": [0, 0, 1], "2003": [-10, 0, 1]}},
        }
    )


@pytest.mark.parametrize("invalid", ["missing-authority", "early-payment"])
def test_ag494_h3_guard_dormant_claim_cannot_post_without_revision(request, invalid: str):
    src, whole, plan, cut = paid_expiry_tape(True, True, False)
    prior = _first_owner(src, plan).with_action_fx_basis((src,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    fin = mid.financial
    if invalid == "missing-authority":
        events = tuple(r for r in fin.product_bundle.events if r.event_id != 2051)
        bad = replace(fin, product_bundle=replace(fin.product_bundle, events=events))
        reason = "execution after the imported native product trading boundary|UnsupportedCorrection"
    else:
        payment = next(r for r in whole.financial.product_bundle.events if r.event_id == 2052)
        payment = replace(payment, economic_at=20, available_at=20, payload=(2002, 1))
        bad = replace(
            fin,
            product_bundle=replace(fin.product_bundle, events=(payment,)),
            order_bundle=replace(fin.order_bundle, recorded_reports=()),
        )
        reason = "imported product settlement overpayment"
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        prev = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        st = owner.state()
        with pytest.raises(ValueError, match=reason) as exc:
            owner.append(replace(mid, financial=bad), expected_generation=0)
        assert owner.state() == st and claims(owner.result()) == {}
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == prev
    _record(
        {
            "round": "AG494",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"invalid": invalid},
            "clock": {"cut": cut},
            "currency": "dual_0_and_1",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"match": reason},
        }
    )
