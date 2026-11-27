"""RI Quick reads witnessed completed accounts; no strategy or replay."""

from dataclasses import replace
import json

import pytest

from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, DirectoryEvidenceSource, EvidenceBudget, EvidenceBundle,
    InMemoryEvidenceSource, QuantBTDiagnostics, QuickContextV1, QuickSourceAccessV1, QuickStateV1,
)
from quantbt.diagnostics.apf.errors import ResourceLimit
from quantbt.diagnostics.apf.sources import _DirectoryEntry
from tests.apf_q12113.fixtures import bundle, flow, flow_manifest, manifest, mark, plan
from tests.apf_q12113.test_sources import _directory


HOUR = 3_600_000_000_000
OUTPUTS = ("QUALIFICATION", "STATE_NET_PNL", "STATE_PERIOD_RETURNS", "EPISODES",
           "CLOSED_ACTION_RECOVERY", "DOSSIER")
PATH = "CONTINUOUS_ACCOUNT_ATTRIBUTION"
SOURCE_ROLE = "diagnostic_development"
STATE_INPUT = AccessWitness("sealed-context-input", SOURCE_ROLE, -8 * HOUR, 0, 0)


def account(*, values=None, points=None, end=12, **manifest_changes):
    meta = manifest(end=end * HOUR, evidence_role="IS")
    meta.update(manifest_changes)
    if points is not None:
        return EvidenceBundle.from_frames(meta, economic_path=points)
    if values is None:
        values = [100.] * (end + 1)
    return bundle(values, times=tuple(i * HOUR for i in range(end + 1)), meta=meta)


def state(begin, end, *, label="A", revision="a1", delay=0, sequence=1, expires=24,
          dependencies=(STATE_INPUT,)):
    return QuickStateV1(begin * HOUR, end * HOUR, end * HOUR, end * HOUR + delay,
                        sequence, expires * HOUR, revision, label, SOURCE_ROLE, dependencies)


def inputs(evidence, rows=(), *, apf=None, outputs=OUTPUTS):
    meta = evidence.manifest.record.data
    clock = meta["clock"]
    sources = tuple(QuickSourceAccessV1.bind(
        evidence.manifest.identity, row["source_id"], row["revision"], role="development",
        start_ns=clock["start_ns"], end_ns=clock["end_ns"], ready_ns=clock["available_at_ns"]
    ) for row in meta["source_revisions"])
    context = QuickContextV1("regime", "reference", tuple(rows))
    apf = apf or plan(asof_ns=clock["available_at_ns"], frequency_ns=HOUR, allowed_roles=("IS",))
    granted = (evidence.manifest.identity, *(s.witness.manifest_id for s in sources),
               *(context.witness(row).manifest_id for row in rows),
               *(ref.manifest_id for row in rows for ref in row.dependencies))
    access = AccessPolicy("quick-review", ("development", SOURCE_ROLE), tuple(dict.fromkeys(granted)),
                          apf.asof_ns, "diagnostic")
    return dict(run=evidence.manifest.key, plan=apf, access=access, source_dependencies=sources,
                context=context, path_kind=PATH, outputs=outputs)


def preflight(evidence, rows=(), **options):
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    return service.preflight_quick(**inputs(evidence, rows, **options)).data


def by_output(result):
    return {row["output"]: (row["status"], row["reason"]) for row in result["outputs"]}


@pytest.mark.parametrize("bar_hours", [4, 8])
@pytest.mark.parametrize("delay,sequence,first_offset", [(0, 1, 0), (0, 2, 1), (0, 3, 1), (1, 0, 1)])
def test_quick_does_not_use_incomplete_bars_or_delivery_after_open(bar_hours, delay, sequence, first_offset):
    view = preflight(account(), (state(0, bar_hours, delay=delay, sequence=sequence),))
    periods = view["binding"]["periods"]
    assert len(periods) == 12
    assert all(p["label"] == "UNKNOWN" for p in periods[:bar_hours + first_offset])
    assert periods[bar_hours + first_offset]["label"] == "A"
    assert periods[bar_hours + first_offset]["start_ns"] == (bar_hours + first_offset) * HOUR


def test_quick_revisions_apply_forward_and_expiry_does_not_resurrect_older_states():
    a = state(0, 4, expires=20)
    correction = state(0, 4, label="A2", revision="a2", delay=2 * HOUR, expires=20)
    newest = state(4, 8, label="B", revision="b1", expires=10)
    obsolete = replace(correction, revision="a3", available_ns=9 * HOUR, label="A3")
    view = preflight(account(), (newest, obsolete, a, correction))
    rows = view["binding"]["periods"]
    assert [p["label"] for p in rows] == ["UNKNOWN"] * 4 + ["A"] * 2 + ["A2"] * 2 + ["B"] * 2 + ["UNKNOWN"] * 2
    assert rows[-1]["reason"] == "STATE_EXPIRED_AT_OPEN"


def test_quick_future_state_mutation_cannot_change_earlier_bindings_or_request_new_rights():
    evidence = account()
    original = (state(0, 4), state(8, 12, label="past-the-last-open", revision="future"))
    args = inputs(evidence, original)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    before = service.preflight_quick(**args)
    mutated = replace(args["context"], observations=(original[0], replace(original[1], label="new value")))
    assert service.preflight_quick(**(args | {"context": mutated})) == before


def test_quick_rights_rechecked_after_apf_numeric_cache_fill():
    evidence = account()
    args = inputs(evidence, (state(0, 4),))
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    service.prepare_returns(runs=(args["run"],), plan=args["plan"])
    assert service.work["normalizations"] == 1
    first = service.preflight_quick(**args)
    assert service.preflight_quick(**args) == first
    for omitted in (evidence.manifest.identity, STATE_INPUT.manifest_id,
                    args["source_dependencies"][0].witness.manifest_id,
                    args["context"].witness(args["context"].observations[0]).manifest_id):
        policy = replace(args["access"], manifests=tuple(x for x in args["access"].manifests if x != omitted))
        with pytest.raises(PermissionError):
            service.preflight_quick(**(args | {"access": policy}))
    with pytest.raises(PermissionError, match="descriptive"):
        service.preflight_quick(**(args | {"access": replace(args["access"], purpose="selection")}))
    with pytest.raises(PermissionError, match="cutoff"):
        service.preflight_quick(**(args | {"access": replace(args["access"], cutoff_ns=11 * HOUR)}))
    other_policy = replace(args["access"], policy_id="second-reader")
    second = service.preflight_quick(**(args | {"access": other_policy})).data
    assert second["content_id"] == first.data["content_id"]
    assert second["usage_id"] != first.data["usage_id"]
    assert service.work["normalizations"] == 1 and service.work["financial_replays"] == 0


def test_quick_disallows_substituted_witness_and_source_revision():
    evidence = account()
    args = inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    (source,) = args["source_dependencies"]
    for candidate in [(), (replace(source, revision="2"),), (replace(source, witness=STATE_INPUT),)]:
        with pytest.raises(PermissionError, match="source"):
            service.preflight_quick(**(args | {"source_dependencies": candidate}))
    late_context = replace(args["plan"], asof_ns=11 * HOUR)
    with pytest.raises(LookupError, match="unavailable"):
        service.preflight_quick(**(args | {"plan": late_context}))


def test_quick_rejects_source_graph_missing_a_parent_witness():
    evidence = account(source_revisions=[
        dict(source_id="nav", revision="1", kind="valuation", independent=False,
             depends_on=[dict(source_id="missing", revision="2")]),
    ])
    with pytest.raises(PermissionError, match="graph"):
        preflight(evidence)


def test_quick_filename_free_identity_and_no_implicit_normalization(tmp_path):
    evidence = account(values=[100., 110., 88., 96.8], end=3)
    args = inputs(evidence, (state(-4, 0),))
    _directory(tmp_path / "account", evidence)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path))
    left, right = memory.preflight_quick(**args), folder.preflight_quick(**args)
    assert left.payload == right.payload
    assert left.data["binding"]["evidence_id"] == evidence.identity
    detached = left.data
    detached["binding"]["periods"].clear()
    assert len(json.loads(left.payload)["binding"]["periods"]) == 3
    assert memory.work == folder.work == dict(normalizations=0, cache_hits=0, cache_evictions=0, financial_replays=0)
    current = memory.prepare_returns(runs=(args["run"],), plan=args["plan"]).to_dict()["series"][0]["panel"]
    assert [row["net_pnl"] for row in current["rows"][1:]] == pytest.approx([10, -22, 8.8])
    assert current["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.2)
    verdicts = by_output(left.data)
    assert verdicts["EPISODES"] == ("compute_from_existing", None)
    assert verdicts["CLOSED_ACTION_RECOVERY"] == ("missing_evidence", "CLOSED_ACTION_ROSTER_REQUIRED")
    assert verdicts["DOSSIER"] == ("unsupported_tuple", "QUICK_DOSSIER_STAGE_PENDING")


def test_quick_authorizes_before_duplicate_archive_loads(tmp_path, monkeypatch):
    evidence = account()
    _directory(tmp_path / "copy-a", evidence)
    _directory(tmp_path / "copy-b", evidence)
    service = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path))
    args = inputs(evidence)
    access = replace(args["access"], manifests=("unrelated",))

    def read_denied(*args, **kwargs):
        pytest.fail("authorization must precede duplicate archive loads")

    monkeypatch.setattr(_DirectoryEntry, "load", read_denied)
    with pytest.raises(PermissionError, match="authorized"):
        service.preflight_quick(**(args | {"access": access}))


@pytest.mark.parametrize("points,reason", [
    ([], "COMPLETE_VALUATION_PATH_REQUIRED"),
    ([mark(0, 100.), mark(3 * HOUR, 101.)], "OBSERVED_VALUATION_GRID_INCOMPLETE"),
    ([mark(0, 100.), dict(mark(HOUR, 101.), status="STALE"), mark(2 * HOUR, 102.),
      mark(3 * HOUR, 103.)], "VALUATION_MISSING_STALE_OR_NOT_AVAILABLE"),
])
def test_quick_partial_qualification_never_invents_path(points, reason):
    result = preflight(account(points=points, end=3))
    assert by_output(result)["STATE_NET_PNL"] == ("missing_evidence", reason)
    assert by_output(result)["QUALIFICATION"] == ("compute_from_existing", None)
    assert not result["binding"]["periods"]


def test_quick_rejects_unsealed_mark_availability_even_if_read_at_later_cutoff():
    points = [mark(0, 100.), dict(mark(HOUR, 110.), available_at_ns=2 * HOUR)]
    evidence = account(points=points, end=1)
    apf = plan(asof_ns=3 * HOUR, frequency_ns=HOUR, allowed_roles=("IS",))
    with pytest.raises(PermissionError, match="retained mark"):
        preflight(evidence, apf=apf)


def test_quick_explicit_flows_are_outside_slice_and_reset_identity_is_kept():
    meta = flow_manifest(end=HOUR)
    meta["evidence_role"] = "IS"
    evidence = bundle((100., 165.), times=(0, HOUR), meta=meta,
                      cashflows=[flow(HOUR // 2, 50., 100., 150.)])
    assert by_output(preflight(evidence))["STATE_NET_PNL"] == (
        "unsupported_tuple", "NO_EXTERNAL_FLOW_ATTESTATION_REQUIRED")
    evidence = account()
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    args = inputs(evidence) | {"path_kind": "INDEPENDENT_RESET_ENVIRONMENTS"}
    actual = service.preflight_quick(**args).data
    assert actual["binding"]["path_kind"] == "INDEPENDENT_RESET_ENVIRONMENTS"
    assert actual["account_reason"] == "CONTINUOUS_PHYSICAL_ACCOUNT_REQUIRED"


def test_quick_keeps_canonical_terminal_and_later_denominator_separate():
    evidence = account(values=[100., 0., 0.], end=2)
    args = inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    quick = service.preflight_quick(**args).data
    assert quick["account_status"] == "compute_from_existing"
    rows = service.prepare_returns(runs=(args["run"],), plan=args["plan"]).to_dict()["series"][0]["panel"]["rows"]
    assert rows[1]["net_pnl"] == -100
    assert rows[1]["simple_net_return"] == -1
    assert rows[1]["log_net_return"] is None
    assert rows[1]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert rows[2]["simple_net_return"] is None
    assert "NONPOSITIVE_CAPITAL_CONTINUATION" in rows[2]["reasons"]


def test_quick_nonpositive_opening_withholds_canonical_pnl_and_return_outputs():
    result = preflight(account(values=[0., 0.], end=1))
    assert by_output(result)["STATE_NET_PNL"] == ("missing_evidence", "POSITIVE_OPENING_CAPITAL_REQUIRED")
    assert by_output(result)["STATE_PERIOD_RETURNS"] == ("missing_evidence", "POSITIVE_OPENING_CAPITAL_REQUIRED")
    assert by_output(result)["QUALIFICATION"] == ("compute_from_existing", None)


def test_quick_account_role_is_bound_to_the_manifest():
    evidence = account(evidence_role="strict_OOS")
    reviewed = plan(asof_ns=12 * HOUR, frequency_ns=HOUR, allowed_roles=("strict_OOS",))
    args = inputs(evidence, apf=reviewed)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    with pytest.raises(PermissionError, match="role/manifest"):
        service.preflight_quick(**args)
    access = replace(args["access"], roles=(*args["access"].roles, "independent_validation"),
                     purpose="independent_validation")
    assert service.preflight_quick(**(args | {"access": access})).data["account_role"] == "strict_OOS"


def test_quick_corrected_manifest_requires_new_grants_even_if_the_run_key_matches():
    original = account()
    corrected = account(values=[101.] * 13)
    args = inputs(original)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((corrected,)))
    assert corrected.manifest.key == original.manifest.key
    with pytest.raises(PermissionError, match="role/manifest"):
        service.preflight_quick(**args)
    rebound = service.preflight_quick(**inputs(corrected)).data
    original_binding = preflight(original)["binding"]
    assert rebound["binding"]["evidence_id"] != original_binding["evidence_id"]


def test_quick_rejects_ambiguous_delivery_bad_dependency_and_context_budget():
    ready = state(0, 4)
    with pytest.raises(ValueError, match="completed observation"):
        replace(ready, available_ns=3 * HOUR)
    with pytest.raises(ValueError, match="dependency"):
        replace(ready, dependencies=())
    with pytest.raises(ValueError, match="dependency"):
        replace(ready, dependencies=(replace(STATE_INPUT, ready_ns=5 * HOUR),))
    with pytest.raises(ValueError, match="ambiguous"):
        QuickContextV1("regime", "reference", (ready, replace(ready, revision="second")))
    evidence = account()
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)), budget=EvidenceBudget(max_rows=1))
    args = inputs(evidence, (ready, state(4, 8)))
    with pytest.raises(ResourceLimit, match="context"):
        service.preflight_quick(**args)
