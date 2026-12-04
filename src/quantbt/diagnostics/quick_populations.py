"""Source-bound readback of completed Reporting V1 populations."""

from quantbt.metrics.report_contracts import ReportingMetricV1
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import EvidenceBundle
from .apf.errors import EvidenceError, ResourceLimit
from .regime_catalog import require_regime_catalog_sources


_SCHEMA = "quantbt.ri.quick_population_inventory.v1"
_OUTPUTS = {
    "REPORT_ACCOUNT_PERIOD": "account_period",
    "REPORT_EXECUTION": "execution",
    "REPORT_CLOSED_TRADE": "closed_trade",
    "REPORT_CLOSED_ACTION": "closed_action",
}
_PREFIXES = {
    "account_period": ("reporting.account.", "reporting.period.", "reporting.drawdown."),
    "execution": ("reporting.execution.",),
    "closed_trade": ("reporting.closed_trade.",),
    "closed_action": ("reporting.closed_action.",),
}


def _binding(bundle):
    meta = bundle.manifest.record.data
    clock = meta["clock"]
    return dict(manifest_id=bundle.manifest.identity, evidence_id=bundle.identity, account_scope_id=meta["scope"]["scope_id"],
                currency=meta["economics"]["native_currency"], start_ns=clock["start_ns"], end_ns=clock["end_ns"],
                role=meta["evidence_role"])


def _seal_group(raw, population, result_id, contract):
    if raw.get("status") != "available":
        return dict(status=raw["status"], reason=raw["reason"], population=population, metrics=[])
    return dict(status="available", reason=None, population=population,
                result_identity=raw.get("result_identity", result_id),
                source_identity=raw.get("source_identity", raw["input_identity"]),
                scope={key: contract[key] for key in ("currency", "baseline_time_ns", "scope_end_ns")},
                contract_identity=raw["contract_identity"], input_identity=raw["input_identity"],
                metrics=raw["metrics"])


def freeze_quick_report_populations(result, *, bundle, reporting, ready_ns, original_stream_requests=None):
    """Seal existing reporting-owner groups against the exact retained APF account.

    For a finalized V2 owned-spot stream, supply its complete original request
    tuple in admission order. Static result routes retain their existing inputs.
    """
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    from quantbt.core.results import BacktestResultV2
    from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
    from quantbt.metrics.reporting.request import ReportingRequest

    if (type(result) not in (BacktestResultV2, NativeFinancialReplayResult)
            or type(bundle) is not EvidenceBundle or type(reporting) is not ReportingRequest):
        raise TypeError("typed completed result, APF bundle and ReportingRequest required")
    if reporting.ledger is not None or reporting.ledger_contracts:
        raise EvidenceError("original closed populations are read only through the completed outcome owner")
    binding = _binding(bundle)
    meta = bundle.manifest.record.data
    tables = bundle.record.data["tables"]
    if (type(ready_ns) is not int or ready_ns < max(meta["clock"]["available_at_ns"], binding["end_ns"])
            or meta["status"] != "COMMITTED" or meta["clock"]["watermark_ns"] != binding["end_ns"]
            or meta["scope"]["kind"] != "ACCOUNT" or meta["economics"]["flow_contract"] != "ATTESTED_NONE"
            or tables.get("cashflows")):
        raise EvidenceError("exact completed no-flow account and publication clock required")
    if type(result) is NativeFinancialReplayResult:
        from .quick_native_cash import native_cash_matches, native_closed_action

        action, retention = native_closed_action(
            result, manifest=meta, points=tables["economic_path"], reporting=reporting,
            original_stream_requests=original_stream_requests)
        result_id = reporting.result_identity
        group = _seal_group(action, "closed_action", result_id, action["contract"])
        group["original_native_cash"] = retention
        if not native_cash_matches(group, meta):
            raise EvidenceError("owned-spot cash population differs from the reviewed roster or cutoff")
        return Record.of(dict(schema=_SCHEMA, binding=binding, ready_ns=ready_ns, result_identity=result_id,
                              groups={"closed_action": group}))
    if original_stream_requests is not None:
        raise EvidenceError("original stream requests require an exact V2 owned-spot result")
    contract = reporting.account
    if (contract.scope, contract.currency, contract.baseline_time_ns, contract.scope_end_ns, contract.baseline_equity) != (
            "full", binding["currency"], binding["start_ns"], binding["end_ns"], float(result.initial_capital)):
        raise EvidenceError("reporting scope, currency and baseline differ from the original account")
    points = tables["economic_path"]
    if [(row["time_ns"], row["equity"]) for row in points] != [
            (int(time.value), float(equity)) for time, equity in result.equity.items()]:
        raise EvidenceError("archived account does not match the exact retained result path")
    closed = completed_outcome_metrics(result)
    result_id = reporting.result_identity
    if closed["result_identity"] is not None and closed["result_identity"] != result_id:
        raise EvidenceError("reporting identity differs from the original outcome owner")
    owner_groups = result.full_report(reporting=reporting)["groups"]
    groups = {name: _seal_group(owner_groups[name], name, result_id, contract.to_metadata())
              for name in ("account_period", "execution")}
    action = closed["closed_action"]
    groups.update(closed_trade=_seal_group(closed, "closed_trade", result_id, closed["contract"]),
                  closed_action=_seal_group(action, "closed_action", result_id, action.get("contract")))
    return Record.of(dict(schema=_SCHEMA, binding=binding, ready_ns=ready_ns, result_identity=result_id, groups=groups))


def _group(source, unit, manifest):
    row = source["groups"].get(unit)
    if row is None:
        return dict(status="missing_evidence", reason="ORIGINAL_POPULATION_NOT_RETAINED")
    if type(row) is not dict:
        return dict(status="invalid_evidence", reason="ORIGINAL_POPULATION_IDENTITY_MISMATCH")
    if row.get("status") != "available":
        disposition = "invalid_evidence" if row.get("status") == "invalid" else "missing_evidence"
        return dict(status=disposition, reason=row.get("reason") or "ORIGINAL_POPULATION_UNAVAILABLE")
    metrics = row.get("metrics")
    expected_scope = dict(currency=source["binding"]["currency"], baseline_time_ns=source["binding"]["start_ns"],
                          scope_end_ns=source["binding"]["end_ns"])
    invalid = dict(status="invalid_evidence", reason="ORIGINAL_POPULATION_IDENTITY_MISMATCH")
    if (row.get("population") != unit or row.get("result_identity") != source["result_identity"]
            or row.get("scope") != expected_scope or type(metrics) is not list or not metrics
            or any(type(row.get(key)) is not str or not row[key] for key in ("source_identity", "input_identity"))):
        return invalid
    try:
        typed = tuple(ReportingMetricV1.from_metadata(metric) for metric in metrics)
    except (TypeError, ValueError):
        return invalid
    if (len({metric.metric_id for metric in typed}) != len(typed)
            or any(not metric.metric_id.startswith(_PREFIXES[unit])
                   or metric.coverage.result_identity != source["result_identity"]
                   or metric.contract_identity != row.get("contract_identity") for metric in typed)):
        return invalid
    if unit == "closed_action":
        from quantbt.core.financial_action_partition import OWNED_SPOT_CASH_RULE_V1

        if ("original_native_cash" in row
                or manifest["economics"]["execution_profile"] == OWNED_SPOT_CASH_RULE_V1):
            from .quick_native_cash import native_cash_matches

            if not native_cash_matches(row, manifest):
                return invalid
    return dict(status="compute_from_existing", reason=None, metric_group=row)


def qualify_population_inventory(service, qualification, bundle, *, catalog, ref, access, plan, role):
    (witness,) = require_regime_catalog_sources(catalog, access, ref)
    if len(catalog.manifest.data["sources"]) != 1:
        raise EvidenceError("one independently registered population inventory is required")
    if witness.role != role or witness.ready_ns > plan.asof_ns:
        raise PermissionError("population inventory role or account snapshot cutoff does not permit this read")
    metadata, = catalog.manifest.data["sources"]
    if (metadata["bytes"] > service.budget.max_artifact_bytes
            or metadata["bytes"] + len(bundle.record.payload.encode()) > service.budget.max_total_bytes):
        raise ResourceLimit("retained reporting population exceeds byte budget")
    catalog.verify_current()
    source = catalog.require_ref(ref)
    if (type(source) is not dict or source.get("schema") != _SCHEMA or source.get("binding") != _binding(bundle)
            or type(source.get("groups")) is not dict or type(source.get("result_identity")) is not str
            or not source["result_identity"] or type(source.get("ready_ns")) is not int
            or source["ready_ns"] < bundle.manifest.record.data["clock"]["available_at_ns"]
            or (witness.start_ns, witness.end_ns, witness.ready_ns) != (
                source["binding"]["start_ns"], source["binding"]["end_ns"], source["ready_ns"])):
        raise EvidenceError("reporting population inventory differs from the authorized account or source clock")
    result = qualification.data
    wanted = [row for row in result["outputs"] if row["output"] in _OUTPUTS]
    reason = result["account_reason"]
    status = result["account_status"]
    if reason is None and (result["binding"].get("economics_profile") is not None
                           or plan.reporting_currency != source["binding"]["currency"]):
        status, reason = "unsupported_tuple", "ORIGINAL_REPORTING_REQUIRES_NATIVE_NO_FLOW_SCOPE"
    manifest = bundle.manifest.record.data
    groups = {row["output"]: (dict(status=status, reason=reason) if reason else
                              _group(source, _OUTPUTS[row["output"]], manifest))
              for row in wanted}
    for row in wanted:
        disposition = groups[row["output"]]
        row.update(status=disposition["status"], reason=disposition["reason"], required_fields=("reporting_population",))
    result["populations"] = dict(source=ref, account=source["binding"], result_identity=source["result_identity"],
                                 outputs=groups)
    result["content_id"] = digest(dict(account=result["content_id"], source=ref))
    dependencies = sorted(set(result["dependency_ids"]) | {witness.identity})
    result["dependency_ids"] = dependencies
    result["usage_id"] = digest(dict(account=result["usage_id"], dependencies=dependencies, policy=access.identity))
    return Record.of(result)
