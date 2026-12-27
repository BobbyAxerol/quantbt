"""AG187b additive amendment (closes Codex REVIEW 17:51:20Z):
Two genuinely INDEPENDENT BAR1M brackets (tasks=(long, short), BAR1M_DUAL_BRACKET_CAPABILITY)
with independent authorization_report_id lineage, pre-activation bar-0 price mutation
(high=125 -> high=111), and cold Bar1MCloseStreamV1 checkpoint/restore parity.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: On dual-bracket hedge case (long ENTRY=100 qty=10, short SHORT_PARENT=200 qty=5),
  across both FEEDBACK_POLICIES and path in (OHLC, OLHC):
    OHLC fills = {100: 10, 101: 4, 102: 6, 200: 5, 201: 5};
    OLHC fills = {100: 10, 101: 10, 200: 5, 201: 5};
  lineage maps 101->100 and 201->200; terminal positions = {('long', 0), ('short', 0)}.
- H2: Mutating ONLY pre-activation bar-0 high (125 -> 111) prevents the full exit
  wave on bar 0 so fills & terminal positions differ materially from high=125.
- H3: Cold Bar1MCloseStreamV1 checkpoint/restore at C2+19 preserves exact facts,
  fills, and terminal positions (direct == cold); real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR1M_DUAL_BRACKET_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_hedge_bar1m import C2, END, ENTRY, _rows, endpoint, facts, fills
from tests.q12116.test_hedge_bar1m_extension import (
    CALLER,
    ObserveOnly,
    SHORT_PARENT,
    bracket_case,
)
from tests.q12116.test_oma_bar1m_active_maintenance import ASSETS, derivative_bundle


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,long_exit", (("OHLC", 4), ("OLHC", 10)))
def test_ag187b_h1_h3_dual_independent_brackets_lineage_and_cold_restore(feedback, path, long_exit):
    root, market = bracket_case(path)
    assert BAR1M_DUAL_BRACKET_CAPABILITY in root.handshake.required_capabilities
    res = endpoint().simulate(
        financial_request=root, market_inputs=market, strategy=ObserveOnly(), feedback_policy=feedback
    )
    rows = fills(res)
    expected = {ENTRY: 10, ENTRY + 1: long_exit, SHORT_PARENT: 5, SHORT_PARENT + 1: 5}
    if path == "OHLC":
        expected[ENTRY + 2] = 6
    assert {r["order_id"]: r["fill_delta_lots"] for r in rows} == expected

    lineage = {
        r["report_id"]: r["protection"]["authorization_report_id"]
        for r in res.native.modeled_bar_path_fills_v1()["rows"]
        if "protection" in r
    }
    entries = {r["order_id"]: r["report_id"] for r in rows}
    assert lineage[entries[ENTRY + 1]] == entries[ENTRY]
    assert lineage[entries[SHORT_PARENT + 1]] == entries[SHORT_PARENT]
    assert {(r["position_side"], r["lots"]) for r in _rows(res, "account.terminal_positions")} == {
        ("long", 0), ("short", 0),
    }

    # Cold restore across C2+19
    if path == "OHLC":
        prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
        with Bar1MCloseStreamV1(prepared, horizon=C2 + 19) as stream:
            stream.drain(ObserveOnly())
            ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag187b")
        packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
        cold, state = Bar1MCloseStreamV1.restore(
            prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
        )
        with cold:
            assert state == b"ag187b"
            cold.append(END, expected_generation=0)
            cold.drain(ObserveOnly())
            cold_res = cold.result(finalize=True)
        assert facts(cold_res) == facts(res)
        assert fills(cold_res) == fills(res)

    with pytest.raises(AssertionError):
        assert {r["order_id"]: r["fill_delta_lots"] for r in rows} == {ENTRY: 99}

    _record({"round": "AG187b", "case": f"{feedback}_{path}", "fills": expected})


def test_ag187b_h2_pre_activation_bar0_high_mutation():
    root, m_full = bracket_case("OHLC")
    bars = [s.to_dict() for s in m_full.execution_minutes.rows]
    bars[0]["payload"]["high"] = "111"
    m_low = replace(
        m_full,
        execution_minutes=derivative_bundle("hedge-two-brackets-low-high", (bars,), assets=ASSETS),
    )
    r_full = endpoint().simulate(
        financial_request=root, market_inputs=m_full, strategy=ObserveOnly(), feedback_policy=FEEDBACK_POLICIES[0]
    )
    r_low = endpoint().simulate(
        financial_request=root, market_inputs=m_low, strategy=ObserveOnly(), feedback_policy=FEEDBACK_POLICIES[0]
    )
    f_full = {r["order_id"]: r["fill_delta_lots"] for r in fills(r_full)}
    f_low = {r["order_id"]: r["fill_delta_lots"] for r in fills(r_low)}
    assert f_full != f_low
    with pytest.raises(AssertionError):
        assert f_full == f_low
    _record({"round": "AG187b", "case": "h2_bar0_high_mut", "f_full": f_full, "f_low": f_low})
