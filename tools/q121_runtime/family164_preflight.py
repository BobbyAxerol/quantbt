"""Read existing ETH custody and weekly input support, without execution."""
from __future__ import annotations

from bisect import bisect_right
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import time

from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"
HOUR = 3_600_000
DAY = 24*HOUR
MAX_MS = ((1 << 63)-2)//1_000_000


def ordered(values, *, hourly):
    if (not isinstance(values, (list, tuple)) or len(values) > 100_000
            or any(type(t) is not int or not 0 <= t <= MAX_MS or hourly and t % HOUR for t in values)
            or any(b <= a for a, b in zip(values, values[1:]))):
        raise ValueError("bounded unique chronological integer source clocks required")
    return values


def weekly_support(*, start_ms, stop_ms, spot_open_ms, perpetual_open_ms, funding_time_ms):
    """Input coverage only: no orders, fills, campaigns, PnL or finance inference."""
    if (type(start_ms) is not int or type(stop_ms) is not int
            or not 0 <= start_ms < stop_ms <= MAX_MS or start_ms % HOUR or stop_ms % HOUR
            or stop_ms-start_ms > 40_000*HOUR):
        raise ValueError("bounded explicit hourly half-open scope required")
    spot = set(ordered(spot_open_ms, hourly=True))
    perp = set(ordered(perpetual_open_ms, hourly=True))
    funding = ordered(funding_time_ms, hourly=False)
    result = []
    for midnight in range(start_ms//DAY*DAY, stop_ms, DAY):
        if midnight < start_ms or datetime.fromtimestamp(midnight/1000, timezone.utc).weekday() != 0:
            continue
        action = midnight+HOUR
        if action >= stop_ms:
            continue
        prior, missing = midnight-HOUR, []
        for valid, reason in ((prior in spot, "MISSING_PRIOR_SPOT_CLOSE"),
                (prior in perp, "MISSING_PRIOR_PERPETUAL_CLOSE"),
                (action in spot, "MISSING_ACTION_SPOT_OPEN"),
                (action in perp, "MISSING_ACTION_PERPETUAL_OPEN")):
            if not valid:
                missing.append(reason)
        # The decision is one ns after midnight. A source at midnight is past;
        # a source one ms later is not. Never round a funding calc_time.
        at = bisect_right(funding, midnight)
        history = list(funding[max(0, at-3):at])
        if len(history) < 3:
            missing.append("INSUFFICIENT_FUNDING_HISTORY")
        exit_at = (action+7*DAY)*1_000_000
        result.append(dict(decision_at_ns=midnight*1_000_000+1,
            first_permitted_action_ns=action*1_000_000, prior_candle_open_ms=prior,
            prior_funding_times_ms=history, missing_inputs=missing,
            input_coverage_ready=not missing, scheduled_exit_ns=exit_at,
            exit_inside_horizon=exit_at < stop_ms*1_000_000))
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_existing_pack():
    from tools.q121_runtime.wfo163_hybrid import load_hybrid_market

    old = ROOT/".maturin/q121-16-3/attempt-001"
    review = old/"market-facts-review-v3.json"
    if digest(review) != "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78":
        raise ValueError("exact retained source review required")
    start, stop = 1640995200000, 1704067200000
    # One closing-source hour is custody-only. It cannot enter policy history
    # before its own clock or supply an order at/after the terminal boundary.
    market = load_hybrid_market(old/"market-pack", start_open_ms=start,
        end_open_exclusive_ms=stop+HOUR, fact_review=review)
    rows = weekly_support(start_ms=start, stop_ms=stop,
        spot_open_ms=market.spot.open_ms.tolist(),
        perpetual_open_ms=market.perpetual.open_ms.tolist(),
        funding_time_ms=market.funding.calc_time_ms.tolist())
    within = market.funding.calc_time_ms < stop
    return dict(schema="quantbt.q121164.existing_eth_preflight.v1",
        status="SOURCE_INPUT_SUPPORT_ONLY_NOT_FINANCIAL_ADMISSION",
        interval_start="2022-01-01T00:00:00Z", interval_end_exclusive="2024-01-01T00:00:00Z",
        review_sha256=digest(review), market_identity=market.identity,
        custody_identity=market.custody_identity,
        source_archives=[dict(kind=s.kind, month=s.month, url=s.url,
            archive_sha256=s.archive_sha256, csv_sha256=s.csv_sha256) for s in market.sources],
        expected_scored_hours=(stop-start)//HOUR,
        valid_spot_scored_rows=int((market.spot.open_ms < stop).sum()),
        valid_perpetual_scored_rows=int((market.perpetual.open_ms < stop).sum()),
        excluded_spot_scored_rows=sum(e.open_ms < stop for e in market.excluded_spot),
        actual_spot_gaps=[dict(start_open_ms=g.start_open_ms,
            end_open_exclusive_ms=g.end_open_exclusive_ms, reason=g.reason) for g in market.spot_gaps],
        funding_calc_records_in_scope=int(within.sum()),
        funding_records_not_at_nominal_00_08_16=int((within & (market.funding.calc_time_ms % (8*HOUR) != 0)).sum()),
        exact_closing_funding_calc_records=int((market.funding.calc_time_ms == stop).sum()),
        closing_source_rows_after_horizon=int((market.funding.calc_time_ms > stop).sum()),
        weekly_slots=len(rows), slots_with_required_input_coverage=sum(r["input_coverage_ready"] for r in rows),
        exit_strictly_inside_horizon=sum(r["exit_inside_horizon"] for r in rows), weekly_input_coverage=rows,
        data_roles=dict(closed_bars="AVAILABLE_NOT_BEFORE_CLOSE_PLUS_ONE_MS_MODELED",
            weekly_decision="MONDAY_00_UTC_PLUS_ONE_NS", activation="MONDAY_01_UTC",
            funding="EXACT_CALC_TIME_NOT_OBSERVED_PUBLICATION_OR_PAYMENT",
            terminal="NO_NEW_SIGNAL_OR_ORDER_AT_CLOSING", quote_numeraire="USDT_NOT_USD"),
        financial_executions=0, optimizer_attempts=0, network_requests=0,
        actual_fills=None, actual_closed_campaigns=None,
        missing_admission=["PUBLIC_RECIPE_AND_FINANCIAL_PILOT", "EXECUTION_CAPACITY_AND_CLOCKS",
            "MODELED_FINITE_CREDIT_RATE_AND_RISK", "INDEPENDENT_ACCOUNT_RECONCILIATION"])


def main():
    import os
    fs = os.statvfs(ROOT)
    if fs.f_bavail*fs.f_frsize < 5*1024**3+16*1024**2 or fs.f_favail < 10_000:
        raise ValueError("source preflight disk/inode admission failed")
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-eth-preflight", command=[__file__]):
        output = LANE/"existing-eth-inputs-01.json"
        if output.exists():
            raise ValueError("readback output is immutable, not automatically rerun")
        start = time.monotonic()
        source = digest(Path(__file__))
        result = inspect_existing_pack()
        result.update(seconds=time.monotonic()-start, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            source_sha256=source, source_unchanged=digest(Path(__file__)) == source)
        if not result["source_unchanged"] or result["peak_rss_bytes"] > 2*1024**3:
            result["status"] = "FAIL_RETAINED"
        with output.open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps({k: v for k, v in result.items() if k not in
            ("source_archives", "weekly_input_coverage", "actual_spot_gaps")}, sort_keys=True))
        return 1 if result["status"] == "FAIL_RETAINED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
