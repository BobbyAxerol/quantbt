"""Reference-first APF dependence from canonical returns and observed grids."""
import numpy as np

from quantbt.diagnostics.apf.contracts import RunKey
from quantbt.diagnostics.apf.dependence import pair_diagnostics
from quantbt.diagnostics.apf.research_inputs import aligned


def activity(rows, times):
    mapping = {}
    for row in rows:
        if row["time_ns"] in mapping or type(row["active"]) is not bool:
            raise ValueError("unique typed activity grid required")
        mapping[row["time_ns"]] = row["active"]
    if any(t not in mapping for t in times):
        raise ValueError("activity missing at canonical period endpoint")
    return np.asarray([mapping[t] for t in times], dtype=bool)


def dependence_view(result, footprints, recipe):
    data = result.record.data
    keys = {entry["manifest"]["key"]["run_id"]:RunKey(**entry["manifest"]["key"]) for entry in data["series"]}
    out = {}
    for contrast in data["joint_replay"]["contrasts"]:
        baseline, candidate = contrast["resolved_right"], contrast["resolved_left"]
        panel = aligned(result, (keys[baseline], keys[candidate]), recipe.evaluation_start_ns, recipe.evaluation_end_ns)
        if not panel["complete"]:
            raise ValueError("complete canonical paired calendar required")
        times = [b for _, b in panel["intervals"]]
        logs = [[r["log_net_return"] for r in column] for column in panel["rows"]]
        out[contrast["name"]] = dict(baseline=baseline, candidate=candidate,
            basis="PAIRED_ACTUAL_ACCOUNT_RETURNS_NOT_ISOLATED_ALPHA_LEGS",
            activity_basis="NONZERO_RETAINED_SPOT_QUANTITY_OR_DERIVATIVE_LOTS_AT_DAILY_ENDPOINT",
            diagnostics=pair_diagnostics(panel["values"][:, 0], panel["values"][:, 1], recipe,
                log_left=None if any(v is None for v in logs[0]) else logs[0],
                log_right=None if any(v is None for v in logs[1]) else logs[1],
                active_left=activity(footprints[baseline]["grid_footprint"], times),
                active_right=activity(footprints[candidate]["grid_footprint"], times)))
    return out
