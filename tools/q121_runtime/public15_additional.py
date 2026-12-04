"""Registered supplemental diagnostics/APF/sparse costs, not old fast-path gates."""

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import runpy
import statistics
import sys
import time

from public15_worker import LANE, ROOT, assert_origins, canonical, isolate, tree_identity


def diagnostic_case():
    import numpy as np
    import pandas as pd
    from quantbt import AlphaDiagnostics, DiagnosticContext, DiagnosticObservation, QuantBTEndpoint
    from quantbt.diagnostics import AccessPolicy, AccessWitness

    index = pd.date_range("2024-01-01", periods=4096, freq="h", tz="UTC")
    x = np.arange(len(index))
    close = 100. + .002 * x + 3. * np.sin(x / 17.)
    market = pd.DataFrame(dict(open=close, high=close+1., low=close-1., close=close, volume=1000.), index=index)
    cutoff = int(index[-1].value) + 2
    context = DiagnosticContext("synthetic-fixed-grid", "4096-hourly-sinusoid", "20000-L1-fee0004",
        "pct_equity", (("quality", "raw_sharpe"), ("risk", "fraction")), "quality", "maximize",
        "fixed4x4_outcome_blind", outcome_blind_roster=True)
    ranges = dict(amplitude=[.2, .4, .6, .8], period=[5, 10, 20, 40])
    access = AccessPolicy("q12115-development", ("synthetic",), ("synthetic-bars",), cutoff, "diagnostic")
    owner = AlphaDiagnostics(ranges, context=context, access=access)
    witness = AccessWitness("synthetic-bars", "synthetic", int(index[0].value), cutoff-1, cutoff)
    rows, digest = [], hashlib.sha256()
    start = time.perf_counter_ns()
    for amplitude in ranges["amplitude"]:
        for period in ranges["period"]:
            endpoint = QuantBTEndpoint.pct_equity(initial_capital=20_000., leverage=1.,
                alloc_per_trade=.1*amplitude, fee_rate=.0004, use_funding=False, target_runtime="numba")
            result = endpoint.backtest(data=market, signal=pd.Series(np.sign(np.sin(x/period)), index=index), symbols=["X"])
            report = result.full_report(scope="full")
            for field in ("equity", "positions"):
                digest.update(np.ascontiguousarray(getattr(result, field), dtype=np.float64).tobytes())
            params = dict(amplitude=amplitude, period=period)
            rows.append(DiagnosticObservation.from_params(geometry=owner.geometry, params=params,
                metrics=dict(quality=report["sharpe"], risk=report["max_drawdown_pct"]/100.),
                evaluation_id=f"fixed-{len(rows)}", context_id=context.identity,
                witness=witness, source_ref=f"synthetic-account-{len(rows)}"))
    return lambda: owner.analyze(rows, bootstrap_resamples=16), dict(bars=4096, accounts=16,
        fixture_finance_sha256=digest.hexdigest(), fixture_preparation_ns=time.perf_counter_ns()-start,
        timing="cold diagnostics only; all16 original accounts prepared before timer; no optimizer")


def apf_case():
    import math
    from quantbt.diagnostics.apf import APFPlan, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics

    example = runpy.run_path(str(ROOT / "docs/upgrades/q121-13/folder_and_frames_examples.py"))
    base = example["example_bundle"]().record.data["manifest"]
    base.pop("table_digest", None)
    day, count = 86_400_000_000_000, 4096
    base["clock"].update(end_ns=(count-1)*day, watermark_ns=(count-1)*day,
                         available_at_ns=(count-1)*day, frequency_ns=day)
    base["economics"].update(flow_contract="ATTESTED_NONE", flow_attestation="c"*64)
    rows = [dict(time_ns=i*day, sequence=2, available_at_ns=i*day,
        equity=1000.+i*.01+5*math.sin(i/19), status="VALID", segment_id="one",
        active_exposure=1., event_refs=[]) for i in range(count)]
    bundle = EvidenceBundle.from_frames(base, economic_path=rows)
    source = InMemoryEvidenceSource((bundle,))
    plan = APFPlan((count-1)*day, "USD", "USD", "UTC_24x7", day,
                   allowed_roles=("retrospective",))
    return lambda: QuantBTDiagnostics(source).apf(runs=(bundle.manifest.key,), plan=plan), dict(
        rows=count, runs=1, timing="fresh source-validated return normalization; prepared immutable frame; no replay")


def sparse_case():
    sys.path.insert(0, str(ROOT))
    from quantbt.core.carry import CarryBundle
    from tests.families_q12112.funding_calendar import calendar_expiry, carry_round_trip
    from tests.families_q12112.support import DAY, run
    from tools.q121_runtime.family_evidence import packet

    def prices(values):
        return tuple(replace(p, maximum_age_ns=121*DAY) for p in values)
    def scaled(request, scale):
        def clock(value):
            return replace(value, economic_at=value.economic_at*scale,
                available_at=value.available_at*scale, received_at=value.received_at*scale)
        changes = {}
        if request.carry_bundle is not None:
            events = []
            for value in request.carry_bundle.events:
                value = clock(value)
                if value.kind == "funding_entitlement":
                    value = replace(value, payload=(*value.payload[:2], value.payload[2]*scale))
                elif value.kind in {"fx", "mark"}:
                    value = replace(value, payload=(value.payload[0], 121*DAY))
                elif value.kind == "borrow_terms":
                    p = value.payload
                    value = replace(value, payload=(*p[:2], p[2]*scale, *p[3:5], p[5]*scale, 121*DAY))
                events.append(value)
            changes["carry_bundle"] = CarryBundle(tuple(events))
        if request.product_bundle is not None:
            events = []
            for value in request.product_bundle.events:
                value = clock(value)
                if value.profile is not None:
                    fields = ("last_trade", "fixing_start", "fixing_end", "expires_at", "earliest_payment")
                    value = replace(value, profile=replace(value.profile,
                        **{name: getattr(value.profile, name)*scale for name in fields}))
                if value.kind == "fixing":
                    p = value.payload
                    value = replace(value, payload=(p[0], p[1]*scale, p[2]*scale, *p[3:]))
                events.append(value)
            changes["product_bundle"] = replace(request.product_bundle, events=tuple(events))
        order = request.order_bundle
        risk = order.initial_risk
        risk = replace(risk, frame=replace(risk.frame, fx=prices(risk.frame.fx), marks=prices(risk.frame.marks)),
            profiles=tuple(replace(p, maximum_age_ns=121*DAY) for p in risk.profiles))
        return replace(request, as_of=120*DAY, fx=prices(request.fx), marks=prices(request.marks),
            **changes, order_bundle=replace(order, initial_risk=risk,
                opportunities=tuple(clock(v) for v in order.opportunities),
                scheduled_commands=tuple(clock(v) for v in order.scheduled_commands)))
    cases = (
        ("funding", "funding", scaled(carry_round_trip(retention="audit"), DAY), 992.),
        ("financed", "spot_perp_cash_carry", scaled(carry_round_trip(financed=True, retention="audit"), DAY), 988.),
        ("expiry_roll", "calendar_spread", scaled(calendar_expiry(roll=True, as_of=44, retention="audit"), 2*DAY), 1007.),
    )
    def execute():
        results = {}
        for name, family, request, expected_nav in cases:
            result = run(request, family=family)
            if result.nav != expected_nav or result.native.order_execution.original_fill_count != 4:
                raise AssertionError(f"sparse-clock oracle or actual fill count diverged: {name}")
            results[name] = packet(result)
        return results
    return execute, dict(horizon_days=120, requests_per_sample=3, retention="audit",
        expected_nav_by_independent_scope={name: nav for name, _, _, nav in cases}, expected_fills_each=4,
        timing="three independent public family packets, each native through terminal output; not a combined account")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("B0", "B1", "B2"), required=True)
    parser.add_argument("--case", choices=("diagnostics", "apf", "sparse"), required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    identity = isolate(args.source, LANE / "scratch" /
                       ("native-import-v2" if args.source == "B2" else "native-import"))
    call, contract = {"diagnostics": diagnostic_case, "apf": apf_case, "sparse": sparse_case}[args.case]()
    rows, witnesses = [], []
    for i in range(1 if args.smoke else 23):
        start = time.perf_counter_ns()
        value = call()
        elapsed = time.perf_counter_ns()-start
        text = value.to_json() if hasattr(value, "to_json") else json.dumps(canonical(value), sort_keys=True, allow_nan=False)
        witnesses.append(hashlib.sha256(text.encode()).hexdigest())
        if args.smoke or i >= 3:
            rows.append(elapsed)
    if len(set(witnesses)) != 1:
        raise AssertionError("repeated supplementary requests changed canonical output")
    assert_origins(Path(identity["core_root"]), Path(identity["native_root"]))
    for name in ("core", "native"):
        if tree_identity(identity[name+"_root"]) != identity[name+"_tree_sha256"]:
            raise ValueError("supplementary source/native changed")
    output = dict(schema="quantbt.q12115.additional_cost.v1", identity=identity,
        case=args.case, contract=contract, raw_ns=rows, p50_ns=statistics.median(rows), p95_ns=sorted(rows)[-1],
        sample_hashes=witnesses, warmups=0 if args.smoke else 3, observed_samples=len(rows),
        status="ADMISSION_ONLY" if args.smoke else "DESCRIPTIVE_UNPAIRED_COST_NOT_FAST_PATH_GATE",
        p95_scope="descriptive sample maximum; no paired-ratio CI or superiority claim")
    suffix = "-smoke" if args.smoke else ""
    with (LANE / f"additional-{args.case}-{args.source}{suffix}.json").open("x") as stream:
        json.dump(output, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(output, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
