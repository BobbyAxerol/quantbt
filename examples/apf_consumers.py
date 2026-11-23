"""Notebook and folder-backed application consumers of the same APF service."""
from quantbt import QuantBTDiagnostics
from quantbt.diagnostics.apf import DirectoryEvidenceSource, InMemoryEvidenceSource


def notebook_returns(*, bundles, runs, plan):
    """Read explicit immutable evidence bundles; do not run a strategy/account."""
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    return service.prepare_returns(runs=runs, plan=plan)


def portal_returns(*, roots, runs, plan):
    """Application-side numerical handler, separate from HTTP/presentation."""
    service = QuantBTDiagnostics(DirectoryEvidenceSource(roots))
    return service.prepare_returns(runs=runs, plan=plan)
