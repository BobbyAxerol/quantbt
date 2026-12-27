"""AG330 independent audit: OMA BAR1M cross-minute maintenance — varying mark
only, depth only, and funding-before-arrival across exact 1-ns quote age
boundary (`quote_age = (ARRIVAL_AT - QUOTE_AT) + age_margin_ns` for `0` vs `1`
ns) across both feedback policies, with cold `Bar1MCloseStreamV1.restore` at
`horizon=C3` when breached, plus real contract guards.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    variant in (reduce, zero_depth, mark_recovers, funding_before),
    age_margin_ns in (0, 1).
    Verifies exact cash, reserved, position lots, realized PnL, fees, receipt
    clocks, cold restore parity, and single-field mutation on real `got`.
  - H2 [regression, ENGINE] (2 cases): `test_cross_minute_pending_native_witness_restores`
    (feedback in FEEDBACK_POLICIES, horizon=C3).
  - H3 [new, GUARD] (3 cases): sealed-boundary `arrival_at=C3`, 1-ns stale
    quote (`ARRIVAL_AT - QUOTE_AT - 1`), and missing native capability.

Seed: 20261330.
Route: native Q121 Bar1MCloseStreamV1 cross-minute maintenance (WT=True).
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
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_CROSS_MINUTE_CAPABILITY
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_oma_bar1m_active_maintenance import C2, C3, END, ENTRY, RECEIPT, RiskActor
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_cross_minute_maintenance import (
    ARRIVAL_AT,
    ARRIVAL_ORDER,
    CALLER,
    QUOTE_AT,
    cash_and_position,
    cross_minute_case,
    execute,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _clock, _rows

SEED = 20261330


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cash", "reserved", "lots", "realized", "fees"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "variant,first_mark,future_mark,depth,funded,exp_tuple",
    [
        ("reduce", "65", "65", 4, False, (160, 0, 6, -136)),
        ("zero_depth", "65", "65", 0, False, (298, 0, 10, 0)),
        ("mark_recovers", "65", "80", 4, False, (298, 0, 10, 0)),
        ("funding_before", "65", "65", 4, True, (158, 0, 6, -136)),
    ],
)
@pytest.mark.parametrize("age_margin_ns", [0, 1])
def test_ag330_h1_cross_minute_mark_depth_1ns_age_boundary_restore(
    request, feedback: str, variant: str, first_mark: str, future_mark: str,
    depth: int, funded: bool, exp_tuple, age_margin_ns: int
):
    # Exact boundary quote_age: ARRIVAL_AT - QUOTE_AT + age_margin_ns (valid for >= 0).
    quote_age = (ARRIVAL_AT - QUOTE_AT) + age_margin_ns
    req, inputs = cross_minute_case(
        first_mark=first_mark,
        future_mark=future_mark,
        depth=depth,
        funded=funded,
        quote_age=quote_age,
    )
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    assert BAR1M_CROSS_MINUTE_CAPABILITY in prepared.request.handshake.required_capabilities
    result, actor = execute(req, inputs, feedback)

    cash, resv, lots, realized = cash_and_position(result)
    reduction = exp_tuple[2] == 6
    fees = [int(r["count"]) for r in _rows(result, "account.fees")]
    exp_fees = [2, 2] if reduction else [2]
    got = {"cash": int(cash), "reserved": int(resv), "lots": int(lots), "realized": int(realized), "fees": fees}
    exp = {"cash": exp_tuple[0], "reserved": exp_tuple[1], "lots": exp_tuple[2], "realized": exp_tuple[3], "fees": exp_fees}
    assert _first_diff(got, exp) is None

    if reduction:
        recv_at = C4 + (25 if funded else 20)
        assert _clock(fills(result)[-1]) == (C4, C4, recv_at)
        assert actor.fill_views[-1][:3] == [recv_at, 6, exp_tuple[0]]
    elif not depth:
        term, = [r for r in reports(result) if r["order_id"] == ARRIVAL_ORDER and r["reason"] == "NO_TRADABLE_REMAINDER"]
        assert term["terminal_unfilled_count"] == 10

    # Cold restore check at horizon=C3 when breached
    if variant in ("reduce", "funding_before") and age_margin_ns == 0:
        w_actor = RiskActor()
        with Bar1MCloseStreamV1(prepared, horizon=C3) as warm:
            warm.drain(w_actor)
            ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=w_actor.caller())
        archive = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
        restored, caller = Bar1MCloseStreamV1.restore(
            prepared, archive, expected_sha256=archive.fingerprint, caller_schema=CALLER
        )
        with restored:
            r_actor = RiskActor.restore(caller)
            restored.append(END, expected_generation=0)
            restored.drain(r_actor)
            assert facts(restored.result(finalize=True)) == facts(result)

    bad = deepcopy(got)
    bad["cash"] += 1
    assert _first_diff(bad, exp) == "cash"

    _record(
        {
            "round": "AG330",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "variant": variant,
                "age_margin_ns": age_margin_ns,
                "quote_age": quote_age,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag330_h2_reg_pending_native_witness_restore(request, feedback: str):
    req, inputs = cross_minute_case()
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    expected, expected_actor = execute(req, inputs, feedback)
    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3) as warm:
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
    archive = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    restored, caller = Bar1MCloseStreamV1.restore(
        prepared, archive, expected_sha256=archive.fingerprint, caller_schema=CALLER
    )
    with restored:
        r_actor = RiskActor.restore(caller)
        restored.append(END, expected_generation=0)
        restored.drain(r_actor)
        assert facts(restored.result(finalize=True)) == facts(expected)
        assert r_actor.caller() == expected_actor.caller()
    _record(
        {
            "round": "AG330",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("guard_kind", ["sealed_boundary", "stale_1ns", "missing_cap"])
def test_ag330_h3_contract_guards(request, monkeypatch, guard_kind: str):
    feedback = FEEDBACK_POLICIES[0]
    if guard_kind == "sealed_boundary":
        with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*next minute"):
            prepare_bar1m_close(*cross_minute_case(arrival_at=C3), feedback_policy=feedback)
    elif guard_kind == "stale_1ns":
        # Exactly 1 ns short of ARRIVAL_AT -> must reject with BAR1M_RISK_QUOTE_CLOCK!
        with pytest.raises(ContractError, match="BAR1M_RISK_QUOTE_CLOCK"):
            prepare_bar1m_close(
                *cross_minute_case(quote_age=(ARRIVAL_AT - QUOTE_AT) - 1),
                feedback_policy=feedback,
            )
    else:
        prepared = prepare_bar1m_close(*cross_minute_case(), feedback_policy=feedback)
        hs = prepared.request.handshake
        desc = replace(
            hs,
            required_capabilities=tuple(
                c for c in hs.required_capabilities if c != BAR1M_CROSS_MINUTE_CAPABILITY
            ),
        )
        monkeypatch.setitem(
            sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(desc))
        )
        with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY.*bar1m_cross_minute_maintenance_v1"):
            Bar1MCloseStreamV1(prepared, horizon=C2)
    _record(
        {
            "round": "AG330",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard_kind": guard_kind},
        }
    )
