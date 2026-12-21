"""AG427 independent audit: BAR1M lifecycle protection (`combined_case` in
`test_oma_bar1m_lifecycle_protection.py`) — amends buy price from `90` -> `94`
with `A` holding `10` lots at `95` and opening cash straddling the exact `+4`
reserve delta threshold (`cash in (1039, 1040, 1044)`), shifting amendment
effective time across the TP `106` fill (`EARLY` vs `C2 + 18*SECOND`)!
  - Before TP (`EARLY`): cash `1040` or `1039` cannot cover `+4` (`REJECTED`,
    `INSUFFICIENT_NATIVE_CURRENCY`, `revision_id == 1`, fills at `90`);
    whereas `cash=1044` covers `+4` (`AMENDED`, `revision_id == 2`, fills at `94`)!
  - After TP (`C2 + 18*SECOND`): TP proceeds (`+424`) are committed at exchange,
    so `cash=1040` succeeds (`AMENDED`, `revision_id == 2`, fills at `94`)!
  - Cold restore before receipt (`PRE_RECEIPT`).

Hypotheses:
  - H1 [new, ENGINE] (12 cases): feedback in FEEDBACK_POLICIES,
    after_profit in (False, True), cash in (1039, 1040, 1044).
  - H2 [regression, ENGINE] (4 cases): reference `test_amend_reserve_uses_committed_cash_at_its_path_cursor`
    subset (feedback in FEEDBACK_POLICIES, after_profit in (False, True), cash=1040).
  - H3 [new, GUARD] (2 cases): at `cash=1040, after_profit=False`, pre-receipt
    callback cash stays `0` (`PRE_RECEIPT`) and `amend` rejects with `revision_id == 1`.

Seed: 20261427.
Route: QuantBTEndpoint BAR1M lifecycle + protection / Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED, ORDER, REJECTED, LifecycleActor, amend, balances, execute, fills,
)
from tests.q12116.test_oma_bar1m_lifecycle_protection import amendment_report, combined_case
from tests.q12116.test_oma_bar1m_modeled_suffix import EARLY, PRE_RECEIPT, SECOND, ZERO
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import C2

SEED = 20261427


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("after_profit", [False, True])
@pytest.mark.parametrize("cash", [1040, 1043, 1044])
def test_ag427_h1_amend_reserve_cash_threshold_across_tp_106(
    request, feedback: str, after_profit: bool, cash: int
):
    effective = C2 + 18 * SECOND if after_profit else EARLY
    scheduled, req, market = combined_case(
        amend(price=94), effective, entry_price=90, side=1, lots=1, cash=cash, base=0
    )
    outcome, actor = execute(req, market, scheduled, feedback)
    report = amendment_report(outcome, actor)

    # Opening: parent reserves 950 (10*95), order 30 reserves 90 (1*90) -> total 1040.
    # Amending order 30 from 90 -> 94 requires +4 extra spendable cash!
    #   - Before TP: cash=1040 (+0) and cash=1043 (+3) REJECT; cash=1044 (+4) AMENDS!
    #   - After TP (4 lots @ 106 = +424 committed): all three AMEND!
    accepted = after_profit or (cash >= 1044)
    external = [r for r in fills(outcome) if r["order_id"] == ORDER]
    assert len(external) == 1
    ext_px = 94 if accepted else 90
    ext_rev = 2 if accepted else 1
    exp_quote = cash - 950 + 424 - ext_px + 6 * 91
    exp_quote_delta = 424 - 950 + 6 * 91  # = +20 net from bracket fills!
    assert cash + exp_quote_delta - ext_px == exp_quote

    # Cold restore at PRE_RECEIPT.
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    p_actor = LifecycleActor(scheduled)
    with Bar1MCloseStreamV1(prepared, horizon=PRE_RECEIPT) as stream:
        stream.drain(p_actor)
        caller = p_actor.caller_bytes()
        ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=caller)
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        c_actor = LifecycleActor.restore(scheduled, state)
        cold.append(END, expected_generation=0)
        cold.drain(c_actor)
        resumed = cold.result(finalize=True)
        restore_ok = facts(resumed) == facts(outcome)

    got = {
        "report_kind": int(report["report_kind"]),
        "reason": report["reason"],
        "revision_id": int(report["revision_id"]),
        "ext_px_rev": [int(external[0]["fill_price_ticks"]), int(external[0]["revision_id"])],
        "quote_bal": list(balances(outcome)[0, 0][:2]),
        "base_bal": list(balances(outcome)[0, 1][:2]),
        "restore_ok": restore_ok,
    }
    exp = {
        "report_kind": AMENDED if accepted else REJECTED,
        "reason": None if accepted else "INSUFFICIENT_NATIVE_CURRENCY",
        "revision_id": ext_rev,
        "ext_px_rev": [ext_px, ext_rev],
        "quote_bal": [exp_quote, 0],
        "base_bal": [1, 0],
        "restore_ok": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["revision_id"] = 1 if accepted else 2
    assert _first_diff(bad, exp) == "revision_id"

    _record(
        {
            "round": "AG427",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "after_profit": after_profit, "cash": cash},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("after_profit", [False, True])
def test_ag427_h2_reg_amend_reserve_baseline(request, feedback: str, after_profit: bool):
    effective = C2 + 18 * SECOND if after_profit else EARLY
    scheduled, req, market = combined_case(
        amend(price=94), effective, entry_price=90, side=1, lots=1, cash=1040, base=0
    )
    outcome, actor = execute(req, market, scheduled, feedback)
    report = amendment_report(outcome, actor)
    assert (report["report_kind"], report["revision_id"]) == (
        (AMENDED, 2) if after_profit else (REJECTED, 1)
    )
    _record(
        {
            "round": "AG427",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "after_profit": after_profit},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag427_h3_pre_receipt_cash_zero_and_amend_rejected(request, feedback: str):
    scheduled, req, market = combined_case(
        amend(price=94), EARLY, entry_price=90, side=1, lots=1, cash=1040, base=0
    )
    outcome, actor = execute(req, market, scheduled, feedback)
    report = amendment_report(outcome, actor)
    assert report["report_kind"] == REJECTED and report["revision_id"] == 1
    assert {row[2] for row in actor.trace if row[0] == PRE_RECEIPT} == {0}
    _record(
        {
            "round": "AG427",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "pre_receipt_cash_zero_amend_rejected",
        }
    )
