"""Write a compact real-pack normalization receipt, never a financial PASS."""
from dataclasses import asdict, fields
import argparse
import hashlib
import json
from pathlib import Path

from tools.q121_runtime.wfo163_hybrid import HOUR_MS, load_hybrid_market


def normalize(pack, review, output, *, start, stop):
    output = Path(output)
    lane = Path(__file__).resolve().parents[2] / ".maturin/q121-16-3/attempt-001"
    if not output.resolve().is_relative_to(lane.resolve()) or output.exists() or output.is_symlink():
        raise ValueError("new receipt must remain in the registered retained lane")
    facts = load_hybrid_market(pack, start_open_ms=start, end_open_exclusive_ms=stop, fact_review=review)
    prefix = facts.prefix(start+24*HOUR_MS)
    raw_review = Path(review).read_bytes()
    report = dict(schema="quantbt.q121163.hybrid_market_admission.v1",
        status="HYBRID_FACTS_NORMALIZED_STUDY_PROFILE_PENDING", source_review_sha256=hashlib.sha256(raw_review).hexdigest(),
        source_review_status=json.loads(raw_review)["status"], raw_modified=False,
        source_count=len(facts.sources), start_open_ms=start, end_open_exclusive_ms=stop,
        authoritative_hour_count=len(facts.grid_open_ms), valid_spot_hours=len(facts.spot.open_ms),
        missing_spot_hours=sum((g.end_open_exclusive_ms-g.start_open_ms)//HOUR_MS
            for g in facts.spot_gaps if g.reason == "MISSING_SOURCE_OPEN"),
        excluded_spot_hours=len(facts.excluded_spot), perpetual_hours=len(facts.perpetual.open_ms),
        funding_calculation_rows=len(facts.funding.calc_time_ms),
        normalized_identity=facts.identity, archive_custody_identity=facts.custody_identity,
        first_day_prefix_identity=prefix.identity, assumptions=asdict(facts.assumptions),
        owned_numeric_bytes=sum(getattr(frame, item.name).nbytes for frame in
            (facts.spot, facts.perpetual, facts.funding) for item in fields(frame) if item.init)
            +facts.grid_open_ms.nbytes,
        gaps=[asdict(gap) for gap in facts.spot_gaps],
        exclusions=[asdict(row) for row in facts.excluded_spot],
        sources=[asdict(source) for source in facts.sources],
        finance_executions=0, optimizer_proposals=0, venue_calibration="NOT_CERTIFIED")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--stop", type=int, required=True)
    args = parser.parse_args()
    result = normalize(args.pack, args.review, args.output, start=args.start, stop=args.stop)
    print(json.dumps({key:result[key] for key in ("status", "source_count", "authoritative_hour_count",
        "valid_spot_hours", "missing_spot_hours", "excluded_spot_hours", "funding_calculation_rows",
        "owned_numeric_bytes", "normalized_identity")}, sort_keys=True))


if __name__ == "__main__":
    main()
