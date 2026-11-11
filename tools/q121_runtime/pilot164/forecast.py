"""Admission estimate for the fixed tiny graph, not an economics simulator."""
from . import control as c


def forecast(index, *, owner=c):
    c = owner
    rows = []
    for key, (case, _envelope, _row) in index.items():
        r = case.request
        if r.operations or r.retention != "audit" or r.accounts != (0,) or len(r.currencies) != 1:
            raise ValueError("forecast supports only frozen single-wallet graph")
        orders = r.order_bundle
        if orders is None:
            if r.observation_plan is not None or len(r.carry_bundle.events) != 4:
                raise ValueError("fixed four-event carry graph required")
            commands, fills, snapshots = 0, 0, 0
        else:
            packages = orders.package_bundle
            plans = () if packages is None else packages.plans
            if (orders.algorithm_bundle is not None or orders.liquidity_bundle is not None
                    or any(p.maximum_attempts != 1 or len(p.nodes) != 1 for p in plans)):
                raise ValueError("no callback/algorithm/retry/depth branch in admitted forecast")
            commands = len(orders.scheduled_commands) + len(plans)
            fills = len(orders.opportunities)
            # A deliberately padded sparse event estimate: all input events,
            # command receive/ack/report wakes, package wakes, and grid boundaries.
            from ..request164.preflight import input_events
            snapshots = 2 + len(r.observation_plan.grid_times) + 8 * len(input_events(r)) + 24 * commands + 8 * fills
            if snapshots > 256 or commands > 3 or fills > 2:
                raise ValueError("tiny fixed graph exceeds forecast qualification")
        rows.append(dict(key=key, requested_history=r.observation_plan is not None,
            padded_snapshot_estimate=snapshots, commands=commands, opportunities=fills,
            complete_numeric_and_header_forecast_bytes=256 * 1024))
    if tuple(index) != c.SELECTED:
        raise ValueError("exact five-case forecast required")
    total = sum(r["complete_numeric_and_header_forecast_bytes"] for r in rows)
    metadata = 512 * 1024
    c.resources(forecast=total + metadata)
    return dict(status="PASS_FORECAST_FITS_NOT_OBSERVED_OUTPUT", cases=rows,
        output_forecast_bytes=total, command_failure_and_closing_metadata_forecast_bytes=metadata,
        forecast_incremental_bytes=total + metadata, full_output_required=True,
        conditional_scope="FIXED_NO_CALLBACK_ONE_ATTEMPT_GRAPH_ESTIMATE_NOT_GENERAL_WORST_CASE",
        unexpected_growth="STOP_PRESERVE_FULL_OUTPUT_REQUEST_SUCCESSOR_NOT_TRUNCATE")
