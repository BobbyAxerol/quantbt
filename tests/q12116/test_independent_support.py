"""Tiny synthetic inputs; reuse schema builders, never production math as oracle.

These fixtures declare authoritative economic NAV, not simulated fills. They
provide no venue, installed-artifact, performance or live-strategy evidence.
"""

from copy import deepcopy

from quantbt.diagnostics.apf import (
    EvidenceBundle,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
)
from tests.apf_q12113.fixtures import YEAR, flow, manifest, mark, plan


def evidence(values, *, times=None, flow_contract="ATTESTED_NONE", meta=None, **tables):
    times = (0, YEAR) if times is None else times
    assert len(values) == len(times)
    metadata = deepcopy(meta) if meta is not None else manifest(
        run="independent", end=times[-1], flow=flow_contract
    )
    return EvidenceBundle.from_frames(
        metadata,
        economic_path=[mark(t, value) for t, value in zip(times, values)],
        **tables,
    )


def source(source_id, kind, revision="1", *, depends_on=()):
    return dict(
        source_id=source_id, kind=kind, revision=revision,
        independent=not depends_on,
        depends_on=[dict(source_id=key, revision=rev) for key, rev in depends_on],
    )


def flow_metadata(*, currency="USD"):
    metadata = manifest(run="independent", currency=currency, flow="EXPLICIT_EVENTS")
    metadata["source_revisions"].append(source("flows", "flow"))
    return metadata


def event(time, quantity, pre, post, *, event_id="flow", **options):
    return dict(flow(time, quantity, pre, post, **options), flow_id=event_id)


def result_for(bundle, *, asof_ns=YEAR, **options):
    service = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    return service.apf(runs=(bundle.manifest.key,), plan=plan(asof_ns=asof_ns, **options))


def panel_of(result):
    return result.to_dict()["series"][0]["panel"]


def metric(panel, name):
    return panel["metrics"][name]["value"]
