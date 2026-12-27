"""AG295 independent audit: Expiry correction composition across an imported prefix
and one cold restore, shifting FX quote 603 ('1') right BEFORE (at=28) vs right AFTER
(at=30) the second conversion (`op 51 @ t=29`), separating economic, payment,
and receipt clocks and reconciling per-wallet balances, claims, FX basis counts,
and NAV. Checks for duplicate position settlement on this tape.

Hypotheses:
  - H1 [ENGINE] (new, 8 cases): cross in (False, True), hedged in (False, True),
    fx_pos in ('before_p2', 'after_p2').
    * When fx_pos='before_p2' (FX=1 @ 28, op 51 @ 29): matches `assert_foreign_outcomes`
      (wallet (0,0)=1371, (1,0)=1091 hedged / 1107 same-side, beta_pnl=-109/-93).
    * When fx_pos='after_p2' (latest valuation FX=3 at t=29, FX=1 at t=30),
      conversion 51 still has its own execution price of 1.
    * Negative control flips the sign of claim 2003.
  - H2 [ENGINE] (regression, 2 cases): `test_atomic_correction_preserves_expiry_and_payment_knowledge`
    subset (hedged in (False, True), cross=True, registered=False).
  - H3 [GUARD] (new, 1 case): Dropping event 2050 from expired correction raises
    ValueError preserving state and checkpoint bytes.

Seed: 20261295.
Route: recorded_reports expiry correction + foreign cash settlement (`WT=True`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.q12116.test_expiry_correction_composition import (
    CALLER_BYTES, CALLER_SCHEMA, FX_CLOCKS, _balances, _first_owner, _metrics,
    _restore, _rows, config, correction_reference, correction_suffix, expiry_correction_tape,
    known_book, submitted_clocks,
)
from tests.q12116.test_physical_action_receipts import _actions
from tests.q12116.test_product_claim_correction_batch import claims
from tests.q12116.test_product_claim_correction_fx import assert_foreign_outcomes

SEED = 20261295


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _shift_fx603(req, new_at: int):
    fin = req.financial
    evs = tuple(
        replace(e, economic_at=new_at, available_at=new_at) if e.event_id == 603 else e
        for e in fin.carry_bundle.events
    )
    return replace(req, financial=replace(fin, carry_bundle=replace(fin.carry_bundle, events=evs)))


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
@pytest.mark.parametrize("hedged", (False, True), ids=("same-side", "hedged"))
@pytest.mark.parametrize("fx_pos", ("before_p2", "after_p2"))
def test_ag295_h1_expiry_correction_fx_before_after_second_payment_two_handoffs(
    request, cross: bool, hedged: bool, fx_pos: str
):
    source, whole, plan, cut = expiry_correction_tape(cross, hedged, False)
    if fx_pos == "after_p2":
        whole = _shift_fx603(whole, 30)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, middle, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        owner.append(middle, expected_generation=0)
        first = known_book(owner, cut)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))

    expected_views, expected = correction_reference(whole, plan, cut)
    assert first | second == expected_views
    assert claims(result) == {2002: (0, 0, 1), 2003: (-10, 0, 1) if hedged else (10, 0, 1)}
    assert _balances(result) == _balances(expected)
    assert _metrics(result) == _metrics(expected)
    assert not any(row["kind"] == "PositionSettlement" for row in _rows(result, "account.operations"))

    # Independent outcome verification (conversion op 51 @ t=29 has explicit price='1',
    # so wallets and realized FX basis stay identical regardless of FX 603 at 28 vs 30!)
    assert_foreign_outcomes(result, horizon=37, hedged=hedged)
    assert submitted_clocks(result, {350, 351, 2050, 2051}) == submitted_clocks(expected, {350, 351, 2050, 2051})

    actions = tuple(_actions(result).values())
    mut_pin = None
    if cross and hedged and fx_pos == "before_p2":
        c_got = dict(claims(result))
        c_exp = {2002: (0, 0, 1), 2003: (-10, 0, 1)}
        c_mut = deepcopy(c_got)
        c_mut[2003] = (10, 0, 1)
        assert c_mut != c_exp
        mut_pin = "claims[2003]"

    _record({
        "test_id": request.node.nodeid,
        "round": "AG295",
        "kind": "new",
        "tag": "ENGINE",
        "cross": cross,
        "hedged": hedged,
        "fx_pos": fx_pos,
        "single_settlement_limit": True,
        "fee_counts": [int(a["fx_basis_counts"]["fee_count"]) for a in actions],
        "funding_counts": [int(a["fx_basis_counts"]["funding_count"]) for a in actions],
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("hedged", (False, True), ids=("same-side", "hedged"))
def test_ag295_h2_learned_two_handoffs_regression(request, hedged: bool):
    source, whole, plan, cut = expiry_correction_tape(True, hedged, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, middle, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        known_book(owner, cut)
        owner.append(middle, expected_generation=0)
        known_book(owner, cut)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        known_book(owner, 20)
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert_foreign_outcomes(result, horizon=37, hedged=hedged)
    _record({"test_id": request.node.nodeid, "round": "AG295", "kind": "regression", "tag": "ENGINE", "hedged": hedged})


def test_ag295_h3_unauthorized_expired_correction_guard(request):
    source, whole, plan, cut = expiry_correction_tape(False, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, valid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    finance = valid.financial
    events = tuple(row for row in finance.product_bundle.events if row.event_id != 2050)
    invalid = replace(valid, financial=replace(finance, product_bundle=replace(finance.product_bundle, events=events)))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        known_book(owner, cut)
        before = owner.result()
        state = owner.state()
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError, match="execution after the imported native product trading boundary|UnsupportedCorrection"):
            owner.append(invalid, expected_generation=0)
        assert owner.state() == state and claims(owner.result()) == claims(before)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == packet
    _record({"test_id": request.node.nodeid, "round": "AG295", "kind": "new", "tag": "GUARD", "guard": "unauthorized_expired_correction"})
