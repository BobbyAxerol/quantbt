"""AG668 independent audit: Independent revisions & FX — separating native price
changes and FX changes across consecutive revisions, verifying exact `Fraction`
multiplicative returns, future-only cutoff invariance, blocked missing-parent
revision followed by valid rebound reload, and cycle guard.

Source fixture: `test_independent_revisions_fx.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (6 cases): `native_rev2 in (90, 120)` x
    `fx_rev3 in (0.8, 0.9, 1.25)` across 3 consecutive revisions (`rev 1`: 110*1.0,
    `rev 2`: native-only change, `rev 3`: FX-only change). Checks exact `Fraction`
    `(native_rev2 / 100) * fx_rev3 - 1`, `physical_equity`, catalog visibility,
    and bit-for-bit immutability of prior revision payloads!
  - H1b [new, ENGINE] (4 cases): `future_fx in (0.01, 50.0)` x
    `asof in (YEAR, YEAR + 2)` proving future-only FX changes strictly after
    valuation cutoff leave original report JSON bit-for-bit identical!
  - H1c [new, ENGINE] (2 cases): Unbound/missing parent dependency (`changed in ("fill", "carry")`)
    returns `BLOCKED` (`total_return is None`), then reloading rebound valid chain
    returns `SUPPORTED_RETURN` with exact return!
  - H2 [regression, ENGINE] (2 cases): Upstream `fx_converts_boundary_nav_and_external_amount_before_unit_issuance`
    (valid vs missing boundary FX).
  - H3 [new, GUARD] (2 cases): `SOURCE_DEPENDENCY_CYCLE` blocked +
    `_first_diff` negative mutation check.

Seed: 20261668.
Route: QuantBTDiagnostics / EvidenceBundle.from_frames.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.diagnostics.apf import EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics
from tests.q12116.test_independent_revisions_fx import fx, revision_chain
from tests.q12116.test_independent_support import (
    YEAR,
    event,
    evidence,
    flow_metadata,
    manifest,
    metric,
    panel_of,
    plan,
    result_for,
    source,
)

SEED = 20261668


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
            "round": "AG668",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("native_rev2", (90, 120))
@pytest.mark.parametrize("fx_rev3", (0.8, 0.9, 1.25))
def test_ag668_h1a_separate_native_and_fx_revisions(native_rev2, fx_rev3):
    meta1 = manifest(run="sep-rev", currency="USDT")
    meta1["source_revisions"].append(source("fx", "fx"))
    rates1 = [fx(0, 1.0, max_age=YEAR), fx(YEAR, 1.0, max_age=YEAR)]
    rev1 = evidence((100.0, 110.0), meta=meta1, fx=rates1)
    rev1_bytes = rev1.record.payload

    # Rev 2: native-price-only change (110 -> native_rev2), FX still 1.0.
    d2 = deepcopy(rev1.record.data)
    d2["manifest"].pop("table_digest")
    d2["manifest"]["key"]["revision"] = "2"
    d2["manifest"]["supersedes"] = asdict(rev1.manifest.key)
    d2["manifest"]["observation_status"] = "reconciled_revision"
    d2["manifest"]["clock"]["available_at_ns"] = YEAR + 1
    d2["tables"]["economic_path"][-1]["equity"] = float(native_rev2)
    d2["tables"]["economic_path"][-1]["available_at_ns"] = YEAR + 1
    rev2 = EvidenceBundle.from_frames(d2["manifest"], **d2["tables"])
    rev2_bytes = rev2.record.payload

    # Rev 3: FX-only change (1.0 -> fx_rev3), native unchanged.
    d3 = deepcopy(rev2.record.data)
    d3["manifest"].pop("table_digest")
    d3["manifest"]["key"]["revision"] = "3"
    d3["manifest"]["supersedes"] = asdict(rev2.manifest.key)
    d3["manifest"]["clock"]["available_at_ns"] = YEAR + 2
    d3["tables"]["economic_path"][-1]["available_at_ns"] = YEAR + 2
    d3["tables"]["fx"][-1]["rate"] = float(fx_rev3)
    d3["tables"]["fx"][-1]["available_at_ns"] = YEAR + 2
    rev3 = EvidenceBundle.from_frames(d3["manifest"], **d3["tables"])

    svc = QuantBTDiagnostics(InMemoryEvidenceSource((rev1, rev2, rev3)))
    assert tuple(i.key for i in svc.catalog(asof_ns=YEAR).manifests) == (rev1.manifest.key,)
    p1 = panel_of(svc.apf(runs=(rev1.manifest.key,), plan=plan(asof_ns=YEAR)))
    p2 = panel_of(svc.apf(runs=(rev2.manifest.key,), plan=plan(asof_ns=YEAR + 1)))
    p3 = panel_of(svc.apf(runs=(rev3.manifest.key,), plan=plan(asof_ns=YEAR + 2)))
    assert metric(p1, "total_return") == pytest.approx(0.1, abs=1e-13)
    assert metric(p2, "total_return") == pytest.approx(float(Fraction(native_rev2, 100) - 1), abs=1e-13)
    exp_r3 = float(Fraction(native_rev2, 100) * Fraction(str(fx_rev3)) - 1)
    assert metric(p3, "total_return") == pytest.approx(exp_r3, abs=1e-13)
    assert p3["rows"][-1]["native_equity"] == float(native_rev2)
    assert p3["rows"][-1]["physical_equity"] == pytest.approx(float(Fraction(native_rev2) * Fraction(str(fx_rev3))))
    assert rev1.record.payload == rev1_bytes and rev2.record.payload == rev2_bytes
    _emit({"test_id": f"H1a/n={native_rev2}/fx={fx_rev3}", "hypothesis": "H1a"})


@pytest.mark.parametrize("future_fx", (0.01, 50.0))
@pytest.mark.parametrize("asof", (YEAR, YEAR + 2))
def test_ag668_h1b_future_only_fx_invariance(future_fx, asof):
    meta = manifest(run="fut-fx", currency="USDT")
    meta["source_revisions"].append(source("fx", "fx"))
    rates_a = [fx(0, 1.0, max_age=YEAR), fx(YEAR, 0.9, max_age=YEAR), fx(YEAR + 3, 1.0)]
    rates_b = [fx(0, 1.0, max_age=YEAR), fx(YEAR, 0.9, max_age=YEAR), fx(YEAR + 3, future_fx)]
    assert rates_a != rates_b
    ba = evidence((100.0, 110.0), meta=meta, fx=rates_a)
    bb = evidence((100.0, 110.0), meta=meta, fx=rates_b)
    pa = panel_of(result_for(ba, asof_ns=asof))
    pb = panel_of(result_for(bb, asof_ns=asof))
    assert pa["status"] == pb["status"] == "SUPPORTED_RETURN"
    assert pa["reasons"] == pb["reasons"]
    assert pa["metrics"] == pb["metrics"]
    assert pa["rows"] == pb["rows"]
    assert metric(pa, "total_return") == pytest.approx(float(Fraction(110, 100) * Fraction("0.9") - 1), abs=1e-13)
    _emit({"test_id": f"H1b/fut={future_fx}/asof={asof}", "hypothesis": "H1b"})


@pytest.mark.parametrize("changed", ("fill", "carry"))
def test_ag668_h1c_missing_parent_blocked_then_valid_reload(changed):
    bad_meta = revision_chain()
    for node in bad_meta["source_revisions"]:
        if node["source_id"] == changed:
            node["revision"] = "2"
    blocked = panel_of(result_for(evidence((100.0, 105.0), meta=bad_meta)))
    assert blocked["status"] == "BLOCKED"
    assert any(r.startswith("DEPENDENCY_REVISION_MISMATCH:") for r in blocked["reasons"])
    assert metric(blocked, "total_return") is None

    # Reload valid rebound chain -> SUPPORTED_RETURN!
    good_meta = revision_chain()
    valid = panel_of(result_for(evidence((100.0, 105.0), meta=good_meta)))
    assert valid["status"] == "SUPPORTED_RETURN"
    assert metric(valid, "total_return") == pytest.approx(0.05)
    _emit({"test_id": f"H1c/changed={changed}", "hypothesis": "H1c"})


@pytest.mark.parametrize("boundary_avail", (YEAR // 2, YEAR // 2 + 1))
def test_ag668_h2_upstream_regression_boundary_fx(boundary_avail):
    meta = flow_metadata(currency="USDT")
    meta["source_revisions"].append(source("fx", "fx"))
    boundary = event(YEAR // 2, 60.0, 120.0, 180.0)
    boundary["currency"] = "USDT"
    b = evidence((100.0, 198.0), meta=meta, cashflows=[boundary],
                 fx=[fx(0, 1.0), fx(YEAR // 2, 0.8, available=boundary_avail), fx(YEAR, 0.9)])
    panel = panel_of(result_for(b))
    if boundary_avail == YEAR // 2:
        assert panel["status"] == "SUPPORTED_RETURN"
        assert metric(panel, "total_return") == pytest.approx(float(Fraction(47, 250)))
    else:
        assert "FX_MISSING_OR_STALE" in panel["reasons"]
        assert metric(panel, "total_return") is None
    _emit({"test_id": f"H2/avail={boundary_avail}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("cycle_blocked", "mutation_guard"))
def test_ag668_h3_cycle_guard_and_mutation(case):
    if case == "cycle_blocked":
        meta = revision_chain()
        meta["source_revisions"][0].update(independent=False, depends_on=[dict(source_id="nav", revision="1")])
        panel = panel_of(result_for(evidence((100.0, 105.0), meta=meta)))
        assert panel["status"] == "BLOCKED"
        assert "SOURCE_DEPENDENCY_CYCLE" in panel["reasons"]
    else:
        exp = {"status": "SUPPORTED_RETURN", "ret": 0.05}
        mut = deepcopy(exp)
        mut["status"] = "BLOCKED"
        assert _first_diff(mut, exp) == "root.status"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
