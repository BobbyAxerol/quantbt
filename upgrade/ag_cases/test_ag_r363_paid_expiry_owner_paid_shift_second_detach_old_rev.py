"""AG363 independent audit: Paid expiry correction composition — mixes paid and
partially paid claims (`2002` paid amount `paid_2002 in (1, 3, 5)`, `2003` paid
`5`) across a detached owner (single detach at `cut=19`, plus second detach at
`t=18` when `early=True`). Independently verifies exact remaining claims at
`prior`, `mid`, and `final`, exact `(account, currency, delta)` cash postings
for settlement operations `50` and `51`, foreign outcomes, and real-`got`
mutation.

Hypotheses:
  - H1 [new, ENGINE] (12 cases): cross in (False, True), hedged in (False, True),
    paid_2002 in (1, 3, 5) — checks exact claim remainders & posting currencies.
  - H2 [regression, ENGINE] (2 cases): `test_paid_expiry_reopens_only_the_original_claims`
    subset (cross=True, hedged in (False, True), explicit=False).
  - H3 [new, GUARD] (2 cases): re-sending old revision-0 claim event `2002` in `mid`
    is rejected (`ValueError`), leaving owner state & claims unchanged (`cross in (False, True)`).

Seed: 20261363.
Route: native Q121 NativeFinancialStreamSessionV2 (detached paid expiry correction).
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
    foreign_claim_batch,
    known_book,
)
from tests.q12116.test_paid_expiry_correction_composition import paid_expiry_tape

SEED = 20261363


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


def _custom_tape(cross: bool, hedged: bool, paid_2002: int):
    cut = 17

    def build(horizon: int):
        src, pl = foreign_claim_batch(37, cross=cross, hedged=hedged)
        d = src.financial
        amts = {2004: paid_2002, 2005: 5, 2052: paid_2002, 2053: 5}
        evs = []
        for r in d.product_bundle.events:
            if r.event_id in amts:
                r = replace(r, payload=(r.payload[0], amts[r.event_id]))
            if r.event_id == 2005:
                r = replace(r, economic_at=17, available_at=17)
            if r.available_at <= horizon:
                evs.append(r)
        return (
            replace(
                src,
                financial=replace(
                    d,
                    as_of=horizon,
                    product_bundle=replace(d.product_bundle, events=tuple(evs)),
                    operations=tuple(r for r in d.operations if r.available_at <= horizon),
                    carry_bundle=replace(d.carry_bundle, events=tuple(r for r in d.carry_bundle.events if r.available_at <= horizon)),
                    order_bundle=replace(d.order_bundle, recorded_reports=tuple(r for r in d.order_bundle.recorded_reports if r.available_at <= horizon)),
                ),
            ),
            pl,
        )

    src, pl = build(cut)
    whole, _ = build(37)
    return src, whole, pl, cut


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("hedged", [False, True])
@pytest.mark.parametrize("paid_2002", [1, 3, 5])
def test_ag363_h1_owner_paid_amount_shift_claims_and_currencies(
    request, cross: bool, hedged: bool, paid_2002: int
):
    source, whole, plan, cut = _custom_tape(cross, hedged, paid_2002)
    ev2004 = next(e for e in source.financial.product_bundle.events if e.event_id == 2004)
    assert ev2004.payload == (2002, paid_2002)

    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    early_req = correction_suffix(prior, whole, cut, 18, False)
    with NativeFinancialStreamSessionV2(early_req, **config(prior, plan)) as owner:
        k1 = known_book(owner, cut)
        inter = owner.result(finalize=True).with_action_fx_basis((early_req,))
    inter_claims = {int(k): list(v) for k, v in claims(inter).items()}

    options = config(inter, plan)
    root, mid, tail = (correction_suffix(inter, whole, 18, at, False) for at in (18, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, 18) == {}
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, options) as owner:
        owner.append(mid, expected_generation=0)
        k2 = known_book(owner, 18)
        mid_claims = {int(k): list(v) for k, v in claims(owner.result()).items()}
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        k3 = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert k1 | k2 | k3 == views
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    assert_foreign_outcomes(final, horizon=37, hedged=hedged)

    cp = [
        [int(r["operation_id"]), int(r["account"]), int(r["currency"]), int(r["after_count"] - r["before_count"])]
        for r in _rows(final, "account.cash_postings")
        if r["operation_id"] in (50, 51)
    ]
    got = {
        "inter_claims": inter_claims,
        "mid_claims": mid_claims,
        "fin_claims": {int(k): list(v) for k, v in claims(final).items()},
        "settlement_postings": cp,
    }
    exp = {
        "inter_claims": {2002: [5, 5 - paid_2002, 0]} if paid_2002 < 5 else {},
        "mid_claims": {2002: [0, -paid_2002, 1], 2003: [-10, -5, 1] if hedged else [10, 5, 1]},
        "fin_claims": {2002: [0, 0, 1], 2003: [-10, 0, 1] if hedged else [10, 0, 1]},
        "settlement_postings": [
            [50, 0, 1, -124], [50, 0, 0, 372], [50, 0, 0, -1],
            [51, 1, 1, -92 if hedged else -108],
            [51, 1, 0, 92 if hedged else 108],
            [51, 1, 0, -1],
        ],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["settlement_postings"][0][2] = 0
    assert _first_diff(bad, exp) == "settlement_postings"

    _record(
        {
            "round": "AG363",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "hedged": hedged, "paid_2002": paid_2002},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("hedged", [False, True])
def test_ag363_h2_reg_paid_expiry_reopens_original_claims(request, hedged: bool):
    source, whole, plan, cut = paid_expiry_tape(True, hedged, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        known_book(owner, cut)
        owner.append(mid, expected_generation=0)
        known_book(owner, cut)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    assert claims(final) == {2002: (0, 0, 1), 2003: (-10, 0, 1) if hedged else (10, 0, 1)}
    _record(
        {
            "round": "AG363",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"hedged": hedged},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag363_h3_resend_old_revision_rejected(request, cross: bool):
    source, whole, plan, cut = paid_expiry_tape(cross, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    old_ev = next(r for r in source.financial.product_bundle.events if r.event_id == 2002)
    bad_mid = replace(
        mid,
        financial=replace(
            mid.financial,
            product_bundle=replace(mid.financial.product_bundle, events=(*mid.financial.product_bundle.events, old_ev)),
        ),
    )
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        known_book(owner, cut)
        state = owner.state()
        with pytest.raises(ValueError, match="existing carry times must be ordered"):
            owner.append(bad_mid, expected_generation=0)
        assert owner.state() == state
    _record(
        {
            "round": "AG363",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cross": cross},
            "expected": "ValueError",
        }
    )
