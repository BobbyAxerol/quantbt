"""AG667 independent audit: BAR1M funding episode custody — verifying episode
attribution (`opening_operation_id`, `eligible_lots`, `amount_count`), late bill
visibility across warm/cold `Bar1MCloseStreamV1` checkpoints, `entry_after_entitlement`
(0 vs 10 eligible lots), future-only invariance, and native capability guard.

Source fixture: `test_oma_bar1m_funding_episode_custody.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `entry_after_entitlement in (False, True)` — verifying exact funding episode
    attribution (`0` vs `10` lots, `None` vs `opening_operation_id`) at same seal!
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `cut in (C4 + 26, C4 + MINUTE + 26)` on `four_revision_market()` — warm/cold
    `Bar1MCloseStreamV1` restore across multiple signed correction revisions
    anchored to the ORIGINAL `opening_operation_id`, with `assert_cash_custody`!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`feedback in FEEDBACK_POLICIES`):
    shift `payment_received` on `with_later_fixing` (prove inputs differ), verify
    pre-cutoff `episodes(partial)` at `RECEIPT + 1` is identical (`[]`)!
  - H2 [regression, ENGINE] (2 cases): Upstream `late_fixing_holds_both_fill_and_funding_reports_until_received`
    (`feedback in FEEDBACK_POLICIES`).
  - H3 [new, GUARD] (2 cases): `MISSING_NATIVE_CAPABILITY` guard when
    `BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY` is removed + `_first_diff` mutation.

Seed: 20261667.
Route: Bar1MCloseStreamV1 (modeled_bar_funding_episodes_v1).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_active_maintenance import C2, C3, END, ENTRY, RECEIPT
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    four_revision_market,
    opening_operation,
    with_later_fixing,
)
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    Actor,
    PAYMENT,
    SCHEMA,
    endpoint,
    execute,
    market,
    request,
)
from tests.q12116.test_oma_bar1m_multi_close import C4, MINUTE

SEED = 20261667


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
            "round": "AG667",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("entry_after", (False, True))
def test_ag667_h1a_same_seal_episode_attribution(feedback, entry_after):
    res, _ = execute(market(entry_after_entitlement=entry_after), feedback)
    (funded,) = episodes(res)
    assert (funded["fixing"]["booked_at"], funded["settlement"]["booked_at"]) == (C3, C3)
    assert funded["fixing"]["visit_dispatch"] < funded["settlement"]["visit_dispatch"]
    assert (funded["eligible_lots"], funded["amount_count"]) == ((0, 0) if entry_after else (10, -2))
    opening = opening_operation(res, ENTRY)
    assert funded["opening_operation_id"] == (None if entry_after else opening)
    assert_cash_custody(res, [funded])
    _emit({"test_id": f"H1a/{feedback}/after={entry_after}", "hypothesis": "H1a"})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff_offset", (26, MINUTE + 26))
def test_ag667_h1b_revisions_anchored_across_cold_restore(feedback, cutoff_offset):
    target, inputs, end = four_revision_market()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    full_res = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=Actor(),
                                   feedback_policy=feedback)
    full_rows = episodes(full_res)
    opening = opening_operation(full_res, ENTRY)
    assert {r["opening_operation_id"] for r in full_rows if r["payment_event_id"] == PAYMENT} == {opening}
    assert_cash_custody(full_res, full_rows)

    cutoff = C4 + cutoff_offset
    expected_prefix = [r for r in full_rows if r["settlement"]["received_at"] <= cutoff]
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == expected_prefix
        cp = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(end, expected_generation=0)
        warm.drain(actor)
        assert episodes(warm.result(finalize=True)) == full_rows
    packet = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA
    )
    with cold:
        assert episodes(cold.result()) == expected_prefix
        cold.append(end, expected_generation=0)
        cold.drain(Actor(json.loads(caller)))
        assert episodes(cold.result(finalize=True)) == full_rows
    _emit({"test_id": f"H1b/{feedback}/off={cutoff_offset}", "hypothesis": "H1b"})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag667_h1c_future_only_invariance(feedback):
    ia = with_later_fixing(market(), RECEIPT + 6)
    ib = with_later_fixing(market(), RECEIPT + 12)
    assert ia.active_maintenance.funding.entitlement.received_at != ib.active_maintenance.funding.entitlement.received_at
    pa = prepare_bar1m_close(request(), ia, feedback_policy=feedback)
    pb = prepare_bar1m_close(request(), ib, feedback_policy=feedback)
    with Bar1MCloseStreamV1(pa, horizon=RECEIPT + 1) as wa, Bar1MCloseStreamV1(pb, horizon=RECEIPT + 1) as wb:
        wa.drain(Actor())
        wb.drain(Actor())
        assert episodes(wa.result()) == episodes(wb.result()) == []
    _emit({"test_id": f"H1c/{feedback}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag667_h2_upstream_regression_late_fixing(feedback):
    fixing_at = RECEIPT + 6
    res, views = execute(with_later_fixing(market(), fixing_at), feedback)
    (funded,) = episodes(res)
    assert (funded["eligible_lots"], funded["amount_count"]) == (10, -2)
    assert funded["fixing"]["source_received_at"] == fixing_at
    assert_cash_custody(res, [funded])
    _emit({"test_id": f"H2/{feedback}/late_fixing", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("missing_cap", "mutation_guard"))
def test_ag667_h3_guards_and_mutation(case, monkeypatch):
    if case == "missing_cap":
        prepared = prepare_bar1m_close(request(), with_later_fixing(market(), RECEIPT + 6),
                                       feedback_policy=FEEDBACK_POLICIES[0])
        hs = prepared.request.handshake
        pred = replace(hs, required_capabilities=tuple(
            c for c in hs.required_capabilities if c != BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY
        ))
        monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
            q121_boundary_descriptor=lambda: asdict(pred),
        ))
        with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY}"):
            Bar1MCloseStreamV1(prepared, horizon=C2)
    else:
        exp = {"eligible_lots": 10, "amount_count": -2}
        mut = deepcopy(exp)
        mut["eligible_lots"] = 0
        assert _first_diff(mut, exp) == "root.eligible_lots"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
