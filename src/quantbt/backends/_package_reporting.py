"""Cold adaptation of typed package buffers, without execution/account replay."""


def package_summary(output):
    schema = {name: (width, columns) for name, _dtype, width, columns in output.array_schema}

    def rows(name, conversion=int):
        width, columns = schema[name]
        return [dict(zip(columns, map(conversion, row), strict=True))
                for row in getattr(output, name).reshape(-1, width)]

    packages = []
    risks, valid = rows("package_risk", float), rows("package_risk_valid", bool)
    mandates=[{**ids,**values,**clock} if present else None for ids,values,clock,present in zip(
        rows("mandate_ids"),rows("mandate_values",float),rows("mandate_clocks"),output.mandate_valid,strict=True)]
    for i, (identity, counts, flags) in enumerate(zip(rows("package_ids"), rows("package_values"), rows("package_flags", bool), strict=True)):
        risk = {key: value if valid[i][key] else None for key, value in risks[i].items()}
        if not flags["actor_at_valid"]:counts["actor_at"]=None
        if not flags["physical_observed_at_valid"]:counts["physical_observed_at"]=None
        packages.append({**identity, **counts, **flags, "policy": output.policies[i],
                         "locus": output.loci[i], "reason": output.reasons[i],
                         "risk": risk,"hedge_mandate":mandates[i],"adverse_status":output.adverse_status[i]})
    legs = [{**identity, **values, "actor_known_disposition": output.leg_dispositions[i],
             "demand_unit": output.leg_units[i]}
            for i, (identity, values) in enumerate(zip(rows("leg_ids"), rows("leg_values"), strict=True))]
    balances = [{**identity, **values} for identity, values in
                zip(rows("balance_ids"), rows("balance_counts"), strict=True)]
    matches=[]
    for identity,values,valid in zip(rows("match_ids"),rows("match_values"),rows("match_valid",bool),strict=True):
        if not valid["quote_id"]:identity["quote_id"]=None
        matches.append({**identity,**values})
    result = {"schema_version": output.schema_version, "packages": packages,
            "legs": legs, "balances": balances,
            "atomic_commits":matches,
            "balance_scope": "CANONICAL_ACCOUNT_SNAPSHOT_REPEATED_BY_PACKAGE_NOT_ADDITIVE_WALLETS",
            "completion_scope": "QUANTITY_AND_LIFECYCLE_SEPARATE_NOT_NATIVE_SETTLEMENT_FINALITY",
            "profile_scope": "GENERIC_MODELED_NOT_VENUE_NATIVE_OR_OBSERVED_RFQ",
            "risk_scope": "DECLARED_FACTOR_AND_NUMERAIRE_NOT_FITTED_BETA",
            "projection_scope": "ACTUAL_STATE_PLUS_ELIGIBLE_HEDGE_COMMITMENTS_NOT_ALL_PRIMARY_COMPLETIONS",
            "full_pending_residual_envelope": "AUDIT_ONLY_CANONICAL_FULL_FILL_SUBSETS_AT_FROZEN_RESERVE_PRICES_EXPLICIT_UNAVAILABLE_FOR_AMBIGUOUS_PACKETS",
            "detail_status": "OMITTED_BY_RETENTION" if not output.audit_available else
                "PARTIAL_TRACE" if any(p["trace_dropped"] for p in packages) else "AVAILABLE"}
    getter = getattr(output, "get_parent_control_output", None)
    parent = None if getter is None else getter()
    if parent is not None:
        from ._package_parent_reporting import parent_control_summary
        result["parent_control"] = parent_control_summary(parent)
    return result
