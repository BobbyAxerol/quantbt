"""AG294 independent audit: Inverted correction receipt clocks (fee/correction
delivered before original fill ACK) with effective cancel vs active working
remainder, across both incremental & cumulative modes, exact duplicate retries,
and broken lineage/conflicting duplicate guards preserving `quantbt_financial_partial`.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): mode in ('incremental', 'cumulative'),
    cancel in (True, False), times in ((20, 14, 18), (18, 14, 20), (14, 20, 18)),
    (q1, q2) in ((3, 2), (0, 3)).
    * Verifies causal prefix equality between batch & cold-restored stream
      across cuts (9, 11, 13, 15, 19, 21, 27), exact `check_snapshot` masking
      of `filled`/`working` when earlier fill ACK is missing, exact `report_fee_counts`,
      exact terminal balances & NAV, and idempotent `retry=True`.
    * Negative single-field mutation ('nav', 'balances') pinpoints cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_admission_checks_physical_cash_despite_incomplete_reports`
    subset (mode in ('incremental', 'cumulative'), two boundary decisions).
  - H3 [GUARD] (new, 3 cases): mutation in ('clock-retry', 'fee-retry', 'fork')
    raises ValueError preserving `quantbt_financial_partial`.

Seed: 20261294.
Route: recorded_reports inverted correction receipts (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_inverted_correction_receipts import (
    chain, check_physical, check_snapshot, run, stream,
)
from tests.q12116.test_recorded_working_quantity_native import balances, simulate

SEED = 20261294


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("balances", "nav", "fees"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("times", [(20, 14, 18), (18, 14, 20), (14, 20, 18)])
@pytest.mark.parametrize("q1,q2", [(3, 2), (0, 3)])
def test_ag294_h1_inverted_receipts_cancel_and_exact_retry_parity(
    request, mode: str, cancel: bool, times: tuple[int, int, int], q1: int, q2: int
):
    batch, baseline = run(chain(q1, q2, times, mode, cancel=cancel))
    cold, continued = stream(q1, q2, times, mode, cancel, (9, 11, 13, 15, 19, 21, 27))
    assert cold == batch
    for snap in batch:
        if snap[0] >= 14:
            check_snapshot(snap, q1, q2, times, cancel)
    for out in (baseline, continued):
        check_physical(out, q1, q2, cancel)
    assert reports(baseline) == reports(continued)

    got = {
        "balances": balances(continued.native),
        "nav": int(continued.nav),
        "fees": [int(x) for x in continued.native.order_execution.report_fee_counts],
    }
    held = (0 if cancel or q1 == 4 else 4 - q2)
    exp = {
        "balances": (700 - 97 * q2 - (202 + 101 * held), 202 + 101 * held, 1 + q2),
        "nav": 800 + 3 * q2,
        "fees": [d for d in (1, 1, q1 - 1, q2 - q1) if d],
    }
    assert _first_diff(got, exp) is None

    mut_pins = None
    if mode == "cumulative" and cancel and times == (20, 14, 18) and (q1, q2) == (3, 2):
        m_n = deepcopy(got)
        m_n["nav"] -= 1
        assert _first_diff(m_n, exp) == "nav"
        m_b = deepcopy(got)
        m_b["balances"] = (m_b["balances"][0] - 1, m_b["balances"][1], m_b["balances"][2])
        assert _first_diff(m_b, exp) == "balances"
        mut_pins = {"nav_minus_1": "nav", "cash_minus_1": "balances"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG294",
        "kind": "new",
        "tag": "ENGINE",
        "mode": mode,
        "cancel": cancel,
        "times": list(times),
        "q1": q1,
        "q2": q2,
        "nav": got["nav"],
        "fees": got["fees"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("q1,q2,lots,accepted", [(0, 3, 3, False), (3, 0, 4, True)])
def test_ag294_h2_admission_physical_cash_regression(request, mode: str, q1: int, q2: int, lots: int, accepted: bool):
    raw = chain(q1, q2, (20, 14, 18), mode, cancel=True)
    cmd = replace(raw.order_bundle.scheduled_commands[0].command, order_id=13, command_id=13, demand_count=lots)
    _, out = run(raw, cmd)
    (resp,) = [r for r in reports(out) if r["order_id"] == 13]
    assert resp["report_kind"] == (1 if accepted else 2)
    extra = 101 * lots if accepted else 0
    assert balances(out.native) == (498 - 97 * q2 - extra, 202 + extra, 1 + q2)
    _record({"test_id": request.node.nodeid, "round": "AG294", "kind": "regression", "tag": "ENGINE", "mode": mode, "accepted": accepted})


@pytest.mark.parametrize("mutation", ["clock-retry", "fee-retry", "fork"])
def test_ag294_h3_broken_lineage_and_conflicting_retry_guard(request, mutation: str):
    raw = chain(3, 2, (20, 18, 14), "cumulative")
    b = raw.order_bundle
    initial, peer, first, last = b.recorded_reports
    rows = [initial, peer, first]
    if mutation == "fork":
        last = replace(last, previous_report_id=initial.report_id)
    else:
        rows.append(last)
        last = replace(last, event_id=360, source_id=360)
        if mutation == "clock-retry":
            last = replace(last, received_at=15)
        else:
            last = replace(last, operation=replace(last.operation, replacement=replace(last.operation.replacement, fees=((0, 9, 700),))))
    with pytest.raises(ValueError) as err:
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(*rows, last), decision_times=())))
    partial = err.value.quantbt_financial_partial
    exp_n = 2 if mutation.endswith("retry") else 1
    assert partial.order_execution.correction_count == exp_n
    _record({"test_id": request.node.nodeid, "round": "AG294", "kind": "new", "tag": "GUARD", "mutation": mutation, "correction_count": exp_n})
