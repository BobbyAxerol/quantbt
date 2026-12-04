"""Fail-sticky nonfinancial preparation; no native module is loaded here."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
import time
import traceback

from . import spot164_pure as pure


def preflight(output):
    from . import qualify as q
    from .spot164_checks import inspect
    from .spot164_facts import load_market
    from .spot164_native_inputs import sealed_pilot
    from .spot164_packet_gate import qualify_packets
    from .spot164_round import round_config
    started = time.monotonic()
    market = load_market(q.ROOT)
    selected = round_config()
    if selected["name"] == "bands-v2":
        from .spot164_band_inputs import seal_banded_requests
        rows = seal_banded_requests(market, output)
    else:
        rows = [inspect(sealed_pilot(market, family, case)[0])
            for family in ("index_basket", "triangular") for case in ("base", "adverse")]
    packet = qualify_packets(output.parent/"literal-packets")
    # This numeric upper bound includes every history column. Orders/package
    # outputs are separate, preserved by the bounded packet writer, never dropped.
    history = 2*sum(row["conditional_history_numeric_bytes_bound"] for row in rows)
    if history != 40_921_136:
        raise ValueError("frozen eight-history capacity bound differs")
    q.save(output, dict(status="PASS_SEALED_INPUTS_PACKET_AND_LITERAL_ORACLE_GATE", requests=rows,
        packet=packet, all_eight_numeric_history_bound_bytes=history,
        retained_forecast_bytes=64*1024**2, other_outputs="FULL_LOSSLESS_GUARDED_NOT_A_COMPRESSION_GUARANTEE",
        round=selected["name"], market_identity=market.identity,
        new_native_sessions=0, native_imports=0, seconds=time.monotonic()-started))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("tests", "preflight"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--basetemp", type=Path)
    parser.add_argument("--junit", type=Path)
    args = parser.parse_args()
    import os
    if os.environ.get("Q121_SPOT_NATIVE_OWNER") != "APPROVED_SERIAL_GUARD":
        raise ValueError("serial guard required")
    pure.COLD_BACKENDS.add("quantbt.backends.financial_observations")
    boundary, code, error = pure.PureBoundary(), 1, None
    try:
        boundary.install()
        if args.role == "tests":
            import pytest
            roster = sorted(str(p.relative_to(pure.ROOT)) for p in (pure.ROOT/"tests/tools").glob("test_spot164_*.py"))
            code = pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider", "--basetemp="+str(args.basetemp),
                "--junitxml="+str(args.junit), *roster])
        else:
            preflight(args.output)
            code = 0
    except BaseException as exc:
        error = type(exc).__name__+":"+str(exc)
        traceback.print_exc()
    finally:
        try:
            boundary.inspect_loaded(sys.modules)
        except pure.PureViolation:
            code = 1
        report = boundary.report() | dict(command_exit_code=int(code), error=error)
        if code != 0 or error is not None:
            report["status"] = "FAIL_RETAINED"
        with args.output.with_name("pure-boundary.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
    return 0 if report["status"] == "PASS_PURE_BOUNDARY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
