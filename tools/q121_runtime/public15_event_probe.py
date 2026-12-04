"""First-divergence capture for the inherited batched lifecycle fixture."""

import argparse
import json

from public15_cases import factories
from public15_worker import LANE, canonical, isolate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("B0", "B1", "B2"), required=True)
    parser.add_argument("--name", default="original")
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        parser.error("immutable probe name must be alphanumeric/hyphen")
    identity = isolate(args.source, LANE / "scratch" /
                       ("native-import-v2" if args.source == "B2" else "native-import"))
    import numpy as np
    import pandas as pd
    import quantbt

    namespace = dict(np=np, pd=pd)
    for name in ("AccountConfig", "ExecutionConfig", "NativeEventBackend", "NativeEventConfig",
                 "OrderAction", "OrderCommand", "OrderSide", "OrderType", "RustBatchedRunner", "TimeInForce"):
        namespace[name] = getattr(quantbt, name)
    provenance = factories("tests/native_event/test_rust_batched_full_tape.py", ("_bars", "_fixture"), namespace)
    backend, frame, market, commands, compiled, runner = namespace["_fixture"]()
    native = runner.run_tape_audit(compiled)
    results = {}
    for level in ("minimal", "audit"):
        value = backend.run_order_commands(datetime_index=frame.index, commands=commands,
            closes={"BTC": frame.close}, highs={"BTC": frame.high}, lows={"BTC": frame.low}, symbols=["BTC"],
            market_arrays=market, compiled_commands=compiled, contract_size=1., leverage=5.,
            fee_rate=.0002, report_level=level)
        np.testing.assert_allclose(native.equity, value.equity, rtol=0., atol=1e-12)
        results[level] = dict(engine=value.metadata.get("engine"),
            counters=value.metadata.get("lifecycle_counters"), events=value.metadata.get("order_events"))
    output = canonical(dict(identity=identity, provenance=provenance, results=results,
        native=dict(event_count=native.event_count, rejected_count=native.rejected_count,
            events={name: getattr(native, name) for name in
                ("event_bar", "event_kind", "event_status", "event_order_id", "event_target_id")})))
    suffix = "" if args.name == "original" else f"-{args.name}"
    with (LANE / f"event-probe-{args.source}{suffix}.json").open("x") as stream:
        json.dump(output, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(output, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
