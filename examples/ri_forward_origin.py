"""Read a synthetic retained QMS origin through the RI forward evidence gate."""

import argparse
from dataclasses import replace
from pathlib import Path

from quantbt.diagnostics import (
    ResearchDecisionReport, bind_regime_evidence_source, freeze_regime_forward_evidence,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.artifacts import dumps_decision, loads_decision
from quantbt.optimization.meta_selection.common import digest
from quantbt.optimization.meta_selection.persistence import dumps_revision, loads_revision

from examples.shared_decision_reporting import example_inputs


def example_preflight(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    (original,), _, access, _ = example_inputs(count=1)
    revision, decision = original.revision, original.decision
    task, witness = revision.task, original.witness

    # The synthetic fixture supplies the plan independently of the label values.
    registration = Record.of(dict(
        schema="quantbt.ri.forward_origin_registration.v1", fold_id=original.fold_id,
        family_id=task.family.family_id, origin_ns=task.origin.value,
        forward_start_ns=task.forward_start.value, forward_stop_ns=task.forward_end.value + 1,
        role=witness.role, comparator="NATIVE_ANCHOR", challenger="PROPOSED",
    ))
    records = (
        ("registration", registration, task.data_cutoff.value - 2, task.data_cutoff.value - 1,
         task.data_cutoff.value - 1),
        ("evidence", freeze_regime_forward_evidence(original), witness.start_ns, witness.end_ns, witness.ready_ns),
    )
    sources = []
    for name, record, start, end, ready in records:
        path = destination / (name + ".json")
        content = record.payload.encode("utf-8")
        path.write_bytes(content)
        grant = bind_regime_evidence_source(record.identity, role=witness.role,
                                            start_ns=start, end_ns=end, ready_ns=ready)
        sources.append(Source(name, str(path), record.identity, len(content), grant))

    # These trusted pins are supplied by the synthetic producer. An archive reader
    # obtains its reviewed revision/decision IDs and outputs from the policy owner.
    observations = [candidate.observation for candidate in task.candidates]
    observations.extend(outcome.observation for outcome in revision.outcomes)
    output_pins = {observation.output_ref: digest(observation) for observation in observations}
    revision_file = destination / "qms-revision.json"
    decision_file = destination / "qms-decision.json"
    revision_file.write_text(dumps_revision(revision), encoding="utf-8")
    decision_file.write_text(dumps_decision(decision), encoding="utf-8")
    fold = replace(original, revision=loads_revision(
        revision_file.read_text(encoding="utf-8"), verified_output_witnesses=output_pins,
        reviewed_revision_ids=(revision.revision_id,),
    ), decision=loads_decision(
        decision_file.read_text(encoding="utf-8"), expected_decision_id=decision.decision_id,
        available_as_of=revision.revision_available_at,
    ))
    access = replace(access, manifests=access.manifests + tuple(source.witness.manifest_id for source in sources),
                     cutoff_ns=witness.ready_ns + 1)
    catalog = EvidenceCatalog(sources, access)
    result = ResearchDecisionReport.qualify_forward_origin(
        fold, access=access, catalog=catalog, registration_ref=catalog.ref("registration"),
        evidence_ref=catalog.ref("evidence"),
    )
    (destination / "preflight.json").write_text(result.payload, encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", help="new directory for the synthetic evidence")
    print(example_preflight(parser.parse_args().destination).payload)
