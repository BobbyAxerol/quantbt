"""RI-06 contracts over synthetic, frozen trial and candidate bank sources."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, AlphaDiagnostics, DiagnosticBudget, DiagnosticContext,
    DiagnosticObservation, DiagnosticResearch, DiagnosticTrial, bind_regime_evidence_source,
    freeze_regime_trial_ledger,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


PATH = "CONTINUOUS_ACCOUNT_ATTRIBUTION"
RESET = "INDEPENDENT_RESET_ENVIRONMENTS"
RANGES = {"branch": ["off", "on"], "window": (1, 4),
          "filter": {"kind": "integer", "low": 1, "high": 9, "active_if": {"branch": ["on"]}}}


def inputs():
    context = DiagnosticContext("alpha", "market", "net_policy", "route",
        (("unit_net.v1", "decimal_return"),), "unit_net.v1", "maximize", "synthetic_bank")
    grants = AccessPolicy("read", ("synthetic",), ("cohort",), 30, "diagnostic")
    owner = AlphaDiagnostics(RANGES, context=context, access=grants)
    cohort = AccessWitness("cohort", "synthetic", 10, 20, 23)

    def row(name, params, score, **options):
        return DiagnosticObservation.from_params(
            geometry=owner.geometry, params=params, metrics={"unit_net.v1": score},
            context_id=context.identity, evaluation_id=name, witness=options.pop("witness", cohort),
            source_ref="synthetic:" + name, **options,
        )

    rows = (
        row("off", {"branch": "off", "window": 1, "filter": 1}, 0.),
        row("alias", {"branch": "off", "window": 1, "filter": 9}, 0.),
        row("no-primary", {"branch": "on", "window": 2, "filter": 3}, None),
        row("off-bank", {"branch": "on", "window": 3, "filter": 3}, -.02),
        row("short-window", {"branch": "on", "window": 4, "filter": 3}, -.01,
            witness=replace(cohort, end_ns=19)),
        row("runtime-failed", {"branch": "on", "window": 2, "filter": 3}, None, status="FAILED"),
    )
    attempts = tuple(DiagnosticTrial(f"t{n}", n, status, evaluation, reason)
                     for n, (status, evaluation, reason) in enumerate((
                         ("COMPLETE", "off", None), ("COMPLETE", "alias", None),
                         ("PRUNED", "alias", "DUPLICATE_EFFECTIVE_PARAMS"),
                         ("COMPLETE", "no-primary", None), ("COMPLETE", "off-bank", None),
                         ("COMPLETE", "short-window", None), ("FAILED", "runtime-failed", "FAILED_RUN"),
                         ("INFEASIBLE", None, "DOMAIN_CONSTRAINT"), ("CANCELLED", None, "OWNER_STOP"),
                     )))
    research = DiagnosticResearch(context.identity, cohort, "synthetic:trial-ledger",
                                  trials=attempts, requested_trials=12)
    bank = dict(
        schema="quantbt.ri.regime_candidate_bank.v1",
        context_id=context.identity, geometry_id=owner.geometry.identity,
        objective=dict(metric_id=context.primary_metric, unit="decimal_return", direction="maximize"),
        path_kind=PATH, candidate_ids=[rows[i].point.identity for i in (0, 2, 4)],
    )
    return owner, rows, research, bank


def register(tmp_path, owner, rows, research, bank, *, bank_ready=9, ledger_ready=24, ledger_path=PATH):
    clocks = (dict(start_ns=1, end_ns=5, ready_ns=bank_ready),
              dict(start_ns=10, end_ns=20, ready_ns=ledger_ready))
    content = Record.of(bank), freeze_regime_trial_ledger(research, rows, path_kind=ledger_path)
    sources = []
    for ident, record, timing in zip(("bank", "ledger"), content, clocks, strict=True):
        path = tmp_path / (ident + ".json")
        raw = record.payload.encode()
        path.write_bytes(raw)
        artifact_id = sha256(raw).hexdigest()
        witness = bind_regime_evidence_source(artifact_id, role="synthetic", **timing)
        sources.append(Source(ident, str(path), artifact_id, len(raw), witness))
    owner.access = replace(owner.access, manifests=("cohort", *(source.witness.manifest_id for source in sources)))
    catalog = EvidenceCatalog(sources, owner.access)
    return dict(research=research, catalog=catalog, bank_ref=catalog.ref("bank"), ledger_ref=catalog.ref("ledger"))


def test_regime_trial_audit_keeps_common_bank_masks_failures_and_missingness(tmp_path, monkeypatch):
    owner, rows, research, bank = inputs()
    request = register(tmp_path, owner, rows, research, bank)
    monkeypatch.setattr(owner, "_associations", lambda *args: pytest.fail("preflight ran analysis"))
    record = owner.qualify_regime_panel(rows, **request)
    assert record == owner.qualify_regime_panel(reversed(rows), **request)
    data = record.data
    assert data["objective"] == bank["objective"]
    assert data["ledger_snapshot_id"] == freeze_regime_trial_ledger(research, rows, path_kind=PATH).data["snapshot_id"]
    assert data["refs"]["ledger"] == request["ledger_ref"]
    coverage = data["coverage"]
    assert coverage["status"] == "PARTIAL"
    assert coverage["supported_candidate_ids"] == bank["candidate_ids"][:1]
    assert coverage["missing_candidate_ids"] == bank["candidate_ids"][1:]
    assert coverage["off_bank_candidate_ids"] == [rows[3].point.identity]
    assert coverage["distinct_eligible_evaluations"] == 2
    assert coverage["status_counts"] == dict(COMPLETE=5, PRUNED=1, FAILED=1, INFEASIBLE=1, CANCELLED=1)
    assert coverage["declared_trial_budget"] == 12 and len(coverage["attempts"]) == 9
    first, alias, pruned, missing, off_bank, short, failed, infeasible, cancelled = coverage["attempts"]
    assert first["candidate_id"] == alias["candidate_id"] == pruned["candidate_id"]
    assert first["active_axes"] == alias["active_axes"] == ["branch", "window"]
    assert first["eligibility"] == "ELIGIBLE_RETAINED_SCALAR"
    assert missing["eligibility"] == "PRIMARY_METRIC_UNAVAILABLE"
    assert off_bank["eligibility"] == "OUTSIDE_FROZEN_BANK"
    assert short["eligibility"] == "SCORED_WINDOW_MISMATCH"
    assert pruned["reason"] == "DUPLICATE_EFFECTIVE_PARAMS"
    assert failed["reason"] == "FAILED_RUN"
    assert infeasible["candidate_id"] is cancelled["candidate_id"] is None
    assert data["panel"]["status"] == "MISSING_PREREQUISITES"


def test_full_bank_coverage_keeps_regime_cells_open_and_reused_evaluation_distinct(tmp_path):
    owner, rows, research, original = inputs()
    rows = rows[:2]
    bank = original | {"candidate_ids": original["candidate_ids"][:1]}
    research = replace(research, trials=research.trials[:2] + (DiagnosticTrial("reuse", 2, "COMPLETE", "off"),))
    result = owner.qualify_regime_panel(rows, **register(tmp_path, owner, rows, research, bank)).data
    assert result["coverage"]["status"] == "COMPLETE"
    assert result["coverage"]["distinct_eligible_evaluations"] == 2
    assert result["coverage"]["missing_candidate_ids"] == []
    assert result["panel"]["reasons"] == [
        "CANDIDATE_REGIME_CELLS_REQUIRED", "COMPARABLE_PATH_AND_PARTITION_EVIDENCE_REQUIRED"]


def test_an_unlinked_observation_is_retained_in_coverage_without_support(tmp_path):
    owner, rows, research, bank = inputs()
    rows = rows[:2]
    bank = bank | {"candidate_ids": bank["candidate_ids"][:1]}
    research = replace(research, trials=research.trials[:1])
    result = owner.qualify_regime_panel(rows, **register(tmp_path, owner, rows, research, bank)).data
    assert result["coverage"]["status"] == "PARTIAL"
    assert result["coverage"]["missing_candidate_ids"] == []
    assert result["coverage"]["unlinked_observation_ids"] == ["alias"]
    assert result["coverage"]["distinct_eligible_evaluations"] == 1


@pytest.mark.parametrize("field,value", [
    ("geometry_id", "another-schema"), ("context_id", "other-context"),
    ("objective", {"metric_id": "unit_net.v1", "unit": "quote", "direction": "maximize"}),
    ("objective", {"metric_id": "unit_net.v2", "unit": "decimal_return", "direction": "maximize"}),
    ("objective", {"metric_id": "unit_net.v1", "unit": "decimal_return", "direction": "minimize"}),
])
def test_context_geometry_and_each_objective_component_require_exact_match(tmp_path, field, value):
    owner, rows, research, bank = inputs()
    request = register(tmp_path, owner, rows, research, bank | {field: value})
    with pytest.raises(ValueError, match="context, active schema or objective"):
        owner.qualify_regime_panel(rows, **request)


def test_conditional_mask_must_match_canonical_geometry_even_with_sealed_claim(tmp_path):
    owner, rows, research, bank = inputs()
    forged = replace(rows[0], point=replace(rows[0].point, active_names=("branch", "window", "filter")))
    rows = (forged, *rows[1:])
    request = register(tmp_path, owner, rows, research, bank)
    with pytest.raises(ValueError, match="canonical geometry"):
        owner.qualify_regime_panel(rows, **request)


@pytest.mark.parametrize("field", ["attempt_order", "metric_value", "path_kind"])
def test_changed_attempt_observation_or_path_cannot_reuse_registered_binding(tmp_path, field):
    owner, rows, research, bank = inputs()
    registration = register(tmp_path, owner, rows, research, bank, ledger_path=RESET if field == "path_kind" else PATH)
    if field == "attempt_order":
        swapped = (replace(research.trials[1], ordinal=0), replace(research.trials[0], ordinal=1))
        registration["research"] = replace(research, trials=swapped + research.trials[2:])
    elif field == "metric_value":
        rows = (replace(rows[0], metrics=Record.of({"unit_net.v1": .01})), *rows[1:])
    with pytest.raises(ValueError, match="registered snapshot and evaluation path"):
        owner.qualify_regime_panel(rows, **registration)


@pytest.mark.parametrize("gate", ["source_grant", "cutoff", "late_bank", "premature_ledger"])
def test_current_rights_and_vintage_gate_precede_payload_lookup(tmp_path, monkeypatch, gate):
    owner, rows, research, bank = inputs()
    request = register(tmp_path, owner, rows, research, bank,
                       bank_ready=10 if gate == "late_bank" else 9,
                       ledger_ready=22 if gate == "premature_ledger" else 24)
    if gate == "source_grant":
        owner.access = replace(owner.access, manifests=owner.access.manifests[:-1])
    elif gate == "cutoff":
        owner.access = replace(owner.access, cutoff_ns=23)
    monkeypatch.setattr(request["catalog"], "require_ref", lambda *args: pytest.fail("lookup before authorization"))
    with pytest.raises(PermissionError):
        owner.qualify_regime_panel(rows, **request)


def test_observation_cannot_be_newer_than_frozen_cohort_even_within_current_cutoff(tmp_path):
    owner, rows, research, bank = inputs()
    rows = (replace(rows[0], witness=replace(rows[0].witness, ready_ns=24)), *rows[1:])
    request = register(tmp_path, owner, rows, research, bank)
    with pytest.raises(PermissionError, match="precedes a retained observation"):
        owner.qualify_regime_panel(rows, **request)


def test_manifest_bytes_rechecked_after_warm_catalog_read(tmp_path):
    owner, rows, research, bank = inputs()
    request = register(tmp_path, owner, rows, research, bank)
    owner.qualify_regime_panel(rows, **request)
    (tmp_path / "ledger.json").write_text("{}")
    with pytest.raises(ValueError, match="changed since"):
        owner.qualify_regime_panel(rows, **request)


@pytest.mark.parametrize("change", ["clock", "ledger_bytes"])
def test_current_grant_cannot_be_relabeled_to_cover_a_new_clock_or_artifact(tmp_path, monkeypatch, change):
    owner, rows, research, bank = inputs()
    request = register(tmp_path, owner, rows, research, bank)
    source_data = request["catalog"].manifest.data["sources"]
    sources = [Source(**(entry | {"witness": AccessWitness(**entry["witness"])})) for entry in source_data]
    if change == "clock":
        original = sources[0]
        sources[0] = replace(original, witness=replace(original.witness, ready_ns=8))
    else:
        trial = replace(research.trials[0], elapsed_seconds=.01)
        research = replace(research, trials=(trial, *research.trials[1:]))
        payload = freeze_regime_trial_ledger(research, rows, path_kind=PATH).payload.encode()
        (tmp_path / "ledger.json").write_bytes(payload)
        sources[1] = replace(sources[1], sha256=sha256(payload).hexdigest(), bytes=len(payload))
    catalog = EvidenceCatalog(sources, owner.access)
    request = dict(research=research, catalog=catalog, bank_ref=catalog.ref("bank"), ledger_ref=catalog.ref("ledger"))
    monkeypatch.setattr(catalog, "require_ref", lambda *args: pytest.fail("lookup before binding check"))
    with pytest.raises(PermissionError, match="exact source bytes, role and clocks"):
        owner.qualify_regime_panel(rows, **request)


def test_bank_budget_and_duplicate_members_are_rejected(tmp_path):
    owner, rows, research, bank = inputs()
    owner.budget = DiagnosticBudget(max_observations=2)
    with pytest.raises(ValueError, match="bounded distinct canonical"):
        owner.qualify_regime_panel(rows, **register(tmp_path, owner, rows, research, bank))
    duplicate_bank = bank | {"candidate_ids": [bank["candidate_ids"][0]] * 2}
    with pytest.raises(ValueError, match="bounded distinct canonical"):
        owner.qualify_regime_panel(rows, **register(tmp_path, owner, rows, research, duplicate_bank))
