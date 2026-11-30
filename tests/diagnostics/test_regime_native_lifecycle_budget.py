"""Catalog byte limits at the public retained native lifecycle reader."""

from dataclasses import replace

import pytest

from quantbt.diagnostics import (
    AccessPolicy, EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics, QuickContextV1,
    bind_regime_evidence_source,
)
from quantbt.diagnostics.apf.errors import ResourceLimit
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


@pytest.mark.parametrize("limit", ("exact", "single_source", "aggregate"))
def test_native_lifecycle_budgets_every_granted_catalog_source(tmp_path, monkeypatch, limit):
    def make_source(name, record):
        path = tmp_path / f"{name}.json"
        path.write_text(record.payload)
        witness = bind_regime_evidence_source(record.identity, role="synthetic", start_ns=0, end_ns=10, ready_ns=11)
        return Source(name, str(path), record.identity, path.stat().st_size, witness)

    lifecycle = make_source("lifecycle", Record.of({
        "schema": "quantbt.ri.native_mechanism_lifecycle.v1",
        "scope_id": "registered", "start_ns": 0, "end_ns": 10, "ready_ns": 11,
        "owner_id": "synthetic-native", "currency": "USD",
        "profile": "NATIVE_NON_FILL_TERMINATION", "facts": {"disposition": "NO_FILL"},
    }))
    auxiliary = make_source("auxiliary", Record.of({"note": "x" * 2400}))
    sources = (lifecycle, auxiliary)
    access = AccessPolicy("diagnostic", ("synthetic",),
                          tuple(source.witness.manifest_id for source in sources), 11, "diagnostic")
    catalog = EvidenceCatalog(sources, access)
    context = QuickContextV1("state", "registered", ())
    budget = EvidenceBudget(max_artifact_bytes=auxiliary.bytes, max_total_bytes=lifecycle.bytes + auxiliary.bytes)
    if limit == "single_source":
        budget = replace(budget, max_artifact_bytes=auxiliary.bytes - 1)
    elif limit == "aggregate":
        budget = replace(budget, max_total_bytes=budget.max_total_bytes - 1)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(()), budget=budget)
    request = dict(context=context, catalog=catalog, native_lifecycle_ref=catalog.ref("lifecycle"), access=access)

    if limit == "exact":
        control_catalog = EvidenceCatalog((lifecycle,), access)
        control = owner.analyze_regime_mechanism(**(request | {"catalog": control_catalog}))
        assert owner.analyze_regime_mechanism(**request) == control
        assert control.data["native_lifecycle"] == {"disposition": "NO_FILL"}
        assert owner.work["financial_replays"] == 0
    else:
        def fail_early():
            pytest.fail("catalog was rehashed before its byte budget was checked")

        monkeypatch.setattr(catalog, "verify_current", fail_early)
        with pytest.raises(ResourceLimit, match="native lifecycle catalog exceeds evidence byte budget"):
            owner.analyze_regime_mechanism(**request)
