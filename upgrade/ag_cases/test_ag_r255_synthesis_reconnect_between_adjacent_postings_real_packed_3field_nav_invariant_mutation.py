"""AG255 independent audit (final synthesis round of Goal quantbt-ag236-255):
Reconnect on p09_request RIGHT BETWEEN adjacent postings (cut1=13 between
FUNDING_AT=11 and client funding receipt at t=16!), comparing one-shot, warm,
cold (checkpoint/restore), and REAL carry167_packed_archive at cut1=13 & cut2=30!
Extract 100% from REAL packed archive pages vs independent integer oracle
(fills, fees (currency, count), funding, turnover, cash, lots, nav, clocks,
parent_id=correlation_id). Independently mutate THREE fields while keeping
NAV == 1023.0 IDENTICAL:
  1. clock (economic_at + 1)
  2. parent_id (correlation_id + 1)
  3. fee_currency (currency 0 -> 1)
Verify _first_divergence pinpoints the exact first divergent field in all 3 cases!
Also verifies packed._retained_pages guards on corrupted owner & truncated rows.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261255.
Route: NativeFinancialStreamSessionV2 + REAL carry167_packed_archive.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal as D
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.test_mac_p09_native_reference import (
    CHECKPOINT_AT,
    ENTRY_AT,
    EXIT_AT,
    HORIZON,
    _limit,
    request as p09_request,
)
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261255


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _drive(session, sent: set[str]):
    for _ in range(64):
        ctx = session.advance_orders()
        if ctx is None:
            break
        t = int(ctx.received_at)
        cmds = []
        if t >= 2 and "entry" not in sent:
            sent.add("entry")
            cmds.append(_limit(10, side=1, lots=3, price=100))
        if t >= 10 and "exit" not in sent:
            sent.add("exit")
            cmds.append(_limit(20, side=-1, lots=3, price=110))
        session.submit_orders(tuple(cmds))


def _run_one_shot(cutoff: int):
    req = p09_request(cutoff)
    with NativeFinancialStreamSessionV2(req) as session:
        _drive(session, set())
        return session.result(finalize=True)


def _run_warm_and_cold(cut1: int, cut2: int):
    req1 = p09_request(cut1)
    req2 = p09_request(cut2)
    sent: set[str] = set()
    with NativeFinancialStreamSessionV2(req1) as session:
        _drive(session, sent)
        pkt = session.checkpoint(caller_schema="qbt.ag255.v1", caller_state=b"s1")
        # Warm continuation
        session.append(req2, expected_generation=0)
        _drive(session, set(sent))
        warm = session.result(finalize=True)
    # Cold restore continuation
    cold_sess, state = NativeFinancialStreamSessionV2.restore(
        req1, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="qbt.ag255.v1"
    )
    assert state == b"s1"
    with cold_sess:
        cold_sess.append(req2, expected_generation=0)
        _drive(cold_sess, set(sent))
        cold = cold_sess.result(finalize=True)
    return warm, cold


def _extract_from_packed(saved) -> dict:
    pages = saved.financial_audit_page_v1
    ops = [r for pg in pages["account.operations"] for r in pg["rows"]]
    fills = [
        {
            "parent_id": int(r["correlation_id"]),
            "lots": int(r["lots"]),
            "price": str(r["price"]),
            "clock": int(r["economic_at"]),
        }
        for r in ops
        if r["kind"] == "PositionFill" and r["parent_row"] is None
    ]
    fees = [
        {"fee_currency": int(r["currency"]), "count": int(r["count"])}
        for pg in pages["account.fees"]
        for r in pg["rows"]
    ]
    funding = [int(r["amount"]) for pg in pages["carry.funding_payments"] for r in pg["rows"]]
    bal_rows = [r for pg in pages["account.terminal_balances"] for r in pg["rows"]]
    pos_rows = [r for pg in pages["account.terminal_positions"] for r in pg["rows"]]
    turnover = sum(abs(f["lots"]) * D(f["price"]) for f in fills)
    return {
        "fills": fills,
        "fees": fees,
        "funding": funding,
        "turnover": int(turnover),
        "cash": int(bal_rows[0]["available"]),
        "lots": int(pos_rows[0]["lots"]),
        "nav": float(saved.account_nav[0]),
    }


def _first_divergence(got: dict, exp: dict) -> str | None:
    for gf, ef in zip(got["fills"], exp["fills"], strict=True):
        for fld in ("parent_id", "lots", "price", "clock"):
            if gf[fld] != ef[fld]:
                return fld
    for gf, ef in zip(got["fees"], exp["fees"], strict=True):
        for fld in ("fee_currency", "count"):
            if gf[fld] != ef[fld]:
                return fld
    for fld in ("funding", "turnover", "cash", "lots"):
        if got[fld] != exp[fld]:
            return fld
    if abs(got["nav"] - exp["nav"]) > 1e-9:
        return "nav"
    return None


def test_ag255_h1_h2_reconnect_one_shot_warm_cold_real_packed_3field_nav_invariant_mutation(tmp_path: Path):
    oracles = {
        CHECKPOINT_AT: {
            "fills": [{"parent_id": 10, "lots": 3, "price": "100", "clock": ENTRY_AT}],
            "fees": [{"fee_currency": 0, "count": 2}],
            "funding": [-3],
            "turnover": 300,
            "cash": 995,
            "lots": 3,
            "nav": 995.0,
        },
        HORIZON: {
            "fills": [
                {"parent_id": 10, "lots": 3, "price": "100", "clock": ENTRY_AT},
                {"parent_id": 20, "lots": -3, "price": "110", "clock": EXIT_AT},
            ],
            "fees": [{"fee_currency": 0, "count": 2}, {"fee_currency": 0, "count": 2}],
            "funding": [-3],
            "turnover": 630,
            "cash": 1023,
            "lots": 0,
            "nav": 1023.0,
        },
    }

    extracted = {}
    for cut in (CHECKPOINT_AT, HORIZON):
        res = _run_one_shot(cut)
        cold_dir = tmp_path / f"ag255_cut_{cut}"
        manifest = packed.write_output(
            cold_dir,
            SimpleNamespace(native=res.native, metadata={}, observation_history=None),
            binding={"case": "ag255", "cutoff": cut},
            provenance={"kind": "actual_native", "fidelity": "audit"},
        )
        assert manifest["complete_output"] is True
        saved = packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"]).result.native
        got = _extract_from_packed(saved)
        assert _first_divergence(got, oracles[cut]) is None, (cut, got, oracles[cut])
        extracted[cut] = got

    # Compare one-shot vs warm vs cold across cut1=13 -> cut2=30
    warm, cold = _run_warm_and_cold(CHECKPOINT_AT, HORIZON)
    one_shot_dir = tmp_path / "ag255_warm"
    w_man = packed.write_output(one_shot_dir, SimpleNamespace(native=warm.native, metadata={}, observation_history=None),
                                binding={"case": "ag255", "mode": "warm"}, provenance={"kind": "actual_native", "fidelity": "audit"})
    c_dir = tmp_path / "ag255_cold"
    c_man = packed.write_output(c_dir, SimpleNamespace(native=cold.native, metadata={}, observation_history=None),
                                binding={"case": "ag255", "mode": "cold"}, provenance={"kind": "actual_native", "fidelity": "audit"})
    got_warm = _extract_from_packed(packed.read_output(one_shot_dir, manifest_sha256=w_man["manifest_sha256"]).result.native)
    got_cold = _extract_from_packed(packed.read_output(c_dir, manifest_sha256=c_man["manifest_sha256"]).result.native)
    assert got_warm == extracted[HORIZON]
    assert got_cold == extracted[HORIZON]

    # 3 independent NAV-invariant mutations (NAV stays 1023.0 in ALL 3!):
    base = extracted[HORIZON]
    # 1. clock mutation
    m_clock = deepcopy(base)
    m_clock["fills"][0]["clock"] += 1
    assert m_clock["nav"] == 1023.0 and _first_divergence(m_clock, oracles[HORIZON]) == "clock"
    # 2. parent_id mutation
    m_parent = deepcopy(base)
    m_parent["fills"][0]["parent_id"] += 1
    assert m_parent["nav"] == 1023.0 and _first_divergence(m_parent, oracles[HORIZON]) == "parent_id"
    # 3. fee_currency mutation
    m_ccy = deepcopy(base)
    m_ccy["fees"][0]["fee_currency"] = 1
    assert m_ccy["nav"] == 1023.0 and _first_divergence(m_ccy, oracles[HORIZON]) == "fee_currency"

    _record({
        "round": "AG255",
        "tag": "ENGINE",
        "cut1": extracted[CHECKPOINT_AT],
        "cut2": extracted[HORIZON],
        "warm_eq_oneshot": got_warm == extracted[HORIZON],
        "cold_eq_oneshot": got_cold == extracted[HORIZON],
        "nav_invariant_mutations": {"clock": "clock", "parent_id": "parent_id", "fee_currency": "fee_currency"},
    })


@pytest.mark.parametrize("mutation", ["owner", "truncate"])
def test_ag255_h3_retained_pages_guard_on_corrupted_real_archive(mutation: str):
    res = _run_one_shot(HORIZON)
    header = res.financial_audit_metadata()

    def read(*args):
        page = res.financial_audit_page(*args)
        if mutation == "owner":
            page["account_owner"] += 1
        else:
            page["rows"] = []
        return page

    with pytest.raises(ValueError, match="financial"):
        packed._retained_pages(read, header)
    _record({"round": "AG255", "tag": "GUARD", "mutation": mutation})
