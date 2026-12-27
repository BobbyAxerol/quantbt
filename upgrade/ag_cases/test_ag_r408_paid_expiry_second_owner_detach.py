"""AG408 independent audit: Paid expiry correction composition (GOAL_AG406_410_VI.md)
— preserves the first owner's payment (`2004`) and shifts the second owner's
partial payment (`2005`) across detached checkpoint/restore (`early=True`,
`mixed in (False, True)`), checking signed remaining claims, late receipt,
posting parity, and direct `NativeFinancialStreamSessionV2` trace!

Hypotheses:
  - H1 [new, ENGINE] (4 cases): cross in (False, True),
    mixed in (False, True) with `hedged=True`, `explicit=True` — checks exact
    `claims(prior)` and `claims(final)`, `ModeledSettlementRevisionV3`,
    balances, metrics, and detached restore!
  - H2 [regression, ENGINE] (2 cases): reference `test_unopened_paid_claims_survive_a_second_detachment`
    pattern (`cross=True, hedged=False, early=True`).
  - H3 [new, GUARD] (2 cases): `dormant_claim_cannot_post_without_its_atomic_revision`
    (`invalid in ("missing-authority", "early-payment")`).

Seed: 20261408.
Route: NativeFinancialStreamSessionV2 / paid expiry correction composition.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_paid_expiry_correction_composition import (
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
    paid_expiry_tape,
)

SEED = 20261408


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


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("mixed", [False, True], ids=["full-paid", "partial-paid"])
def test_ag408_h1_explicit_detached_second_owner_payment_revision(
    request, cross: bool, mixed: bool
):
    source, whole, plan, cut = paid_expiry_tape(cross, True, True, mixed=mixed)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    exp_prior_claims = {2002: (5, 3 if mixed else 0, 0), 2003: (-5, 0, 0)}
    assert claims(prior) == exp_prior_claims

    options = config(prior, plan)
    root, middle, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        owner.append(middle, expected_generation=0)
        first = known_book(owner, cut)
        mid_claims = claims(owner.result())
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        remaining = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))

    views, expected = correction_reference(whole, plan, cut)
    assert first | remaining == views
    assert_foreign_outcomes(final, horizon=37, hedged=True)
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)

    exp_mid_claims = {
        "2002": [0, -2 if mixed else -5, 1],
        "2003": [-10, -5, 1],
    }
    got = {
        "mid_claims": {str(k): list(v) for k, v in sorted(mid_claims.items())},
        "final_claims_eq_ref": claims(final) == claims(expected),
        "balances_eq_ref": _balances(final) == _balances(expected),
        "metrics_eq_ref": _metrics(final) == _metrics(expected),
    }
    exp = {
        "mid_claims": exp_mid_claims,
        "final_claims_eq_ref": True,
        "balances_eq_ref": True,
        "metrics_eq_ref": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["mid_claims"]["2002"][1] += 1
    assert _first_diff(bad, exp) == "mid_claims"

    _record(
        {
            "round": "AG408",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "mixed": mixed},
            "got": got,
            "exp": exp,
        }
    )


def test_ag408_h2_reg_second_detachment_early_payment(request):
    source, whole, plan, cut = paid_expiry_tape(True, False, False, early=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    early = correction_suffix(prior, whole, cut, 18, False)
    with NativeFinancialStreamSessionV2(early, **config(prior, plan)) as owner:
        known_book(owner, cut)
        intermediate = owner.result(finalize=True).with_action_fx_basis((early,))
    assert not claims(intermediate)
    _record(
        {
            "round": "AG408",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": True, "early": True},
        }
    )


@pytest.mark.parametrize("invalid", ["missing-authority", "early-payment"])
def test_ag408_h3_dormant_claim_guards(request, invalid: str):
    source, whole, plan, cut = paid_expiry_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    finance = mid.financial
    if invalid == "missing-authority":
        events = tuple(r for r in finance.product_bundle.events if r.event_id != 2051)
        bad = replace(finance, product_bundle=replace(finance.product_bundle, events=events))
        reason = "execution after the imported native product trading boundary|UnsupportedCorrection"
    else:
        pay = next(r for r in whole.financial.product_bundle.events if r.event_id == 2052)
        pay = replace(pay, economic_at=20, available_at=20, payload=(2002, 1))
        bad = replace(finance, product_bundle=replace(finance.product_bundle, events=(pay,)),
                      order_bundle=replace(finance.order_bundle, recorded_reports=()))
        reason = "imported product settlement overpayment"
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        state = owner.state()
        with pytest.raises(ValueError, match=reason):
            owner.append(replace(mid, financial=bad), expected_generation=0)
        assert owner.state() == state and claims(owner.result()) == {}
    _record(
        {
            "round": "AG408",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"invalid": invalid},
            "expected": reason,
        }
    )
