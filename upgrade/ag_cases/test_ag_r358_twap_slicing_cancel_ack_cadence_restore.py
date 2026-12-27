"""AG358 independent audit: TWAP slicing cancel ACK cadence — after child 100
fills 1 lot at `t=5`, cuts session at `cut in (7, 8)` (after last fill, before
cancel ACK), shifting ONLY `OrderBusinessResponse.received_at` (`ack in (9, 10,
11, 14, 16)`) across TWAP cadence (`4 ns`, deadline `15`), `mode in ("incremental",
"cumulative")`, and `locus="client"`. Independently records actual command
schedule (including actual child `order_id`s), fills, per-fill fees,
`known`/`actual` counts, reason, and cold restore parity.

Hypotheses:
  - H1 [new, ENGINE] (20 cases): ack in (9, 10, 11, 14, 16), mode in ("incremental", "cumulative"),
    cut in (7, 8), outcome="cancel_accepted", locus="client".
  - H2 [regression, ENGINE] (4 cases): `test_twap_release_on_confirmation_only` subset
    (ack in (9, 14), outcome="cancel_accepted", locus in ("client", "native")).
  - H3 [new, GUARD] (2 cases): before cancel ACK receipt (`horizon=8`), prefix
    shows `working==0, pending==1` under `cancel_accepted` vs `actual working==1`
    under `cancel_rejected` (ack in (11, 14)).

Seed: 20261358.
Route: native Q121 NativeFinancialStreamSessionV2 + AlgorithmSlicing(twap=True).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import commands
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_feedback_budget import actions, counts, ledger, replay, slicing
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261358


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


@pytest.mark.parametrize("ack", [9, 10, 11, 14, 16])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cut", [7, 8])
def test_ag358_h1_twap_cancel_ack_shifts_next_child_and_restore(
    request, ack: int, mode: str, cut: int
):
    raw = slicing(ack, outcome="cancel_accepted", locus="client", mode=mode)
    resp, = raw.order_bundle.business_response_plan.responses
    assert resp.economic_at == 6 and resp.available_at == 7
    assert resp.received_at == ack and resp.effective_at == 7 and resp.outcome == "cancel_accepted"
    assert raw.order_bundle.profile.report_mode == mode
    assert raw.order_bundle.algorithm_bundle.tasks[0].deadline_at == 15

    warm, cold, batch = replay(raw, cut)
    actual_cmds = [[int(c["order_id"]), int(c["command_kind"]), int(c["requested_at"])] for c in commands(cold)]
    actual_places = [[int(c["order_id"]), int(c["requested_at"])] for c in commands(cold) if c["command_kind"] == 0]
    actual_fills = [[int(oid), int(px), int(q)] for oid, px, q in fills(cold)]
    actual_fees = [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()]
    known_c = list(counts(cold, "known"))
    actual_c = list(counts(cold, "actual"))
    reasons = list(cold.native.order_execution.algorithms.reasons)

    # Independent oracle for TWAP cadence=4, deadline=15, child 100 cancel ACK at `ack`:
    exp_place_times = [2] + ([ack] if ack < 15 else []) + [t for t in (10, 14) if t > ack]
    exp_places = [[100 + i, t] for i, t in enumerate(exp_place_times)]
    ledger(cold, [(100, 100, 1)], 0)

    got = {
        "places": actual_places,
        "child_order_ids": [p[0] for p in actual_places],
        "fills": actual_fills,
        "per_fill_fees": actual_fees,
        "known_counts": known_c,
        "actual_counts": actual_c,
        "reasons": reasons,
        "cmd_count": len(actual_cmds),
    }
    exp = {
        "places": exp_places,
        "child_order_ids": [p[0] for p in exp_places],
        "fills": [[100, 100, 1]],
        "per_fill_fees": [1],
        "known_counts": [1, 0, 0, 0, 4],
        "actual_counts": [1, 0, 0, 0, 4],
        "reasons": ["DEADLINE_INCOMPLETE"],
        "cmd_count": 2 * len(exp_places),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["child_order_ids"][0] = 999
    assert _first_diff(bad, exp) == "child_order_ids"

    _record(
        {
            "round": "AG358",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "ack": ack,
                "mode": mode,
                "cut": cut,
                "ack_economic_at": 6,
                "ack_effective_at": 7,
                "ack_received_at": ack,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("ack", [9, 14])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag358_h2_reg_twap_release_on_confirmation_only(request, ack: int, locus: str):
    release = ack if locus == "client" else 7
    for out in replay(slicing(ack, "cancel_accepted", locus), 8):
        places = [t for kind, t in actions(out) if kind == 0]
        assert places == [2] + ([release] if release < 15 else []) + [t for t in (10, 14) if t > release]
        ledger(out, [(100, 100, 1)], 0)
        assert counts(out, "known") == counts(out, "actual") == (1, 0, 0, 0, 4)
    _record(
        {
            "round": "AG358",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"ack": ack, "locus": locus},
        }
    )


@pytest.mark.parametrize("ack", [11, 14])
@pytest.mark.parametrize("outcome", ["cancel_rejected", "cancel_accepted"])
def test_ag358_h3_before_cancel_ack_does_not_release_early(request, ack: int, outcome: str):
    with NativeFinancialStreamSessionV2(_audited(slicing(ack, outcome=outcome), 8)) as session:
        _advance(session)
        out = session.result(finalize=False)
    if outcome == "cancel_rejected":
        ledger(out, [(100, 100, 1)] * 2, 101)
        assert counts(out, "known") == (2, 0, 1, 2, 0)
        assert counts(out, "actual") == (2, 1, 0, 2, 0)
    else:
        ledger(out, [(100, 100, 1)], 0)
        assert counts(out, "known") == (1, 0, 2, 2, 0)
        assert counts(out, "actual") == (1, 0, 0, 4, 0)
    _record(
        {
            "round": "AG358",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"ack": ack, "outcome": outcome},
            "expected": "no_early_release",
        }
    )
