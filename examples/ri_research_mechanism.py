"""Read sealed synthetic mechanism witnesses on the existing RI Quick account."""

from dataclasses import replace
from pathlib import Path

from quantbt.diagnostics import QuantBTDiagnostics, bind_regime_evidence_source
from quantbt.diagnostics.apf import DirectoryEvidenceSource, InMemoryEvidenceSource, export_evidence
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record

from examples.regime_intelligence_quick import HOUR, completed_account, quick_request


def mechanism_inputs():
    account = completed_account()
    request = quick_request(account)
    del request["outputs"]
    context = request["context"]
    close = 3 * HOUR
    half = HOUR // 2
    evidence = dict(
        schema="quantbt.ri.mechanism_evidence.v1",
        profile="SYNTHETIC_COMPLETED_ACCOUNT_V1",
        binding=dict(manifest_id=account.manifest.identity, evidence_id=account.identity,
                     scope_id=context.scope_id, axis_id=context.axis_id, account_scope_id="account",
                     currency="USD"),
        producer=dict(id="synthetic-mechanism-owner", definition_revision="eligible-opportunity/1",
                      denominator="ENVIRONMENT_ELIGIBLE", exposure_measure="ACTUAL_OPEN_POSITION"),
        roster=dict(opportunities=["root-1", "root-2", "root-3", "root-4", "root-5"],
                    attempts=["attempt-1", "attempt-2", "attempt-3", "attempt-4"],
                    fills=["fill-1", "fill-2"], exposure=["exposure-1", "exposure-2", "exposure-3"],
                    costs=["fee-1", "fee-2", "carry-1"], gross=["gross-1", "gross-2", "gross-3"]),
        tables=dict(
            opportunities=[
                dict(id="root-1", observed_ns=0, available_ns=0, expires_ns=half),
                dict(id="root-2", observed_ns=half, available_ns=HOUR, expires_ns=2 * HOUR),
                dict(id="root-3", observed_ns=HOUR, available_ns=HOUR, expires_ns=2 * HOUR),
                dict(id="root-4", observed_ns=2 * HOUR, available_ns=2 * HOUR, expires_ns=4 * HOUR),
                dict(id="root-5", observed_ns=half, available_ns=2 * HOUR, expires_ns=HOUR),
            ],
            attempts=[
                dict(id="attempt-1", opportunity_id="root-1", time_ns=0, available_ns=0,
                     disposition="ADMITTED"),
                dict(id="attempt-2", opportunity_id="root-1", time_ns=half, available_ns=half,
                     disposition="REJECTED"),
                dict(id="attempt-3", opportunity_id="root-2", time_ns=HOUR, available_ns=HOUR + half,
                     disposition="REJECTED"),
                dict(id="attempt-4", opportunity_id="root-4", time_ns=2 * HOUR, available_ns=2 * HOUR,
                     disposition="ADMITTED"),
            ],
            fills=[
                dict(id="fill-1", attempt_id="attempt-1", time_ns=half, available_ns=HOUR),
                dict(id="fill-2", attempt_id="attempt-4", time_ns=2 * HOUR + half, available_ns=close),
            ],
            exposure=[
                dict(id="exposure-1", start_ns=0, end_ns=half, available_ns=half, active=False),
                dict(id="exposure-2", start_ns=half, end_ns=HOUR + half, available_ns=2 * HOUR, active=True),
                dict(id="exposure-3", start_ns=HOUR + half, end_ns=close, available_ns=close, active=False),
            ],
            costs=[
                dict(id="fee-1", time_ns=HOUR, available_ns=HOUR, kind="FEE", amount=-2.),
                dict(id="fee-2", time_ns=2 * HOUR, available_ns=close, kind="FEE", amount=-23.),
                dict(id="carry-1", time_ns=close, available_ns=close, kind="CARRY", amount=-1.),
            ],
            gross=[
                dict(id="gross-1", start_ns=0, end_ns=HOUR, available_ns=HOUR, amount=12.),
                dict(id="gross-2", start_ns=HOUR, end_ns=2 * HOUR, available_ns=2 * HOUR, amount=1.),
                dict(id="gross-3", start_ns=2 * HOUR, end_ns=close, available_ns=close, amount=9.8),
            ],
        ),
    )
    return account, request, evidence


def seal_mechanism(path, request, evidence, *, ready_ns=3 * HOUR, role="development"):
    record = Record.of(evidence)
    content = record.payload.encode("utf-8")
    Path(path).write_bytes(content)
    witness = bind_regime_evidence_source(record.identity, role=role, start_ns=0, end_ns=3 * HOUR,
                                          ready_ns=ready_ns)
    access = request["access"]
    access = replace(access, manifests=access.manifests + (witness.manifest_id,),
                     cutoff_ns=max(ready_ns, access.cutoff_ns))
    catalog = EvidenceCatalog((Source("mechanisms", str(path), record.identity, len(content), witness),), access)
    return dict(request, access=access, catalog=catalog, evidence_ref=catalog.ref("mechanisms"))


def mechanism_example(destination):
    root = Path(destination)
    root.mkdir()
    account, request, evidence = mechanism_inputs()
    options = seal_mechanism(root / "mechanisms.json", request, evidence)
    archive = export_evidence(account, root / "archive")
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((account,)))
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
    result = memory.analyze_regime_mechanism(**options)
    assert result == directory.analyze_regime_mechanism(**options)
    assert memory.work["financial_replays"] == directory.work["financial_replays"] == 0
    return result
