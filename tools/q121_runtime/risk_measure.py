"""Bounded public risk request cost and strict-JSON traces, never a market study."""
import hashlib
import json
from pathlib import Path
import resource
import statistics
import time

import _quantbt_native as native
from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest, RiskScenario

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-07/attempt-001"


def price(value):
    return FinancialPrice(value, 10, 10, maximum_age_ns=100)


def fixture(retention, move=0):
    fx = (price(1), price(100 + move))
    marks = (price(100 + move), price(100))
    risk_frame = RiskFrame(10, 0, fx, marks)
    profile = RiskProfile(0, 7001, 1, 0, 0, 100, "scenario",
        tuple(CollateralSchedule(c, (CollateralTier(None, 1),)) for c in (0, 1)), MarginParameters(1, .8))
    scenarios = tuple(RiskScenario(i, RiskFrame(10, 0, (price(1), price(a)), (price(a), price(b))), (1, 1))
                      for i, (a, b) in enumerate(((80, 80), (80, 105))))
    return FinancialReplayRequest((0,), (FinancialCurrency("0.01"), FinancialCurrency("0.01", principal_limit=1000)), (),
        10, 0, fx, instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1")),
        opening_balances=((0, 0, (2000000, 0, 0, 0, 0, 0, 0)), (0, 1, (200, 0, 0, 100, 0, 0, 0))),
        opening_positions=((0, 0, 2, 100, 0), (0, 1, -2, 100, 0)), marks=marks, retention=retention,
        risk_request=RiskRequest(risk_frame, (profile,), scenarios))


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    measurements, traces = [], {}
    for mode in ("stable", "churn"):
        parity = []
        for retention in ("score", "compact", "audit"):
            endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level=retention)
            requests = [fixture(retention, i % 3 if mode == "churn" else 0) for i in range(23)]
            samples = []
            for i, request in enumerate(requests):
                started = time.perf_counter_ns()
                result = endpoint.simulate(financial_request=request)
                elapsed = (time.perf_counter_ns() - started) / 1e6
                if i >= 3:
                    samples.append(elapsed)
            report_started = time.perf_counter_ns()
            report = result.summary()
            report_ms = (time.perf_counter_ns() - report_started) / 1e6
            strict = json.loads(json.dumps(report, allow_nan=False))
            assert strict == report and strict["risk"]["execution_integration_pending"]
            assert strict["risk"]["actual"]["units"][0]["maintenance_margin"] is not None
            parity.append(report["risk"])
            traces[f"{mode}_{retention}"] = report
            ordered = sorted(samples)
            measurements.append({"case": mode, "retention": retention, "repetitions": 20, "warmups": 3,
                "p50_ms": statistics.median(samples), "p95_ms": ordered[18], "report_once_ms": report_ms,
                "samples_ms": samples})
        assert parity[0] == parity[1] == parity[2]
    extension = Path(native.__file__)
    if extension.suffix != ".so":
        extension = next(extension.parent.glob("*.so"))
    save(LANE / "risk-cost-values.json", {"schema": "quantbt.q12107.cost.v1", "measurements": measurements,
        "scope": "fresh public snapshot run/lowering/native/adaptation, imports excluded; report separately; stable is not a persistent cache benchmark",
        "extension_sha256": hashlib.sha256(extension.read_bytes()).hexdigest(),
        "process_high_water_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "financial_policy_or_retention_changed": False, "wfo_or_old_new_speedup_claim": False})
    save(LANE / "risk-traces-values.json", traces)
    print(json.dumps({"status": "PASS", "cases": len(measurements), "traces": len(traces)}, sort_keys=True))


if __name__ == "__main__":
    main()
