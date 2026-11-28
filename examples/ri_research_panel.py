"""Read one fixed synthetic bank and its retained continuous return paths."""

from dataclasses import replace
from pathlib import Path
from statistics import mean

from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, AlphaDiagnostics, DiagnosticContext, DiagnosticObservation, DiagnosticResearch,
    DiagnosticTrial, bind_regime_evidence_source, freeze_regime_trial_ledger,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


PATH = "CONTINUOUS_ACCOUNT_ATTRIBUTION"
METRIC = "net_simple_mean.v1"
RANGES = dict(branch=["off", "on"], window=(1, 4),
              filter=dict(kind="integer", low=1, high=9, active_if={"branch": ["on"]}))
STATES = ("efficient", "efficient", "choppy", "choppy", "UNKNOWN", "choppy")


def panel_inputs():
    context = DiagnosticContext("synthetic-alpha", "synthetic-market", "synthetic-economics",
                                "retained-path", ((METRIC, "decimal_return"),),
                                METRIC, "maximize", "fixed-bank", outcome_blind_roster=True)
    cohort = AccessWitness("panel-cohort", "synthetic", 10, 16, 20)
    policy = AccessPolicy("panel-review", ("synthetic",), (cohort.manifest_id,), 25, "diagnostic")
    owner = AlphaDiagnostics(RANGES, context=context, access=policy)
    series = (
        ("a", "off", 1, 1, (.04, .02, -.08, -.06, 0., -.07)),
        ("a-alias", "off", 1, 9, (.05, .05, -.02, -.02, 0., -.02)),
        ("b", "on", 2, 3, (.02, 0., -.02, -.02, 0., -.02)),
        ("c", "on", 3, 3, (.03, .03, -.04, -.06, 0., -.04)),
        ("failed", "on", 4, 3, None),
    )
    rows = tuple(DiagnosticObservation.from_params(
        geometry=owner.geometry, params=dict(branch=branch, window=window, filter=setting),
        metrics={METRIC: mean(values) if values is not None else None}, context_id=context.identity,
        evaluation_id=name, witness=cohort, source_ref=f"synthetic-original:{name}",
        status="COMPLETE" if values is not None else "FAILED",
    ) for name, branch, window, setting, values in series)
    statuses = (("COMPLETE", "a", None), ("COMPLETE", "a-alias", None),
                ("COMPLETE", "a", None), ("COMPLETE", "b", None), ("COMPLETE", "c", None),
                ("PRUNED", "a-alias", "DUPLICATE_EFFECTIVE_PARAMS"), ("FAILED", "failed", "FAILED_RUN"))
    research = DiagnosticResearch(context.identity, cohort, "synthetic:sealed-trials", view="prefix",
        trials=tuple(DiagnosticTrial(f"trial-{index}", index, status, evaluation, reason)
                     for index, (status, evaluation, reason) in enumerate(statuses)), requested_trials=len(statuses))
    objective = dict(metric_id=METRIC, unit="decimal_return", direction=context.direction)
    bank = Record.of(dict(schema="quantbt.ri.regime_candidate_bank.v1", context_id=context.identity,
        geometry_id=owner.geometry.identity, objective=objective, path_kind=PATH,
        candidate_ids=[rows[index].point.identity for index in (0, 2, 3, 4)]))
    ledger = freeze_regime_trial_ledger(research, rows, path_kind=PATH)
    binding = dict(context_id=context.identity, bank_id=bank.identity, path_kind=PATH,
                   role=cohort.role, window=dict(start_ns=10, end_ns=16))
    intervals = [dict(id=f"period-{index}", start_ns=10 + index, end_ns=11 + index,
                      state=state, available_ns=10 + index, vintage=f"state-v1:{index}")
                 for index, state in enumerate(STATES)]
    partition = Record.of(dict(schema="quantbt.ri.regime_scoring_partition.v1", binding=binding, axis_id="one-axis",
                               states=["efficient", "choppy", "UNKNOWN", "empty"], intervals=intervals))
    paths = []
    for row, (_, _, _, _, values) in zip(rows[:-1], series[:-1]):
        retained = values[:-1] if row.evaluation_id == "c" else values
        cells = [dict(state=state, interval_ids=[intervals[i]["id"] for i, _ in pairs],
                      value=mean(value for _, value in pairs))
                 for state in dict.fromkeys(STATES)
                 if (pairs := [(i, v) for i, v in enumerate(retained) if STATES[i] == state])]
        paths.append(dict(evaluation_id=row.evaluation_id, candidate_id=row.point.identity, source_ref=row.source_ref,
                          samples=[dict(interval_id=intervals[i]["id"], net_simple_return=value)
                                   for i, value in enumerate(retained)], cells=cells))
    paths = Record.of(dict(schema="quantbt.ri.regime_retained_candidate_paths.v1", binding=binding,
                           partition_id=partition.identity, ledger_snapshot_id=ledger.data["snapshot_id"],
                           metric=dict(objective, estimator="arithmetic_mean.v1",
                                       channel="RETAINED_PERIOD_NET_SIMPLE_RETURN"), paths=paths))
    return owner, rows, research, dict(bank=bank, ledger=ledger, partition=partition, paths=paths)


def seal_panel(destination, owner, research, records, *, clocks=None):
    root = Path(destination)
    root.mkdir()
    sources = []
    defaults = dict(bank=(1, 5, 9), ledger=(10, 16, 21), partition=(10, 16, 22), paths=(10, 16, 22))
    for name, record in records.items():
        path = root / (name + ".json")
        content = record.payload.encode("utf-8")
        path.write_bytes(content)
        start, end, ready = (clocks or {}).get(name, defaults[name])
        witness = bind_regime_evidence_source(record.identity, role=research.witness.role,
                                              start_ns=start, end_ns=end, ready_ns=ready)
        sources.append(Source(name, str(path), record.identity, len(content), witness))
    owner.access = replace(owner.access, manifests=(research.witness.manifest_id,
                                                   *(source.witness.manifest_id for source in sources)))
    catalog = EvidenceCatalog(sources, owner.access)
    return dict(research=research, catalog=catalog, **{name + "_ref": catalog.ref(name) for name in records})


def panel_example(destination):
    owner, rows, research, records = panel_inputs()
    request = seal_panel(destination, owner, research, records)
    return owner.qualify_regime_panel(rows, **request)
