"""Read-only per-output admission for the RI Quick account tuple."""

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import APFPlan, RunKey, text
from .apf.errors import ResourceLimit
from .apf.normalization_inputs import revision_reasons, validate_points
from .apf.sources import DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource
from .quick_context import QuickContextV1, QuickSourceAccessV1, align_start_asof
from .quick_mechanism import MECHANISM_REQUIREMENTS, mechanism_inventory
from .regime_conditional_risk import RegimeConditionalRiskV1


_ACCOUNT_ACCESS_ROLES = {
    "IS": "development",
    "full_sample_calibration": "diagnostic_development",
    "retrospective": "diagnostic_development",
    "observed": "diagnostic_development",
    "strict_OOS": "independent_validation",
    "holdout": "holdout",
}
CANONICAL_ECONOMICS_PROFILE = "CANONICAL_FLOW_FX_V1"
_REQUIRED_FIELDS = {
    "QUALIFICATION": ("manifest",),
    "STATE_NET_PNL": ("net_pnl",),
    "STATE_PERIOD_RETURNS": ("simple_net_return", "log_net_return", "log_reason", "reasons"),
    "SELECTED_INTERVAL_GROWTH": ("log_net_return", "log_reason", "segment_id", "reasons"),
    "EPISODES": ("unit_nav", "investment_drawdown", "reasons"),
    "OCCUPANCY": ("account_opening_clock", "state_observations"),
    "CLOSED_ACTION_RECOVERY": ("closed_action_roster",),
    "CONDITIONAL_RISK": ("simple_net_return", "net_pnl", "conditional_risk_plan"),
    "DOSSIER": ("qualified_quick_outputs",),
}


def _authorize(manifest, source_dependencies, plan, access):
    meta = manifest.record.data
    role, clock = meta["evidence_role"], meta["clock"]
    if role not in _ACCOUNT_ACCESS_ROLES or role not in plan.allowed_roles or meta["stage"] not in plan.allowed_stages:
        raise PermissionError("account role or stage is not permitted for Quick")
    account = AccessWitness(manifest.identity, _ACCOUNT_ACCESS_ROLES[role], clock["start_ns"],
                            clock["end_ns"], max(clock["end_ns"], clock["available_at_ns"]))
    access.require(account)
    sources = {(item.source_id, item.revision): item for item in source_dependencies}
    declared = {(row["source_id"], row["revision"]) for row in meta["source_revisions"]}
    if not declared or set(sources) != declared or len(sources) != len(source_dependencies):
        raise PermissionError("Quick requires exact access witnesses for all declared source revisions")
    if revision_reasons(meta):
        raise PermissionError("account source dependency graph is not reconciled")
    for item in sources.values():
        witness = item.witness
        if not item.matches(account.manifest_id):
            raise PermissionError("account dependency witness does not match the exact source binding")
        if witness.ready_ns > plan.asof_ns:
            raise PermissionError("account dependency unavailable at the requested snapshot")
        access.require(witness)
    return (account, *(item.witness for item in sources.values()))


def _opening_grid_blocker(clock, points, plan, *, single_segment=False):
    if (plan.calendar not in {"UTC", "UTC_24x7"} or clock["calendar"] != plan.calendar or
            plan.frequency_ns is None or clock["frequency_ns"] not in {None, plan.frequency_ns}):
        return "unsupported_tuple", "EXPLICIT_COMPATIBLE_UTC_GRID_REQUIRED"
    if len(points) < 2 or points[0]["time_ns"] != clock["start_ns"] or points[-1]["time_ns"] != clock["end_ns"]:
        return "missing_evidence", "COMPLETE_VALUATION_PATH_REQUIRED"
    if single_segment and len({point["segment_id"] for point in points}) != 1:
        return "unsupported_tuple", "SINGLE_CAPITAL_SEGMENT_REQUIRED"
    if any(right["time_ns"] - left["time_ns"] != plan.frequency_ns for left, right in zip(points, points[1:])):
        return "missing_evidence", "OBSERVED_VALUATION_GRID_INCOMPLETE"
    return "compute_from_existing", None


def _account_blocker(meta, tables, plan, path_kind, economics_profile, *, clock_only=False):
    scope, clock, economics = meta["scope"], meta["clock"], meta["economics"]
    points = tables["economic_path"]
    if path_kind != "CONTINUOUS_ACCOUNT_ATTRIBUTION" or (
        scope["kind"], scope["attribution"]
    ) != ("ACCOUNT", "ACCOUNT_ONLY"):
        return "unsupported_tuple", "CONTINUOUS_PHYSICAL_ACCOUNT_REQUIRED"
    if meta["status"] != "COMMITTED" or clock["watermark_ns"] != clock["end_ns"]:
        return "missing_evidence", "COMPLETED_ACCOUNT_HORIZON_REQUIRED"
    if economics_profile is not None and any(
            row["role"] != meta["evidence_role"] for row in meta.get("data_role_intervals", ())):
        return "unsupported_tuple", "UNIFORM_ACCOUNT_DATA_ROLE_REQUIRED"
    if clock_only:
        return _opening_grid_blocker(clock, points, plan)
    if economics_profile is None:
        if economics["flow_contract"] != "ATTESTED_NONE":
            return "unsupported_tuple", "NO_EXTERNAL_FLOW_ATTESTATION_REQUIRED"
        if tables.get("cashflows"):
            return "unsupported_tuple", "CASHFLOW_TAPE_OUTSIDE_QUICK_SCOPE"
        if tables.get("fx") or len({economics["native_currency"], economics["risk_numeraire"],
                plan.reporting_currency, plan.risk_numeraire}) != 1:
            return "unsupported_tuple", "SINGLE_CURRENCY_AND_NUMERAIRE_REQUIRED"
    else:
        if economics["flow_contract"] not in {"ATTESTED_NONE", "EXPLICIT_EVENTS"}:
            return "missing_evidence", "FLOW_HISTORY_UNKNOWN"
        if economics["flow_contract"] == "EXPLICIT_EVENTS" and "cashflows" not in tables:
            return "missing_evidence", "FLOW_TABLE_MISSING"
        if economics["flow_contract"] == "ATTESTED_NONE" and tables.get("cashflows"):
            return "unsupported_tuple", "NO_FLOW_ATTESTATION_CONTRADICTED"
        if plan.reporting_currency != plan.risk_numeraire:
            return "unsupported_tuple", "COMMON_REPORTING_CURRENCY_AND_NUMERAIRE_REQUIRED"
        if economics["native_currency"] != plan.reporting_currency and not tables.get("fx"):
            return "missing_evidence", "FX_SOURCE_REQUIRED"
    if economics["capital_basis"] != "FULL_ACCOUNT" or economics["valuation_basis"] != "FULL_ECONOMIC_NAV":
        return "unsupported_tuple", "FULL_ACCOUNT_ECONOMIC_NAV_REQUIRED"
    grid = _opening_grid_blocker(clock, points, plan, single_segment=economics_profile is None)
    if grid[1] is not None:
        return grid
    if economics_profile is None and any(
            point["status"] != "VALID" or point["available_at_ns"] > plan.asof_ns for point in points):
        return "missing_evidence", "VALUATION_MISSING_STALE_OR_NOT_AVAILABLE"
    return "compute_from_existing", None


def _output(output, account_status, points, economics_profile, occupancy_status, conditional_plan):
    required_fields = _REQUIRED_FIELDS.get(output, ())
    if output in MECHANISM_REQUIREMENTS:
        blocker, required_fields = MECHANISM_REQUIREMENTS[output]
        status, reason = account_status if account_status[1] else ("missing_evidence", blocker)
    elif output in ("QUALIFICATION", "DOSSIER"):
        status, reason = "compute_from_existing", None
    elif output == "CLOSED_ACTION_RECOVERY":
        status, reason = "missing_evidence", "CLOSED_ACTION_ROSTER_REQUIRED"
    elif output == "OCCUPANCY":
        if economics_profile is None:
            status, reason, required_fields = "unsupported_tuple", "OUTPUT_OUTSIDE_QUICK_SCOPE", ()
        else:
            status, reason = occupancy_status
    elif output in _REQUIRED_FIELDS:
        status, reason = account_status
        if status == "compute_from_existing" and output == "CONDITIONAL_RISK" and conditional_plan is None:
            status, reason = "missing_evidence", "EXPLICIT_CONDITIONAL_RISK_PLAN_REQUIRED"
        if status == "compute_from_existing" and economics_profile is None and points[0]["equity"] <= 0:
            status, reason = "missing_evidence", "POSITIVE_OPENING_CAPITAL_REQUIRED"
    else:
        status, reason = "unsupported_tuple", "OUTPUT_OUTSIDE_QUICK_SCOPE"
    return dict(output=output, status=status, reason=reason, required_fields=required_fields)


def preflight_quick(service, *, population_catalog=None, population_ref=None, **request):
    if (population_catalog is None) != (population_ref is None):
        raise TypeError("population catalog and exact reference must be supplied together")
    qualification, bundle = qualify_quick_snapshot(service, **request)
    if population_ref is None:
        return qualification
    from .quick_populations import qualify_population_inventory

    return qualify_population_inventory(service, qualification, bundle, catalog=population_catalog,
                                         ref=population_ref, access=request["access"], plan=request["plan"],
                                         role=_ACCOUNT_ACCESS_ROLES[qualification.data["account_role"]])


def qualify_quick_snapshot(service, *, run, plan, access, source_dependencies, context, path_kind, outputs,
                           economics_profile=None, conditional_plan=None):
    if (type(run) is not RunKey or type(plan) is not APFPlan or
            type(access) is not AccessPolicy or type(context) is not QuickContextV1):
        raise TypeError("Quick requires an exact RunKey, APFPlan, AccessPolicy and QuickContextV1")
    if type(source_dependencies) is not tuple or any(type(item) is not QuickSourceAccessV1 for item in source_dependencies):
        raise TypeError("immutable tuple of QuickSourceAccessV1 required")
    if type(outputs) is not tuple or not outputs:
        raise ValueError("explicit immutable Quick output tuple required")
    for name in outputs:
        text(name, "requested output")
    if len(set(outputs)) != len(outputs):
        raise ValueError("distinct Quick outputs required")
    text(path_kind, "declared evaluation path kind")
    if economics_profile is not None and economics_profile != CANONICAL_ECONOMICS_PROFILE:
        raise ValueError("unsupported Quick economics profile")
    if conditional_plan is not None:
        if type(conditional_plan) is not RegimeConditionalRiskV1 or "CONDITIONAL_RISK" not in outputs:
            raise TypeError("typed plan applies only to the requested conditional risk output")
        if len(conditional_plan.chronology_order) + len(conditional_plan.mixture) > service.budget.max_rows:
            raise ResourceLimit("conditional risk plan exceeds the service row budget")
    if access.purpose == "selection" or plan.asof_ns > access.cutoff_ns:
        raise PermissionError("Quick is descriptive and requires a current cutoff")
    if len(context.observations) > service.budget.max_rows:
        raise ResourceLimit("Quick context row budget exceeded")

    source = service.source
    if type(source) not in (DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource):
        raise TypeError("Quick requires a built-in APF source with manifest-first authorization")
    authorized = {}

    def admit(manifest):
        if manifest.key != run:
            return False
        authorized[manifest.identity] = _authorize(manifest, source_dependencies, plan, access)
        return True

    catalog = source.catalog(asof_ns=plan.asof_ns, selection_mode=plan.selection_mode, admit_manifest=admit)
    if not catalog.manifests:
        raise LookupError("pinned account evidence absent or unavailable at the requested cutoff")
    (manifest,) = catalog.manifests
    witnesses = authorized[manifest.identity]
    (bundle,) = catalog.snapshot((run,))
    if bundle.manifest.identity != manifest.identity:
        raise PermissionError("account evidence changed after authorization")
    data = bundle.record.data
    meta, tables = data["manifest"], data["tables"]
    if (len(bundle.record.payload.encode("utf-8")) > service.budget.max_total_bytes or
            sum(map(len, tables.values())) > service.budget.max_rows):
        raise ResourceLimit("Quick account evidence exceeds service budget")
    points = tables["economic_path"]
    validate_points(points, meta)
    clock = meta["clock"]
    if any(point["available_at_ns"] > clock["available_at_ns"] for point in points):
        raise PermissionError("account publication precedes the availability of a retained mark")

    account_status = _account_blocker(meta, tables, plan, path_kind, economics_profile)
    occupancy_status = (_account_blocker(meta, tables, plan, path_kind, economics_profile, clock_only=True)
                        if economics_profile is not None and "OCCUPANCY" in outputs else None)
    decisions = [_output(name, account_status, points, economics_profile, occupancy_status, conditional_plan)
                 for name in outputs]
    periods = []
    if any(row["status"] == "compute_from_existing" and row["output"] not in ("QUALIFICATION", "DOSSIER")
           for row in decisions):
        periods, selected = align_start_asof(points, context, access)
        witnesses += selected
    dependencies = sorted({witness.identity for witness in witnesses})
    binding = dict(
        evidence_id=bundle.identity, manifest_id=manifest.identity, plan_id=plan.identity,
        path_kind=path_kind, label_policy="START_ASOF",
        axis_id=context.axis_id, scope_id=context.scope_id, periods=periods,
        capital_segment_id=points[0]["segment_id"] if account_status[1] is None else None,
    )
    if economics_profile is not None:
        binding["economics_profile"] = economics_profile
        binding["capital_segments"] = list(dict.fromkeys(point["segment_id"] for point in points))
    if conditional_plan is not None:
        binding["conditional_risk_plan_id"] = conditional_plan.identity
    qualification = dict(
        schema="quantbt.ri.quick_preflight.v1", binding=binding, content_id=digest(binding),
        usage_id=digest(dict(policy=access.identity, dependencies=dependencies, cutoff_ns=plan.asof_ns)),
        dependency_ids=dependencies, outputs=decisions, account_role=meta["evidence_role"],
        account_status=account_status[0], account_reason=account_status[1],
        interval=dict(start_ns=clock["start_ns"], end_ns=clock["end_ns"],
                      observed_rows=len(points), requested_frequency_ns=plan.frequency_ns),
        account_fields_owner="quantbt.diagnostics.QuantBTDiagnostics.prepare_returns",
    )
    mechanism_outputs = tuple(output for output in outputs if output in MECHANISM_REQUIREMENTS)
    if mechanism_outputs:
        qualification["mechanism"] = mechanism_inventory(meta, tables, mechanism_outputs, account_status[1])
    return Record.of(qualification), bundle
