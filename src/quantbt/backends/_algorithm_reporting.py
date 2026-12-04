"""Cold task report from native buffers; no matching or account replay."""


def algorithm_summary(output):
    contingent = {}
    if "bracket_actual_fill_v1" in output.policy_kind:
        reader = getattr(output, "contingent_bracket_states", None)
        if not callable(reader):
            raise ValueError("actual-fill bracket output requires its native state reader")
        state = reader()
        if (type(state) is not dict or state.get("schema") != "quantbt.order.contingent_bracket_state.v1"
                or type(state.get("tasks")) is not list):
            raise ValueError("invalid actual-fill bracket state schema")
        for row in state["tasks"]:
            if type(row) is not dict or type(row.get("policy_id")) is not int or row["policy_id"] in contingent:
                raise ValueError("duplicate or invalid actual-fill bracket policy identity")
            contingent[row["policy_id"]] = row
    schema = {name: (width, columns) for name, _dtype, width, columns in output.array_schema}

    def rows(name):
        width, columns = schema[name]
        return [dict(zip(columns, map(int, row), strict=True))
                for row in getattr(output, name).reshape(-1, width)]

    ids, times, values = rows("task_ids"), rows("task_times"), rows("task_values")
    valid = output.task_time_valid.reshape(-1, schema["task_time_valid"][0])
    tasks = []
    for i, (identity, clock, counts) in enumerate(zip(ids, times, values, strict=True)):
        for field, present in zip(schema["task_time_valid"][1], valid[i], strict=True):
            if not present:
                clock[field] = None
        target = counts["original_target_count"]
        tasks.append({**identity, "policy": output.policy_kind[i], "locus": output.locus[i],
            "quantity_unit": output.quantity_unit[i], "clock_ns": clock, "counts": counts,
            "actor_known_status": output.known_status[i], "actual_entry_task_status": output.actual_status[i],
            "reason": output.reasons[i],
            "actual_original_completion": counts["actual_filled_count"] / target if target > 0 else None,
            "trace_dropped": output.trace_dropped[i]})
        if output.policy_kind[i] == "bracket_actual_fill_v1":
            state = contingent.pop(identity["policy_id"], None)
            if state is None:
                raise ValueError("actual-fill bracket state missing for the original policy")
            tasks[-1]["contingent_bracket"] = state
    if contingent:
        raise ValueError("foreign actual-fill bracket state has no matching policy")
    return {"schema_version": output.schema_version, "tasks": tasks,
        "detail_status": "OMITTED_BY_RETENTION" if not output.audit_available else
            "PARTIAL_TRACE" if any(output.trace_dropped) else "AVAILABLE",
        "completion_scope": "ORIGINAL_ENTRY_TASK_DEMAND_NOT_PROTECTION_FLATNESS_OR_PACKAGE_COMPLETION",
        "financial_scope": "GROSS_EXECUTED_LOTS_NOT_NET_SPENDABLE_BALANCE",
        "native_profile_scope": "GENERIC_MODELED_NO_VENUE_MAPPING_CERTIFICATE",
        "calibration_status": "NOT_CERTIFIED"}
