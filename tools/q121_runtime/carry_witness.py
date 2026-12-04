"""Export tiny actual native carry traces; never reconstruct financial results."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice,
    FinancialReplayRequest, run_financial_replay,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".maturin/q121-05/attempt-001/native-witness"
DAY = 86_400_000_000_000


def event(i, kind, payload, time, **kwargs):
    return CarryEvent(1000+i, kind, tuple(payload), time, time, 1, i, **kwargs)


def request(events, **changes):
    base = FinancialReplayRequest(
        (0,), (FinancialCurrency("0.00000001", principal_limit=100_000_000_000),), (), 120*DAY, 0,
        (FinancialPrice(1.0, 0, 0, maximum_age_ns=365*DAY),),
        opening_balances=((0, 0, (15_000_000_000, 0, 0, 10_000_000_000, 0, 0, 0)),),
        carry_bundle=CarryBundle(tuple(events)), retention="audit")
    return replace(base, **changes)


def main():
    import _quantbt_native
    OUT.mkdir(exist_ok=False)
    source = Path(_quantbt_native.__file__)
    extension = source if source.suffix == ".so" else next(source.parent.glob("*.so"))
    cases = {}
    for capitalize, expected in ((False, [10_000_000_000, 1_200_000_000]), (True, [11_274_292_487, 0])):
        events = [event(0, "borrow_terms", (0, 0, DAY, 0, 100_000_000_000, 0, 365*DAY), 0, rate="0.001")]
        events.extend(event(day, "accrue", (0, 0, int(capitalize)), day*DAY) for day in range(1, 121))
        cases[f"debt120_capitalize_{capitalize}"] = (request(events), expected)
    funding = [event(0, "funding_entitlement", (0, 0, -10), 10, reference="100"),
               event(1, "funding_payment", (1000,), 20, rate="0.001")]
    cases["actual_short3_requested10"] = (request(funding, as_of=20,
        currencies=(FinancialCurrency("0.000001"),),
        opening_balances=((0, 0, (1_000_000_000, 0, 0, 0, 0, 0, 0)),),
        instruments=(FinancialInstrument(0, "1"),), opening_positions=((0, 0, -3, 100.0, 0),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=DAY),)), None)
    transfer = [event(0, "transfer_request", (0, 1, 0, 3000), 1, fees=((0, 200, 1),)),
                event(1, "transfer_credit", (1000, 1500), 2), event(2, "transfer_return", (1000, 1000), 3)]
    cases["partial_transfer_retained_fee"] = (request(transfer, accounts=(0, 1), as_of=3,
        currencies=(FinancialCurrency("0.01"),),
        opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),)), None)
    redeem = [event(0, "redeem_request", (0, 1, 2, 1000, 100, 1000, 1), 1, rate="1.02"),
              event(1, "redeem_accept", (1000, 400), 2), event(2, "redeem_payment", (1000, 200), 3),
              event(3, "redeem_cancel", (1000,), 4)]
    cases["pending_redemption_not_spendable"] = (request(redeem, as_of=4,
        currencies=(FinancialCurrency("0.01"),)*3,
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 1, (1000, 0, 0, 0, 0, 0, 0))),
        fx=tuple(FinancialPrice(v, 0, 0, maximum_age_ns=1000) for v in (1.0, 51.0, 50.0))), None)
    manifest = {}
    for name, (req, expected) in cases.items():
        result = run_financial_replay(req)
        if expected is not None:
            assert result.balance_counts.tolist()[3:5] == expected
        record = {"schema": "quantbt.q12105.actual_trace.v1", "case": name,
            "classification": "PUBLIC_SYNTHETIC_ACTUAL_NATIVE_NOT_OBSERVED_VENUE",
            "quantum": [c.quantum for c in req.currencies], "nav": result.nav,
            "balance_keys_width2": result.balance_keys.tolist(), "balance_counts_width7": result.balance_counts.tolist(),
            "carry_trace_width9": result.carry_trace.tolist(), "liquidity_width10": result.carry_liquidity.tolist(),
            "lifecycle_status": result.lifecycle_status, "outstanding": result.carry_outstanding,
            "visited": result.carry_visited, "pending_events": result.carry_pending_events,
            "extension_sha256": hashlib.sha256(extension.read_bytes()).hexdigest()}
        path = OUT / f"{name}.json"
        with path.open("x") as stream:
            json.dump(record, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        manifest[name] = {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "nav": result.nav}
    with (OUT / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
