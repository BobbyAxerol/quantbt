"""Fixed native package V1 wire layout, shared by cold display and outcome authority."""

_RISK = "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"
_IDS = "package_id node_id order_id"
PACKAGE_V1 = {
    "package_ids": ("uint64", "package_id profile_revision account"),
    "package_values": ("int64", "starts_at deadline_at as_of target_units actual_matched_units known_matched_units steps trace_dropped actor_at physical_observed_at adverse_completion_paths rejected_completion_paths"),
    "package_flags": ("bool", "quantity_complete lifecycle_complete sweep_complete sweep_specified stopped failed pending_atomic actor_at_valid physical_observed_at_valid"),
    "package_risk": ("float64", _RISK),
    "package_risk_valid": ("bool", _RISK),
    "leg_ids": ("uint64", "package_id node_id"),
    "leg_values": ("int64", "requested_count actual_filled_count actual_fill_lots working_count pending_count terminal_count attempts allocated_resource_count"),
    "balance_ids": ("uint64", "package_id account currency"),
    "balance_counts": ("int64", "available reserved locked principal interest receivable payable"),
    "trace_ids": ("uint64", _IDS),
    "trace_valid": ("bool", _IDS),
    "trace_values": ("int64", "at count"),
    "mandate_ids": ("uint64", "factor_id factor_unit_code risk_currency"),
    "mandate_values": ("float64", "target tolerance exposure_per_lot"),
    "mandate_clocks": ("int64", "factor_economic_at factor_available_at maximum_age_ns"),
    "mandate_valid": ("bool", "has_hedge_mandate"),
    "match_ids": ("uint64", "package_id source_event_id quote_id"),
    "match_valid": ("bool", "package_id source_event_id quote_id"),
    "match_values": ("int64", "actual_units economic_at available_at"),
}


def validate_package_layout(output):
    import numpy as np

    if type(output.schema_version) is not int or output.schema_version != 1 or type(output.audit_available) is not bool:
        raise ValueError("native package V1 schema and boolean retention required")
    seen, sizes = set(), {}
    for name,dtype,width,columns in output.array_schema:
        expected = PACKAGE_V1.get(name)
        if (name in seen or expected is None or dtype != expected[0] or type(width) is not int
                or tuple(columns) != tuple(expected[1].split()) or width != len(columns)):
            raise ValueError("package layout differs from fixed native V1 contract")
        seen.add(name)
        array = getattr(output,name)
        if array is None and name.startswith("trace_") and not output.audit_available:
            sizes[name] = 0
            continue
        if (type(array) is not np.ndarray or array.dtype != np.dtype(dtype) or array.dtype.hasobject
                or array.ndim != 1 or array.size % width):
            raise ValueError("package buffer differs from fixed primitive V1 schema")
        sizes[name] = array.size//width
    if seen != set(PACKAGE_V1):
        raise ValueError("complete native package V1 layout required")
    groups = (
        ("package_ids package_values package_flags package_risk package_risk_valid mandate_ids mandate_values mandate_clocks mandate_valid",
         ("policies","loci","reasons","adverse_status")),
        ("leg_ids leg_values",("leg_dispositions","leg_units")),
        ("balance_ids balance_counts",()), ("match_ids match_valid match_values",()),
        ("trace_ids trace_valid trace_values",("trace_kinds","trace_reasons") if output.audit_available else ()),
    )
    for names,metadata in groups:
        lengths = [sizes[name] for name in names.split()]+[len(getattr(output,name)) for name in metadata]
        if len(set(lengths)) != 1:
            raise ValueError("unaligned native package V1 rows")
    if not output.audit_available and (sizes["trace_ids"] or output.trace_kinds is not None or output.trace_reasons is not None):
        raise ValueError("omitted package trace must not contain audit rows")
