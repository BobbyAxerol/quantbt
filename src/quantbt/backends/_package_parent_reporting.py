"""Lossless cold projection of the opt-in parent-control snapshot."""


def parent_control_summary(output):
    layout = {name: (width, columns) for name, _dtype, width, columns in output.array_schema}

    def rows(name, convert=int):
        width, columns = layout[name]
        return [dict(zip(columns, map(convert, row), strict=True))
                for row in getattr(output, name).reshape(-1, width)]

    parents = []
    for ids, values, flags in zip(rows("parent_ids"), rows("parent_values"), rows("parent_flags", bool), strict=True):
        if not flags["active_attempt_valid"]:
            ids["active_attempt"] = None
        parents.append({**ids, **values, **flags})
    commands = []
    for index, (ids, values, flags) in enumerate(zip(rows("command_ids"), rows("command_values"), rows("command_flags", bool), strict=True)):
        for name, valid in (("target_total_units", "target_valid"), ("requested_at", "requested_valid"),
                            ("effective_at", "effective_valid"), ("received_at", "received_valid"),
                            ("accepted_target_units", "accepted_target_valid")):
            if not flags[valid]:
                values[name] = None
        if not flags["request_event_id_valid"]:
            ids["request_event_id"] = None
        commands.append({**ids, **values, **flags, "accepted": flags["accepted"] if flags["accepted_valid"] else None,
                         "action": output.actions[index], "reason": output.reasons[index]})
    attempts = []
    for ids, values, flags in zip(rows("attempt_ids"), rows("attempt_values"), rows("attempt_flags", bool), strict=True):
        for name in ("quote_id", "cause_event_id"):
            if not flags[name + "_valid"]:
                ids[name] = None
        attempts.append({**ids, **values, **flags, "committed": flags["committed"] if flags["outcome_valid"] else None})
    return {"schema_version": output.schema_version, "parents": parents, "commands": commands, "attempts": attempts,
            "scope": "SCHEDULED_MODELED_ATOMIC_QUANTITY_CONTROL_NOT_ARBITRARY_GRAPH_OR_VENUE_AMEND"}
