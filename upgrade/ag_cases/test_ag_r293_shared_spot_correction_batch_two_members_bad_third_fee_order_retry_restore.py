"""AG293 independent audit: Shared-wallet spot correction batch across two
members + third correction leg (across ALL 6 leg permutations), covering:
  - H1a [ENGINE] (new, 12 cases): perm in PERMS (6), fee_delta in (-1, 1).
    * First-time recorded replacement fee shift on leg 1202 is accepted under the
      recorded contract: verifies exact per-wallet delta on (0, 2), NAV, op IDs
      [1200, 1201, 1202], and report_fee_counts.
    * Retrying the same batch ID with a +/-1-unit replacement fee change after
      the clean batch is committed raises ValueError('DuplicateConflict'),
      preserving the entire first committed batch (`correction_count == 3`,
      exact wallet & report_fee_counts).
  - H1b [ENGINE] (new, 6 cases): perm in PERMS (6).
    * Invalid outer fee (`op.fees=((1, 17, 771),)`) on leg 1202 rejects
      atomically with `failed_operation=Some(30)`, preserving `original_prefix`
      (`correction_count == 0`, zero ops 1200..1202 posted).
    * Control drops bad batch and retries clean batch across cold
      checkpoint/restore cuts (19, 20, 29, 40), verifying exact `verify_book`
      state (holds, cash, op IDs 1200..1202, revisions).
    * Negative single-field mutations ('correction_count', 'wallet') pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `verify_book` clean batch across
    perm in ((0,1,2),(2,1,0)), interest in (0, 1).
  - H3 [GUARD] (new, 1 case): Forged `reservation_id=123` in replacement raises
    ValueError('reservation') with `correction_count == 0`.

Seed: 20261293.
Route: recorded_reports shared spot correction batch (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_shared_spot_correction_batch import (
    PERMS, audit_rows, collect, forged, original_prefix, scenario, simulate, verify_book,
)
from tests.q12116.test_spot_cross_market_revision_rights import wallet

SEED = 20261293


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("correction_count", "wallet", "op_ids"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("fee_delta", [-1, 1])
def test_ag293_h1a_replacement_fee_shift_per_wallet_delta_and_conflicting_retry(
    request, perm: tuple[int, int, int], fee_delta: int
):
    raw = scenario(perm=perm, retry=False)
    bund = raw.order_bundle
    *prefix, batch = bund.recorded_reports
    legs = list(batch.legs)
    idx = next(i for i, leg in enumerate(legs) if leg.members[0].operation.operation_id == 1202)
    leg = legs[idx]
    (m,) = leg.members
    op = m.operation
    rep = op.replacement
    f0, *rest = rep.fees
    shifted_fees = ((f0[0], f0[1] + fee_delta, f0[2]), *rest)
    legs[idx] = replace(leg, members=(replace(m, operation=replace(op, replacement=replace(rep, fees=shifted_fees))),))
    shifted_req = replace(raw, order_bundle=replace(bund, recorded_reports=(*prefix, replace(batch, legs=tuple(legs)))))

    out = simulate(shifted_req)
    counts = [int(x) for x in out.native.order_execution.report_fee_counts]
    op_ids = [int(r["operation_id"]) for r in audit_rows(out.native, "account.operations") if r["kind"] == "Correction"]
    assert out.native.order_execution.correction_count == 3
    assert wallet(out.native) == [(0, 1224, 0), (1, 4, 5), (2, 173 - fee_delta, 0)]
    assert int(out.nav) == 1997 - fee_delta
    assert op_ids == [1200, 1201, 1202]
    exp_corr_fees = [
        (-1 + fee_delta if i == idx else -1)
        for i in range(3)
        if (i != idx or -1 + fee_delta != 0)
    ]
    assert counts == [10, 2, 2, *exp_corr_fees]

    # Retrying same batch ID with +/-1-unit replacement fee change MUST raise DuplicateConflict
    raw_retry = scenario(perm=perm, retry=True)
    rb = raw_retry.order_bundle
    *r_prefix, r_batch = rb.recorded_reports
    r_legs = list(r_batch.legs)
    r_idx = next(i for i, lg in enumerate(r_legs) if lg.members[0].operation.operation_id == 1202)
    r_leg = r_legs[r_idx]
    (rm,) = r_leg.members
    rop = rm.operation
    rrep = rop.replacement
    rf0, *rrest = rrep.fees
    r_legs[r_idx] = replace(
        r_leg,
        members=(replace(rm, operation=replace(rop, replacement=replace(rrep, fees=((rf0[0], rf0[1] + fee_delta, rf0[2]), *rrest)))),),
    )
    conflict_req = replace(raw_retry, order_bundle=replace(rb, recorded_reports=(*r_prefix, replace(r_batch, legs=tuple(r_legs)))))
    with pytest.raises(ValueError, match="DuplicateConflict") as err:
        simulate(conflict_req)
    partial = err.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == 3
    assert wallet(partial) == [(0, 1224, 0), (1, 4, 5), (2, 173, 0)]
    assert list(partial.order_execution.report_fee_counts) == [10, 2, 2, -1, -1, -1]

    _record({
        "test_id": request.node.nodeid,
        "round": "AG293",
        "kind": "new",
        "tag": "ENGINE",
        "perm": list(perm),
        "fee_delta": fee_delta,
        "idx_in_perm": idx,
        "wallet_2_available": 173 - fee_delta,
        "nav": int(out.nav),
        "counts": counts,
        "duplicate_conflict_verified": True,
    })


@pytest.mark.parametrize("perm", PERMS)
def test_ag293_h1b_bad_third_leg_outer_fee_atomic_rollback_then_clean_retry_restore(
    request, perm: tuple[int, int, int]
):
    raw = scenario(perm=perm, retry=False)
    bund = raw.order_bundle
    *prefix, batch = bund.recorded_reports
    legs = list(batch.legs)
    idx = next(i for i, leg in enumerate(legs) if leg.members[0].operation.operation_id == 1202)
    leg = legs[idx]
    (m,) = leg.members
    op = replace(m.operation, fees=((1, 17, 771),))
    legs[idx] = replace(leg, members=(replace(m, operation=op),))
    bad_req = replace(raw, order_bundle=replace(bund, recorded_reports=(*prefix, replace(batch, legs=tuple(legs)))))

    with pytest.raises(ValueError, match="failed_operation=Some\\(30\\)") as err:
        simulate(bad_req)
    original_prefix(err.value.quantbt_financial_partial)

    # Control: drop bad batch & retry clean batch across cold checkpoint/restore cuts
    views, restored = collect(dict(perm=perm, retry=True), (19, 20, 29, 40))
    assert views
    verify_book(restored, 9, 1, 1, 1)

    got = {
        "correction_count": int(restored.native.order_execution.correction_count),
        "wallet": wallet(restored.native),
        "op_ids": [int(r["operation_id"]) for r in audit_rows(restored.native, "account.operations") if r["kind"] == "Correction"],
    }
    exp = {
        "correction_count": 3,
        "wallet": [(0, 1224, 0), (1, 4, 5), (2, 173, 0)],
        "op_ids": [1200, 1201, 1202],
    }
    assert _first_diff(got, exp) is None, (perm, got, exp)

    mut_pins = None
    if perm == (0, 1, 2):
        m_cc = deepcopy(got)
        m_cc["correction_count"] = 2
        assert _first_diff(m_cc, exp) == "correction_count"
        m_w = deepcopy(got)
        m_w["wallet"] = [(0, 1223, 0), (1, 4, 5), (2, 173, 0)]
        assert _first_diff(m_w, exp) == "wallet"
        mut_pins = {"correction_count": "correction_count", "wallet": "wallet"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG293",
        "kind": "new",
        "tag": "ENGINE",
        "perm": list(perm),
        "bad_idx_in_perm": idx,
        "op_ids": got["op_ids"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
@pytest.mark.parametrize("interest", [0, 1])
def test_ag293_h2_clean_batch_inventory_regression(request, perm: tuple[int, int, int], interest: int):
    q = 7 + interest
    out = simulate(scenario(q=q, a=1, b=1, fee=0, perm=perm, interest=interest, retry=True))
    verify_book(out, q, 1, 1, interest)
    _record({"test_id": request.node.nodeid, "round": "AG293", "kind": "regression", "tag": "ENGINE", "perm": list(perm), "interest": interest})


def test_ag293_h3_forged_reservation_guard(request):
    with pytest.raises(ValueError, match="reservation") as exc:
        simulate(forged(scenario(), 2, ((1, 77),)))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 0
    original_prefix(n)
    _record({"test_id": request.node.nodeid, "round": "AG293", "kind": "new", "tag": "GUARD", "guard": "forged_reservation_in_replacement"})
