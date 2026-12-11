"""Independent source-graph, knowledge-frontier and whole-NAV FX challenges."""

from copy import deepcopy
from dataclasses import asdict
from fractions import Fraction

import pytest

from quantbt.diagnostics.apf import (
    EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics,
)

from .test_independent_support import (
    YEAR, event, evidence, flow_metadata, manifest, metric, panel_of, plan,
    result_for, source,
)


def fx(time, rate, *, available=None, max_age=0, revision="1"):
    return dict(
        time_ns=time, available_at_ns=time if available is None else available,
        native_currency="USDT", reporting_currency="USD", rate=rate,
        max_age_ns=max_age, source_id="fx", revision=revision,
    )


def revision_chain():
    metadata = manifest(run="revision-chain")
    metadata["source_revisions"] = [
        source("fill", "fill"),
        source("fee", "fee", depends_on=(("fill", "1"),)),
        source("carry", "carry", depends_on=(("fill", "1"),)),
        source("settlement", "settlement", depends_on=(("carry", "1"),)),
        source("reward", "reward", depends_on=(("settlement", "1"),)),
        source("nav", "valuation", depends_on=(("fee", "1"), ("reward", "1"))),
    ]
    return metadata


@pytest.mark.parametrize("changed", ("fill", "carry", "settlement", "reward"))
def test_changing_source_revision_without_rebinding_dependents_blocks_claim(changed):
    metadata = revision_chain()
    valid = panel_of(result_for(evidence((100., 105.), meta=metadata)))
    assert metric(valid, "total_return") == pytest.approx(.05)
    assert metric(valid, "physical_funds_growth") == pytest.approx(.05)
    for node in metadata["source_revisions"]:
        if node["source_id"] == changed:
            node["revision"] = "2"
    invalid = panel_of(result_for(evidence((100., 105.), meta=metadata)))
    assert invalid["status"] == "BLOCKED"
    assert any(reason.startswith("DEPENDENCY_REVISION_MISMATCH:") for reason in invalid["reasons"])
    assert metric(invalid, "total_return") is None
    assert metric(invalid, "cagr") is None
    assert [row["native_equity"] for row in invalid["rows"]] == [100., 105.]
    for name in ("physical_funds_growth", "physical_funds_max_drawdown"):
        row = invalid["metrics"][name]
        assert row["value"] is None and row["status"] == "UNAVAILABLE"
        assert row["reason"].startswith("DEPENDENCY_REVISION_MISMATCH:")


def test_cyclic_derivation_is_not_a_reconciled_economic_path():
    metadata = revision_chain()
    metadata["source_revisions"][0].update(
        independent=False, depends_on=[dict(source_id="nav", revision="1")],
    )
    panel = panel_of(result_for(evidence((100., 105.), meta=metadata)))
    assert panel["status"] == "BLOCKED"
    assert "SOURCE_DEPENDENCY_CYCLE" in panel["reasons"]
    assert metric(panel, "total_return") is None


def test_future_revision_with_backdated_events_cannot_change_the_original_result():
    old = evidence((100., 105.), meta=revision_chain())
    old_bytes = old.record.payload
    results = []
    for revised_terminal in (95., -500.):
        metadata = revision_chain()
        metadata["key"]["revision"] = "2"
        metadata["supersedes"] = asdict(old.manifest.key)
        metadata["observation_status"] = "reconciled_revision"
        metadata["clock"]["available_at_ns"] = YEAR + 1
        for node in metadata["source_revisions"]:
            node["revision"] = "2"
            for dependency in node["depends_on"]:
                dependency["revision"] = "2"
        revised = evidence((100., revised_terminal), meta=metadata)
        service = QuantBTDiagnostics(InMemoryEvidenceSource((old, revised)))
        catalog = service.catalog(asof_ns=YEAR)
        assert tuple(item.key for item in catalog.manifests) == (old.manifest.key,)
        original = service.apf(runs=(old.manifest.key,), plan=plan())
        results.append(original.to_json())
        replacement = service.apf(runs=(revised.manifest.key,), plan=plan(asof_ns=YEAR + 1))
        assert metric(panel_of(replacement), "total_return") == pytest.approx(revised_terminal / 100 - 1)
        assert service.apf(runs=(old.manifest.key,), plan=plan()).to_json() == original.to_json()
        assert old.record.payload == old_bytes
    assert results[0] == results[1]


def test_late_fx_knowledge_requires_a_new_valuation_vintage_not_just_a_later_query():
    metadata = manifest(run="late-fx", currency="USDT")
    metadata["source_revisions"].append(source("fx", "fx"))
    rates = [
        fx(0, 1., max_age=YEAR),
        fx(YEAR // 2, .8, available=YEAR + 1, max_age=YEAR),
        fx(YEAR, .9, available=YEAR + 1),
        fx(YEAR + 1, 50.),  # Known at query cutoff, but economically in the future.
    ]
    old = evidence((100., 110.), meta=metadata, fx=rates)
    old_result = result_for(old, asof_ns=YEAR + 1)
    assert metric(panel_of(old_result), "total_return") == pytest.approx(.1)
    data = old.record.data
    metadata = data["manifest"]
    metadata.pop("table_digest")
    metadata["key"]["revision"] = "2"
    metadata["supersedes"] = asdict(old.manifest.key)
    metadata["observation_status"] = "reconciled_revision"
    metadata["clock"]["available_at_ns"] = YEAR + 1
    data["tables"]["economic_path"][-1]["available_at_ns"] = YEAR + 1
    revised = EvidenceBundle.from_frames(metadata, **data["tables"])
    revised_panel = panel_of(result_for(revised, asof_ns=YEAR + 1))
    assert revised_panel["status"] == "SUPPORTED_RETURN"
    # Native gross 1.1 * reporting FX gross 0.9 = 0.99, not additive +0%.
    assert metric(revised_panel, "total_return") == pytest.approx(-.01, abs=2e-14, rel=0)
    assert revised_panel["rows"][-1]["native_equity"] == 110
    assert revised_panel["rows"][-1]["physical_equity"] == 99
    assert metric(panel_of(old_result), "total_return") == pytest.approx(.1)


def test_fx_converts_boundary_nav_and_external_amount_before_unit_issuance():
    metadata = flow_metadata(currency="USDT")
    metadata["source_revisions"].append(source("fx", "fx"))
    boundary = event(YEAR // 2, 60., 120., 180.)
    boundary["currency"] = "USDT"
    bundle = evidence(
        (100., 198.), meta=metadata, cashflows=[boundary],
        fx=[fx(0, 1.), fx(YEAR // 2, .8), fx(YEAR, .9)],
    )
    panel = panel_of(result_for(bundle))
    assert panel["status"] == "SUPPORTED_RETURN"
    # Boundary USD NAV 96 -> 144: issue 48 / .96 = 50 units; close 178.2 / 150.
    assert panel["rows"][-1]["units"] == pytest.approx(150.)
    assert panel["rows"][-1]["external_flow"] == pytest.approx(48.)
    assert panel["rows"][-1]["net_pnl"] == pytest.approx(30.2)
    assert metric(panel, "total_return") == pytest.approx(float(Fraction(47, 250)))
    assert metric(panel, "investment_max_drawdown") == pytest.approx(.04)
    assert [row["unit_nav"] for row in panel["unit_path"]] == pytest.approx([1., .96, .96, 1.188])

    changed = deepcopy(bundle.record.data)
    changed["manifest"].pop("table_digest")
    # Both endpoint FX observations remain valid. Only the actual flow lacks eligible FX.
    changed["tables"]["fx"][1]["available_at_ns"] = YEAR // 2 + 1
    blocked = panel_of(result_for(EvidenceBundle.from_frames(
        changed["manifest"], **changed["tables"],
    )))
    assert "FX_MISSING_OR_STALE" in blocked["reasons"]
    assert metric(blocked, "total_return") is None
