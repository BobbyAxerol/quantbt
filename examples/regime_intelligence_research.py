"""Build a sealed RI Research dossier from three synthetic retained sources."""

import argparse
from pathlib import Path

from quantbt.diagnostics import DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics

from examples.ri_research_forward import forward_example
from examples.ri_research_mechanism import mechanism_example
from examples.ri_research_panel import panel_example
from examples.regime_intelligence_quick import completed_account


def research_records(root):
    root = Path(root)
    return dict(mechanism=mechanism_example(root / "mechanism-inputs"),
                parameter_panel=panel_example(root / "panel-inputs"),
                forward=forward_example(root / "forward-inputs"))


def run_example(destination):
    root = Path(destination)
    root.mkdir()
    records = research_records(root)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((completed_account(),)))
    directory = QuantBTDiagnostics(DirectoryEvidenceSource(root / "mechanism-inputs" / "archive"))
    dossier = directory.research_dossier(**records)
    assert dossier == memory.research_dossier(**records)
    assert directory.work["financial_replays"] == memory.work["financial_replays"] == 0
    dossier.export(root / "dossier")
    return dossier, dossier.write_request(root / "request")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="new directory for synthetic evidence, report and detached request")
    _, request_id = run_example(parser.parse_args().output)
    print(request_id)
