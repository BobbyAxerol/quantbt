"""Cold pending-dust diagnosis from retained facts; never native execution."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from . import qualify as q, stage3164_native_guard as guard
from .owner import runtime_owner
from .stage3164_dust_reference import QuoteBuy, literal_control


def run(output):
    started = time.monotonic()
    guard.configure()
    if output != guard.LANE / "readback-dust-design-01/receipt.json":
        raise ValueError("registered create-only dust design output required")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS",
                 "RAYON_NUM_THREADS", "ARROW_NUM_THREADS"):
        if os.environ.get(name) != "1":
            raise ValueError("one numeric thread required: " + name)
    with runtime_owner(q.ROOT / ".maturin/q121-runtime-owner.lock",
            phase="q121-16-4-dust-design", command=[__file__]):
        prior = sum(r["wall_seconds"] for _, _, r in guard.shared.history()) + guard.inherited_seconds()
        baseline = guard.shared.read_json(guard.LANE / "metadata-03/receipt.json")
        output.parent.mkdir(exist_ok=False)
        try:
            from . import stage3164_native_prepare as preparation
            preparation.configure_boundary()
            boundary = preparation.pure.PureBoundary()
            boundary.install()
            from .campaign164_packet import read_entry
            from .stage3164_native_packet import read_packet

            admission = q.ROOT / "docs/upgrades/q121-16-4/STAGE3_DUST_DESIGN_ADMISSION.md"
            initial = guard.shared.resources(guard.shared.read_json(guard.ADMISSION))
            assert not guard.TARGET.exists() and initial["scratch_bytes"] <= 32 * 1024**2
            source = guard.source_pins()
            custody = guard.financial_custody()
            roots = (guard.LANE / "portfolio-base-family", guard.LANE / "commands/shared-base-family",
                     guard.LANE / "native-session-intents", guard.LANE / "blobs")
            pins = {str(p.relative_to(q.ROOT)): q.digest(guard.shared.safe_path(p))
                    for root in roots for p in sorted(root.rglob("*")) if p.is_file()}
            pins[str(admission.relative_to(q.ROOT))] = q.digest(admission)
            ledger = sorted((guard.LANE / "native-session-intents").iterdir())
            assert [p.name for p in ledger] == [f"{i:02}.json" for i in range(1, 6)]
            folder = roots[0]
            entry = read_entry(folder)
            assert sha256(entry["request"].encode()).hexdigest() == entry["request_sha256"]
            request = json.loads(entry["request"])
            original = read_packet(folder)
            order = original.native.order_execution
            import numpy as np
            ids = np.asarray(order.report_ids).reshape(-1, 6)
            codes = np.asarray(order.report_codes).reshape(-1, 2)
            quantities = np.asarray(order.report_quantities).reshape(-1, 5)
            times = np.asarray(order.report_times).reshape(-1, 3)
            reasons = guard.shared.read_json(folder / "report-text.json")["report_reasons"]
            matches = np.flatnonzero((ids[:, 2] == 201) & (codes[:, 0] == 3))
            rejected = np.flatnonzero((ids[:, 2] == 202) & (codes[:, 0] == 7))
            assert len(matches) == len(rejected) == 1
            fill, rejection = int(matches[0]), int(rejected[0])
            assert np.asarray(order.report_ids_valid).reshape(-1, 6)[fill, :5].all()
            assert np.asarray(order.report_ids_valid).reshape(-1, 6)[rejection, [0, 2]].all()
            assert np.asarray(order.report_codes_valid).reshape(-1, 2)[[fill, rejection], 0].all()
            assert np.asarray(order.report_quantities_valid).reshape(-1, 5)[fill].all()
            assert order.report_fill_price_valid[fill]
            assert fill < rejection and times[fill, 1] <= times[rejection, 1]
            assert reasons[rejection] == "pending order risk completion is untradable dust"
            binding = request["order_bundle"]["instruments"][0]
            assert binding["kind"] == "spot" and binding["symbol"] == 0
            assert binding["maker_fees"] == binding["taker_fees"] and len(binding["taker_fees"]) == 1
            fee = binding["taker_fees"][0]
            assert fee["basis"] == "quote_notional" and fee["currency"] == binding["quote"]
            assert fee["minimum_count"] == 0 and request["currencies"][0]["rounding"] == "half_even"
            terms = QuoteBuy(quantity_quantum=binding["quantity_quantum"],
                price_quantum=binding["price_quantum"], quote_quantum=request["currencies"][0]["quantum"],
                fee_rate=fee["rate"], maximum_lots=binding["maximum_lots"])
            price = int(order.report_fill_price_ticks[fill])
            lots = int(order.report_fill_delta_lots[fill])
            paid = terms.amounts(lots, price)
            report_id = int(ids[fill, 0])
            fees = [int(c) for i, c in zip(order.report_fee_report_ids, order.report_fee_counts, strict=True)
                    if int(i) == report_id]
            assert fees == [paid["fee_count"]]
            assert int(quantities[fill, 1]) == paid["consumed_count"]
            remaining = int(quantities[fill, 0]) - paid["consumed_count"]
            assert int(quantities[fill, 2]) == remaining
            control = literal_control()
            assert (lots, price, remaining) == (control["actual_fill_lots"], 380703, control["remaining_count"])
            assert paid == control["actual_fill"] and terms.affordable(remaining, binding["upper_price_ticks"]) == 0
            assert terms.affordable(remaining, 100000) == 1
            assert terms.amounts(1, binding["upper_price_ticks"])["consumed_count"] == 47_872_541
            assert all(q.digest(q.ROOT / name) == digest for name, digest in pins.items())
            assert source == guard.source_pins() and custody == guard.financial_custody()
            boundary.inspect_loaded(sys.modules)
            assert boundary.report()["status"] == "PASS_PURE_BOUNDARY"
            terminal = guard.shared.resources(guard.shared.read_json(guard.ADMISSION))
            elapsed = time.monotonic() - started
            charge = elapsed + 5.0
            assert prior + charge <= 1200 and prior + charge - baseline["aggregate_wall_seconds"] <= 300
            assert terminal["scratch_bytes"] <= 32 * 1024**2
            assert terminal["retained_bytes"] - baseline["resources"]["retained_bytes"] <= 4 * 1024**2
            q.save(output.with_name("source-pins.json"), source)
            q.save(output.with_name("protected-pins.json"), pins)
            result = dict(status="PASS_INDEPENDENT_DUST_DIAGNOSIS_NOT_NATIVE_QUALIFICATION",
                control=control, original_packet_identity=dict(request_sha256=entry["request_sha256"],
                    fill_report_id=report_id, rejected_report_id=int(ids[rejection, 0]),
                    rejection_reason=reasons[rejection], original_request_unchanged=True),
                pure_boundary=boundary.report(), new_native_sessions=0, native_imports=0,
                native_restorations=0, builds=0, network_requests=0, optimizer_attempts=0,
                unchanged_native_intents=5, source_unchanged=True, financial_custody_unchanged=True,
                source_pins_sha256=q.digest(output.with_name("source-pins.json")),
                protected_pins_sha256=q.digest(output.with_name("protected-pins.json")),
                measured_wall_seconds=elapsed, conservative_admission_charge_seconds=5,
                seconds=charge, aggregate_wall_seconds=prior + charge,
                initial_resources=initial, terminal_resources=terminal,
                production_fix="NOT_IMPLEMENTED", native_parity="NOT_RUN", shared_pilot_gate="STILL_BLOCKED")
        except BaseException as error:
            q.save(output, dict(status="FAIL_RETAINED", error=type(error).__name__ + ":" + str(error),
                seconds=time.monotonic() - started + 5.0, new_native_sessions=0, builds=0, network_requests=0))
            raise
        q.save(output, result)
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
