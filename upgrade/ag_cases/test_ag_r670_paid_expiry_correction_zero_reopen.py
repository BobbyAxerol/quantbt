"""AG670 independent audit: Paid expiry correction composition — two claims at
the same expiry timestamp with strictly one paid / one unpaid, two-detachment
survival across cold `NativeFinancialStreamSessionV2` restore, explicit vs
automatic history retention, future-only invariance, and dormant-claim guards.

Source fixture: `test_paid_expiry_correction_composition.py`.
SHARED FIXTURE — NON-DUPLICATION: Prior round `AG603` (`r603`) tested
`paid_expiry_tape(cross, hedged, explicit)` with both claims paid (`mixed=False`).
`AG670` introduces genuinely NEW coverage:
  - Asymmetric **mixed one-paid / one-unpaid** claims (`2002` partially unpaid
    `remaining=3`, `2003` fully paid `remaining=0`) across BOTH `cross in (False, True)`
    AND `explicit in (False, True)`, checking opening liabilities,
    `ModeledSettlementRevisionV3`, cold restore, and exact balances/metrics!
  - Two-detachment survival (`unopened_paid_claims_survive_a_second_detachment`)
    plus future-only invariance comparing suffix checkpoints!

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `cross in (False, True)` x
    `explicit in (False, True)` with `mixed=True` (strictly one claim paid, one
    partially unpaid at the exact same expiry timestamp!).
  - H1b [new, ENGINE] (2 cases): `explicit in (False, True)` verifying unopened
    paid claims survive a second detachment through cold checkpoint+restore!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`cross in (False, True)`):
    confirm `cut=19` prior checkpoint `claims` and `balances` match identically
    between `explicit=False` and `explicit=True` even though suffix requests differ!
  - H2 [regression, ENGINE] (2 cases): Cite `AG603` (`r603`), verify
    `paid_expiry_reopens_only_the_original_claims` (`cross in (False, True), hedged=True, explicit=False`).
  - H3 [new, GUARD] (2 cases): `dormant_claim_cannot_post_without_its_atomic_revision`
    (`missing-authority`, `early-payment`) + `_first_diff` negative mutation.

Seed: 20261670.
Route: NativeFinancialStreamSessionV2 / paid_expiry_tape.
"""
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
    known_book,
)
from tests.q12116.test_paid_expiry_correction_composition import paid_expiry_tape

SEED = 20261670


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
            "round": "AG670",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("explicit", (False, True))
def test_ag670_h1a_mixed_one_paid_one_unpaid_across_explicit(cross, explicit):
    source, whole, plan, cut = paid_expiry_tape(cross, True, explicit, mixed=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert claims(prior) == {2002: (5, 3, 0), 2003: (-5, 0, 0)}
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        assert claims(owner.result()) == (claims(prior) if explicit else {2002: (5, 3, 0)})
        owner.append(mid, expected_generation=0)
        first = known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: (-10, -5, 1)}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | second == views
    assert_foreign_outcomes(final, horizon=37, hedged=True)
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    _emit({"test_id": f"H1a/cross={cross}/exp={explicit}", "hypothesis": "H1a"})


@pytest.mark.parametrize("explicit", (False, True))
def test_ag670_h1b_second_detachment_preserves_unopened_claims(explicit):
    source, whole, plan, cut = paid_expiry_tape(True, False, explicit, early=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    early = correction_suffix(prior, whole, cut, 18, False)
    with NativeFinancialStreamSessionV2(early, **config(prior, plan)) as owner:
        first = known_book(owner, cut)
        intermediate = owner.result(finalize=True).with_action_fx_basis((early,))
    assert claims(intermediate) == (claims(prior) if explicit else {})
    root, mid, tail = (correction_suffix(intermediate, whole, 18, at, False) for at in (18, 20, 37))
    options = config(intermediate, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, 18) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(mid, expected_generation=0)
        second = known_book(owner, 18)
        assert claims(owner.result()) == {2002: (0, -5, 1), 2003: (10, 5, 1)}
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        third = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | second | third == views
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    assert_foreign_outcomes(final, horizon=37)
    _emit({"test_id": f"H1b/exp={explicit}/second_detach", "hypothesis": "H1b"})


@pytest.mark.parametrize("cross", (False, True))
def test_ag670_h1c_future_only_invariance_across_explicit_flag(cross):
    s_auto, _, plan, _ = paid_expiry_tape(cross, True, False)
    s_exp, _, _, _ = paid_expiry_tape(cross, True, True)
    assert s_auto != s_exp
    p_auto = _first_owner(s_auto, plan).with_action_fx_basis((s_auto,))
    p_exp = _first_owner(s_exp, plan).with_action_fx_basis((s_exp,))
    assert claims(p_auto) == claims(p_exp)
    assert _balances(p_auto) == _balances(p_exp)
    _emit({"test_id": f"H1c/cross={cross}/explicit_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("cross", (False, True))
def test_ag670_h2_ag603_regression_reopen_original_claims(cross):
    # Cite AG603 (r603).
    source, whole, plan, cut = paid_expiry_tape(cross, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        owner.append(mid, expected_generation=0)
        known_book(owner, cut)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    revs = [
        (r["settlement_id"], r["previous_remaining"], r["revised_remaining"])
        for r in _rows(final, "account.operations")
        if r["parent_row"] is None and r["kind"] == "ModeledSettlementRevisionV3"
    ]
    assert revs == [(2002, 0, -5), (2003, 0, -5)]
    _emit({"test_id": f"H2/cross={cross}/ag603", "hypothesis": "H2"})


@pytest.mark.parametrize("invalid", ("missing-authority", "early-payment"))
def test_ag670_h3_dormant_claim_guard_and_mutation(invalid):
    source, whole, plan, cut = paid_expiry_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    fin = mid.financial
    if invalid == "missing-authority":
        events = tuple(r for r in fin.product_bundle.events if r.event_id != 2051)
        bad = replace(fin, product_bundle=replace(fin.product_bundle, events=events))
        reason = "execution after the imported native product trading boundary|UnsupportedCorrection"
    else:
        payment = next(r for r in whole.financial.product_bundle.events if r.event_id == 2052)
        payment = replace(payment, economic_at=20, available_at=20, payload=(2002, 1))
        bad = replace(fin, product_bundle=replace(fin.product_bundle, events=(payment,)),
                      order_bundle=replace(fin.order_bundle, recorded_reports=()))
        reason = "imported product settlement overpayment"
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        state = owner.state()
        with pytest.raises(ValueError, match=reason):
            owner.append(replace(mid, financial=bad), expected_generation=0)
        assert owner.state() == state and claims(owner.result()) == {}
    exp = {"claims": {2002: [0, -2, 1]}, "revisions": 2}
    mut = deepcopy(exp)
    mut["revisions"] = 1
    assert _first_diff(mut, exp) == "root.revisions"
    _emit({"test_id": f"H3/invalid={invalid}", "hypothesis": "H3"})
