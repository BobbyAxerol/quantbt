"""Local recoverable publication and retained evidence drill-down controls."""

from dataclasses import asdict, replace
from hashlib import sha256
import json
import subprocess
import sys

import pytest

from examples.regime_intelligence_research import research_records
from quantbt.diagnostics import AccessPolicy, AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf import ArchiveSecurityError, EvidenceConflict, EvidenceError, ResourceLimit, exports
from quantbt.diagnostics.apf import dossier_publication as publication_io
from quantbt.diagnostics.apf.dossier_publication import (
    DossierPublicationV1, inspect_publication_attempt, open_published_dossier, publish_dossier,
)
from quantbt.diagnostics.apf.dossier_review import render_dossier_review
from quantbt.diagnostics.apf.research_dossier import ResearchDossier
from quantbt.diagnostics.regime_catalog import bind_regime_evidence_source
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from tests.diagnostics.test_quick_dossier import dossier_request


def attempt(value):
    return sha256(value.encode()).hexdigest()


def granted(*registrations):
    return AccessPolicy("development-viewer", tuple(dict.fromkeys(x.role for x in registrations)),
                        tuple(x.witness.manifest_id for x in registrations),
                        max(x.ready_ns for x in registrations), "diagnostic")


def quick_dossier():
    account, options = dossier_request("STATE_NET_PNL", "EPISODES", labels=("A", "B", "A"))
    return QuantBTDiagnostics(InMemoryEvidenceSource((account,))).quick_dossier(**options), account, options


@pytest.mark.parametrize("schema", ("quick", "research"))
def test_publication_keeps_export_bound_to_original_generation(tmp_path, monkeypatch, schema):
    if schema == "quick":
        dossier, _, _ = quick_dossier()
        cutoff = dossier.data["asof_ns"]
    else:
        inputs = tmp_path / "records"
        inputs.mkdir()
        dossier = ResearchDossier.assemble(**research_records(inputs))
        cutoff = max(row["cutoff_ns"] for row in dossier.data["provenance"].values())
    root, detached = tmp_path / "published", tmp_path / "detached"
    root.mkdir()
    first = DossierPublicationV1(schema, dossier.identity, dossier.data["schema"], "synthetic", 0, cutoff, cutoff)
    successor = replace(first, source_watermark_ns=cutoff + 1, ready_ns=cutoff + 1)
    audience = granted(first, successor)
    first_id, second_id = attempt("original"), attempt("replacement")
    publish_dossier(root, dossier, registration=first, attempt_id=first_id, expected_previous=None, access=audience)
    committed = (root / "CURRENT").read_bytes()
    generation = "generation-" + second_id
    put = publication_io._put_new

    def put_then_move(directory, name, value):
        put(directory, name, value)
        if name == "intent.json":
            root.rename(detached)
            (root / generation).mkdir(parents=True)

    monkeypatch.setattr(publication_io, "_put_new", put_then_move)
    with pytest.raises((ArchiveSecurityError, EvidenceConflict)):
        publish_dossier(root, dossier, registration=successor, attempt_id=second_id,
                        expected_previous=first_id, access=audience)
    assert not list((root / generation).iterdir()) and not (root / "CURRENT").exists()
    assert (detached / "CURRENT").read_bytes() == committed
    assert (detached / generation / "intent.json").is_file()
    assert not (detached / generation / "dossier" / "COMMITTED").exists()
    assert open_published_dossier(detached, access=audience, expected_stream=first.stream_id) == dossier


def test_chunk_failure_short_write_retry_and_snapshot_reader(tmp_path, monkeypatch):
    dossier, _, _ = quick_dossier()
    root = tmp_path / "published"
    root.mkdir()
    cutoff = dossier.data["asof_ns"]
    first = DossierPublicationV1("quick-development", dossier.identity, dossier.data["schema"],
                                "synthetic", 0, cutoff, cutoff)
    second = replace(first, source_watermark_ns=cutoff + 1, ready_ns=cutoff + 1)
    access = granted(first, second)
    ids = {name: attempt(name) for name in ("base", "interrupted", "short-write", "retry", "stale")}
    def publish(name, registration, previous):
        return publish_dossier(root, dossier, registration=registration, attempt_id=ids[name],
                               expected_previous=previous, access=access, chunk_bytes=1024)

    def current(minimum=None):
        return open_published_dossier(root, access=access, expected_stream=first.stream_id, min_watermark_ns=minimum)

    original = exports._write_export_member
    published = publish("base", first, None)
    assert publish("base", first, None) == published
    committed = (root / "CURRENT").read_bytes()

    def interrupted(stream, value, size):
        original(stream, value[:size], size)
        assert current().identity == dossier.identity
        raise OSError("interrupted chunk export")

    with monkeypatch.context() as scoped:
        scoped.setattr(exports, "_write_export_member", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            publish("interrupted", second, ids["base"])
    assert (root / "CURRENT").read_bytes() == committed

    class ShortWrite:
        def __init__(self, stream):
            self.stream = stream

        def write(self, block):
            return self.stream.write(block[:len(block) - 1])

    with monkeypatch.context() as scoped:
        scoped.setattr(exports, "_write_export_member",
                       lambda stream, value, size: original(ShortWrite(stream), value, size))
        with pytest.raises(OSError, match="incomplete dossier member"):
            publish("short-write", second, ids["base"])
    for name in ("interrupted", "short-write"):
        receipt = inspect_publication_attempt(root, attempt_id=ids[name], access=access)
        assert receipt.data["status"] == "INCOMPLETE"
        partial = root / ("generation-" + ids[name]) / "dossier"
        assert (partial / "dossier.json").stat().st_size < len(dossier.record.payload.encode())
        assert not (partial / "COMMITTED").exists()
    with pytest.raises(EvidenceConflict, match="watermark is stale"):
        current(cutoff + 1)
    with pytest.raises(EvidenceConflict, match="predecessor differs"):
        publish("retry", second, ids["interrupted"])
    with pytest.raises(EvidenceConflict, match="watermark has not advanced"):
        publish("stale", first, ids["base"])

    sealed_attempt = attempt("replace-interrupted")
    with monkeypatch.context() as scoped:
        def fail_replace(*args, **kwargs):
            raise OSError("pointer update interrupted")

        scoped.setattr(publication_io.os, "replace", fail_replace)
        with pytest.raises(OSError, match="pointer update"):
            publish_dossier(root, dossier, registration=second, attempt_id=sealed_attempt,
                           expected_previous=ids["base"], access=access)
    assert inspect_publication_attempt(root, attempt_id=sealed_attempt, access=access).data["status"] == "SEALED_INACTIVE"
    assert (root / "CURRENT").read_bytes() == committed

    receipt = publish("retry", second, ids["base"])
    assert receipt.data["intent"]["attempt_id"] == ids["retry"] and current(cutoff + 1) == dossier
    assert inspect_publication_attempt(root, attempt_id=ids["base"], access=access).data["status"] == "SEALED_INACTIVE"
    assert inspect_publication_attempt(root, attempt_id=ids["retry"], access=access).data["status"] == "COMMITTED"
    with pytest.raises(PermissionError, match="not authorized"):
        open_published_dossier(root, access=granted(first), expected_stream=first.stream_id)

    policy_file = tmp_path / "audience.json"
    policy_file.write_text(json.dumps(asdict(access)))
    output = subprocess.check_output([sys.executable, "-B", "-m", "quantbt.diagnostics.apf",
        "--published-dossier", str(root), "--publication-access", str(policy_file),
        "--publication-stream", first.stream_id, "--publication-min-watermark", str(cutoff + 1)], text=True)
    assert output.strip() == dossier.to_json()
    pointer_path = root / ("generation-" + ids["retry"]) / "dossier" / "COMMITTED"
    pointer_path.write_text("0" * 64)
    with pytest.raises(EvidenceError, match="generation hash"):
        current()


def test_quick_review_joins_exact_original_mark_keys_and_stays_bounded():
    dossier, account, options = quick_dossier()
    kwargs = dict(bundle=account, plan=options["plan"], access=options["access"],
                  source_dependencies=options["source_dependencies"])
    review = dossier.review_episode(1, **kwargs)
    assert review.data["episode"]["net_pnl"]["net_pnl"] == -22.0
    assert [row["equity"] for row in review.data["marks"]] == [110., 88.]
    assert review.data["mark_table"]["bundle_id"] == account.identity
    assert "Episode evidence" in render_dossier_review(review)
    with pytest.raises(ResourceLimit, match="mark budget"):
        dossier.review_episode(1, **kwargs, max_marks=1)
    with pytest.raises(PermissionError, match="review cutoff"):
        dossier.review_episode(1, **(kwargs | {"access": replace(kwargs["access"], cutoff_ns=1)}))


def trace_catalog(directory, forward, fold_id):
    row = next(row for row in forward["origins"] if row["fold_id"] == fold_id)
    cutoff = forward["cutoff_ns"]
    roster = directory / "roster.json"
    horizon = row["information_cutoff_ns"]
    role = forward["contract"]["role"]
    configs = [("roster", roster, dict(start_ns=horizon - 3, end_ns=horizon - 2, ready_ns=horizon - 1))]
    grants = []
    if row["qualified_origin"] is not None:
        for tag, ref in row["qualified_origin"]["refs"].items():
            name = ref["source"]
            if tag == "evidence":
                path = directory / fold_id / (name + ".json")
                original = AccessWitness(**json.loads(path.read_bytes())["witness"])
                grants.append(original.manifest_id)
                clock = dict(start_ns=original.start_ns, end_ns=original.end_ns, ready_ns=original.ready_ns)
            else:
                path = directory / fold_id / (name + ".json")
                clock = dict(start_ns=horizon - 3, end_ns=horizon - 2, ready_ns=horizon - 1)
            configs.append((name, path, clock))
    sources = []
    for name, path, clock in configs:
        content = path.read_bytes()
        identity = sha256(content).hexdigest()
        witness = bind_regime_evidence_source(identity, role=role, **clock)
        sources.append(Source(name, str(path), identity, len(content), witness))
        grants.append(witness.manifest_id)
    access = AccessPolicy("forward-dossier-review", (role,), tuple(grants), cutoff, "diagnostic")
    return EvidenceCatalog(sources, access), access


def test_research_failure_and_abstention_keep_original_scope(tmp_path):
    root = tmp_path / "records"
    root.mkdir()
    dossier = ResearchDossier.assemble(**research_records(root))
    forward = dossier.data["sections"]["forward"]
    for fold_id, expected in (("failed", "FAILED_OPERAND"), ("missing_observer", "MISSING_AT_CUTOFF")):
        catalog, access = trace_catalog(root / "forward-inputs", forward, fold_id)
        review = dossier.review_forward_origin(fold_id, catalog=catalog, access=access)
        assert review.data["disposition"] == expected
        if fold_id == "failed":
            assert review.data["source_ledger"]["operands"]["challenger"]["output_ref"] == "forward-6-1"
            assert "forward-6-1" in render_dossier_review(review)
        else:
            assert review.data["source_ledger"] is None
            assert "RETAINED_OBSERVER_NOT_AVAILABLE_AT_CUTOFF" in render_dossier_review(review)
        with pytest.raises(PermissionError, match="review cutoff"):
            dossier.review_forward_origin(fold_id, catalog=catalog, access=replace(access, cutoff_ns=access.cutoff_ns - 1))

    publication = tmp_path / "publication"
    publication.mkdir()
    cutoff = max(row["cutoff_ns"] for row in dossier.data["provenance"].values())
    registration = DossierPublicationV1("research-development", dossier.identity, dossier.data["schema"],
                                       "synthetic", 0, cutoff, cutoff)
    audience = granted(registration)
    receipt = publish_dossier(publication, dossier, registration=registration, attempt_id=attempt("research"),
                             expected_previous=None, access=audience)
    assert receipt.data["intent"]["registration"]["dossier_id"] == dossier.identity
    assert open_published_dossier(publication, access=audience, expected_stream=registration.stream_id) == dossier
