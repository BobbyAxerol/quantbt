"""AG313 independent audit: Trailing exit in two partial fills (entry=5 @ 100,
exit #1=partial @ 104, exit #2=5-partial @ 101), with funding bill fixed before
or after partial #1, THEN corrected/reversed (`funding_correction`, `-rate`) after
exit #2 closes, with a fixed late receipt and no reopening, verifying every
entitlement period, cash/position posting, wallet, NAV, and cold restore parity.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): partial in (1, 2, 4), fix in (8, 9),
    corr_rev in (-1, 1), cut in (8, 12).
    Independent oracle reconciles fills, funding_payments (revision 1 at
    either corrected rate), entitlements, cash_postings, NAV, and cold restore parity.
  - H2 [ENGINE] (regression, 4 cases): `test_funding_vintage_survives_partial_amend_and_cancel`
    subset (side in (-1, 1), fee in (1, -1), fix=15, visible=17, eligible=(5,3), cut=18).
  - H3 [GUARD] (new, 1 case): corrupted checkpoint SHA-256 rejected on restore.

Seed: 20261313.
Route: native Q121 AlgorithmTrailing + funding_correction + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import compound, restart, trial
from tests.q12116.test_owner_receipt_rights import dynamic
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261313


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "eligible", "payment_amount", "payment_revision", "nav"):
        if got[k] != exp[k]:
            return k
    return None


def _trial_corr(cut: int = 100, *, partial: int = 2, fix: int = 9, corr_rate: str | None = "-0.01"):
    base = trial(cut=cut, partial=partial, fix=fix)
    b = base.financial
    events = list(b.carry_bundle.events)
    if corr_rate is not None:
        corr = replace(
            _event(
                503,
                16,
                "funding_correction",
                (502,),
                rate=corr_rate,
                received=24,  # receipt clock moved past exit #2 (t=12/15)
                causes=(502,),
            ),
            revision=1,
        )
        if corr.available_at <= cut:
            events.append(corr)
    return FinancialExecutionRequestV1(
        financial=replace(b, carry_bundle=CarryBundle(tuple(events)))
    )


@pytest.mark.parametrize("partial", [1, 2, 4])
@pytest.mark.parametrize("fix", [8, 9])
@pytest.mark.parametrize("corr_rev", [-1, 1])
@pytest.mark.parametrize("cut", [8, 12])
def test_ag313_h1_trailing_two_part_exit_funding_correction_and_restore(
    request, partial: int, fix: int, corr_rev: int, cut: int
):
    corr_rate = "-0.01" if corr_rev == -1 else "0.02"
    full = _trial_corr(cut=100, partial=partial, fix=fix, corr_rate=corr_rate)
    original = _simulate(full)
    after = restart(_trial_corr(cut=cut, partial=partial, fix=fix, corr_rate=corr_rate), full)
    assert reports(original) == reports(after)
    for page in (
        "account.cash_postings",
        "account.position_postings",
        "carry.funding_payments",
        "carry.entitlements",
    ):
        assert (
            original.financial_audit_page(page, 0)["rows"]
            == after.financial_audit_page(page, 0)["rows"]
        )

    got_fills = [
        [r["economic_at"], r["received_at"], r["fill_delta_lots"]]
        for r in reports(after)
        if r["fill_delta_lots"]
    ]
    exp_fills = [[4, 7, 5], [8, 11, partial], [12, 15, 5 - partial]]
    eligible = 5 if fix == 8 else 5 - partial
    # rate = -0.01 -> +eligible credit; rate = +0.02 -> -2 * eligible debit
    exp_amt = eligible if corr_rev == -1 else -2 * eligible
    exp_nav = 20000 + 4 * partial + (5 - partial) + exp_amt

    pay_rows = after.financial_audit_page("carry.funding_payments", 0)["rows"]
    ent_rows = after.financial_audit_page("carry.entitlements", 0)["rows"]
    assert len(pay_rows) == 1 and len(ent_rows) == 1
    pay = pay_rows[0]
    ent = ent_rows[0]

    got = {
        "fills": got_fills,
        "eligible": int(ent["lots"]),
        "payment_amount": int(pay["amount"]),
        "payment_revision": int(pay["revision"]),
        "nav": int(after.nav),
    }
    exp = {
        "fills": exp_fills,
        "eligible": eligible,
        "payment_amount": exp_amt,
        "payment_revision": 1,
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["payment_amount"] += 1
    assert _first_diff(bad, exp) == "payment_amount"

    _record(
        {
            "round": "AG313",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"partial": partial, "fix": fix, "corr_rev": corr_rev, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [1, -1])
def test_ag313_h2_reg_funding_vintage_survives_amend_cancel(request, side: int, fee: int):
    def tape(at: int = 60):
        return compound(
            side=side, fix=15, at=17, cut=at, rate="0.01" if fee == 1 else "-0.01"
        )

    value = replace(dynamic(side, 10, 4, 2), financial_request=tape())
    expected = value.simulate()
    restored = restart(tape(18), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding
    assert wallets(split) == {(0, 1): (20000 - 11 * fee + side * 8, 0)}
    _record(
        {
            "round": "AG313",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "fee": fee},
        }
    )


def test_ag313_h3_corrupted_stream_checkpoint_rejected(request):
    prefix = trial(cut=8, partial=2, fix=8)
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        packet = session.checkpoint(caller_schema="qbt.funding-cross.v1", caller_state=b"v1")
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        NativeFinancialStreamSessionV2.restore(
            prefix,
            packet,
            expected_sha256="f" * 64,
            caller_schema="qbt.funding-cross.v1",
        )
    _record(
        {
            "round": "AG313",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "expected": "ValueError",
        }
    )
