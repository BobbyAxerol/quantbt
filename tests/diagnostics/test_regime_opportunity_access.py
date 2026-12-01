"""Current-purpose authorization on the retained opportunity public route."""

from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, InMemoryEvidenceSource, QuantBTDiagnostics, bind_regime_evidence_source
from quantbt.diagnostics.regime_opportunity import SCHEMA
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


@pytest.mark.parametrize("purpose", ("selection", "independent_validation"))
@pytest.mark.parametrize("warm", (False, True), ids=("cold", "warm"))
def test_retained_opportunities_require_current_diagnostic_purpose(tmp_path, monkeypatch, purpose, warm):
    record = Record.of(dict(schema=SCHEMA, definition=dict(
        revision="synthetic-1", account="synthetic", profile="retained", currency="USD",
        price_basis="registered", risk_unit="one", leg_units={"spot": "asset"},
        published_ns=0, horizon_ns=10, environment_ref="environment", policy_ref="policy",
        reference_ref="reference"), events=[]))
    path = tmp_path / "opportunity.json"
    path.write_text(record.payload)
    witness = bind_regime_evidence_source(record.identity, role="synthetic", start_ns=0, end_ns=10, ready_ns=11)
    grant = AccessPolicy("grant", ("synthetic",), (witness.manifest_id,), 11, "diagnostic")
    catalog = EvidenceCatalog((Source("opportunity", str(path), record.identity, path.stat().st_size, witness),), grant)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    query = dict(context=None, catalog=catalog, evidence_ref=catalog.ref("opportunity"), opportunity_as_known_ns=5)
    accepted = service.analyze_regime_mechanism(**query, access=grant) if warm else None

    def unexpected_read(*args, **kwargs):
        pytest.fail("opportunity source reached before checking the current grant's purpose")

    with monkeypatch.context() as guard:
        guard.setattr(catalog, "verify_current", unexpected_read)
        guard.setattr(catalog, "require_ref", unexpected_read)
        with pytest.raises(PermissionError, match="explicit development diagnostic access"):
            service.analyze_regime_mechanism(**query, access=replace(grant, purpose=purpose))
        with pytest.raises(TypeError, match="current AccessPolicy required"):
            service.analyze_regime_mechanism(**query, access=None)
    current = service.analyze_regime_mechanism(**query, access=grant)
    assert current.data["matured"]["registered"]["roots"] == []
    if warm:
        assert current == accepted
    assert service.work["financial_replays"] == 0
