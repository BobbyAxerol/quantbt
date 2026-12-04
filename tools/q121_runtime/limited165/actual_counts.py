"""Input-derived bounds for the registered buy-only static IOC experiments.

This is arithmetic, not an execution permission or an observed-fill estimate.
The caller must authenticate the inventory and bind its descriptor separately.
"""
from dataclasses import asdict, dataclass

from .wire_schema import need


@dataclass(frozen=True, slots=True)
class CaseCounts:
    commands: int
    fills: int
    reports: int
    operations: int
    postings: int
    carry_rows: int
    retained_levels: int
    scheduler_total: int
    scheduler_per_clock: int
    staging_operations: int
    definition_rows: int = 2
    balance_rows: int = 2
    fx_validity_rows: int = 1

    def record(self):
        return asdict(self)


def derive(inventory):
    need(type(inventory) is dict and inventory.get("schema") == "quantbt.q121165.checkpoint_scan.v1"
         and inventory.get("status") == "SOURCE_INVENTORY_ONLY_NOT_EXECUTION"
         and inventory.get("financial_execution") == "NOT_RUN", "registered inventory required")
    slots, arrivals = inventory["slots"], inventory["arrivals"]
    need(type(slots) is list and len(slots) == 4 and type(arrivals) is list, "four registered slots")
    prepared = [s for s in slots if s["disposition"] == "COMMAND_PREPARED_NOT_RUN"]
    need({a["probe_id"] for a in arrivals} == {s["probe_id"] for s in prepared}
         and len(arrivals) == len(prepared), "unique arrival coverage")
    depths = []
    for a in arrivals:
        levels = a["eligible_displayed_levels"]
        d = a["fill_depth_upper"]
        need(type(d) is int and 0 <= d <= 61 and len(levels) == d
             and len({row[0] for row in levels}) == d, "eligible depth bound")
        depths.append(d)
    c, f = len(prepared), sum(depths)
    # One acceptance/rejection plus fills or an unfilled IOC termination.
    r = c + sum(max(1, d) for d in depths)
    b, x = inventory["source_events"], inventory["fx_events"]
    d, k = inventory["projected_input_and_command_clock_density_max"], 8
    levels = inventory["source_retained_key_union_upper"]
    need(all(type(n) is int and n >= 0 for n in (b, x, d, levels))
         and 0 < b <= 12_000 and x <= 100_000 and d <= 128
         and inventory["maximum_lowered_retained_keys_including_tombstones"] <= levels <= 65_536,
         "input cardinality domain")
    # Configure, configure-liquidity and one definition are overbounded by eight.
    # Each book input adds match/receive; each command adds arrival/match, and
    # each report one receive. All admitted input receive clocks equal available.
    total = 3*b + x + k + 3*c + r
    per_clock = 3*d + k + 3*c + r
    result = CaseCounts(c, f, r, 2*c+f, 4*c+3*f, x, levels, total, per_clock,
                        max(depths, default=0)+1)
    need(total <= 100_000 and per_clock <= 1024 and result.staging_operations <= 62,
         "scheduler/staging admission exceeded")
    return result
