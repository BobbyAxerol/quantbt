"""Retained observation appearances, never physical-work or fit authority."""
from collections import Counter
import math


def summarize(origins, *, expected_origins, expected_metric_id):
    if type(expected_origins) is not int or expected_origins <= 0 or len(origins) != expected_origins:
        raise ValueError("explicit complete origin population required")
    seen, groups, units = set(), [], set()
    names = ("missing", "known", "sum_appearances", "active", "zero", "appearances")
    totals = {role: Counter(dict.fromkeys(names, 0)) for role in ("is", "forward")}
    statuses = {role: Counter() for role in totals}
    maxima = {role: [] for role in totals}
    for origin in origins:
        identity = origin["task_id"]
        if identity in seen or origin["verification"] != "unverified":
            raise ValueError("unique unverified origin references required")
        seen.add(identity)
        row = {key:origin[key] for key in ("task_id", "origin", "is_days", "forward_days", "verification")}
        for role in totals:
            ids, counts = set(), Counter(dict.fromkeys(names, 0))
            observed_statuses = Counter()
            values = []
            for item in origin[role]:
                key, count = item["evaluation_id"], item["activity"]
                if key in ids: raise ValueError("duplicate retained evaluation within origin/role")
                ids.add(key)
                observed_statuses[item["status"]] += 1
                units.add(item["metric_contract_id"])
                if item["metric_contract_id"] != expected_metric_id:
                    raise ValueError("activity unit is not the declared financial fill metric")
                if count is not None and (type(count) is not int or count < 0):
                    raise ValueError("exact nonnegative activity or missing required")
                if count is None: counts["missing"] += 1
                else:
                    counts["known"] += 1
                    counts["sum_appearances"] += count
                    counts["active" if count else "zero"] += 1
                    values.append(count)
                    maxima[role].append(dict(activity=count, task_id=identity, origin=origin["origin"],
                        evaluation_id=key, params=dict(item["params"]), status=item["status"]))
                counts["appearances"] += 1
            row[role] = dict(counts, minimum=min(values) if values else None,
                maximum=max(values) if values else None, status_counts=dict(observed_statuses))
            totals[role].update(counts)
            statuses[role].update(observed_statuses)
        for key in ("is_days", "forward_days"):
            if type(row[key]) not in (int, float) or not math.isfinite(row[key]) or row[key] <= 0:
                raise ValueError("finite positive observed horizon required")
        groups.append(row)
    result = dict(scope="RETAINED_UNVERIFIED_ACTIVITY_NOT_CURRENT_ACCOUNT_WORK_OR_FIT",
        origins=len(groups), activity_unit="native_original_fill_count_v1",
        metric_contract_ids=sorted(units), by_origin=groups, populations={}, maximum_witnesses={})
    result["status_counts"] = {role:dict(values) for role, values in statuses.items()}
    for role, counts in totals.items():
        result["populations"][role] = dict(counts)
        highest = max((row["activity"] for row in maxima[role]), default=None)
        tied = [row for row in maxima[role] if row["activity"] == highest]
        result["maximum_witnesses"][role] = dict(maximum=highest, tie_count=len(tied),
            representative=min(tied, key=lambda row:(row["task_id"], row["evaluation_id"])) if tied else None,
            representative_policy="LEXICOGRAPHIC_RESOURCE_WITNESS_NOT_FINANCIAL_SELECTION")
    result["matched_730D_all_origins"] = all(row["is_days"] == 730 for row in groups)
    result["all_pools_have_128_records"] = all(row["is"].get("appearances", 0) == 128 for row in groups)
    return result
