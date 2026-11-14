"""Analyze retained packets only; account/native execution is forbidden."""
from collections import Counter
import gc
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from . import qualify as q
from . import joint166_economics_lane as lane


def read(path):
    return json.loads(path.read_bytes())


def source_payments(root):
    from .joint166_inputs import make_case
    from .joint166_pilot_prepare import restored
    facts, _ = restored(SimpleNamespace(root=root, lane=lane.BASE/"joint-pilot-runtime-01"))
    from .joint166_apf_inputs import OPENING, CLOSING
    def forbidden(*args, **kwargs):
        raise ValueError("TA generation is not needed for funding source identities")
    joint = make_case(facts, "P0", opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=forbidden)
    from .joint166_long_contract import match_request, evidence
    match_request(joint.request, "P0", evidence(root))
    return {e.event_id for e in joint.request.financial.carry_bundle.events
            if e.kind in ("funding_payment", "funding_correction")}


def account(context, name, payments):
    import numpy as np
    from quantbt.backends.financial_observations import FinancialObservationHistory
    from .joint166_archive_v2 import read_output
    from .joint166_long_contract import complete_capture, HASHES
    from .joint166_footprint import event_drawdown, grid_footprint
    from .joint166_apf_inputs import daily_rows, OPENING, SPLIT, CLOSING
    from .joint166_accounting import _fills
    root = lane.BASE/("joint-long-runtime-01" if name in {"P0", "Pcash5"} else "joint-long-runtime-02")/"cases"/name
    row, capture, daily = (read(root/n) for n in ("result.json", "capture.json", "daily-nav.json"))
    expected = dict(HASHES)
    amended = read(lane.BASE/"joint-long-source-03/successor-inputs.json")
    expected.update({n:r["request_identity"]["sha256"] for n, r in amended["cases"].items()})
    if (row["status"] != "PASS_ACTUAL_LONG_ACCOUNT_AND_COLD_ACCOUNTING" or row["daily_valid_count"] != 730
            or row["binding"] != capture["binding"] or row["manifest_sha256"] != capture["manifest_sha256"]
            or row["binding"]["case_id"] != name or row["binding"]["request_sha256"] != expected[name]):
        raise ValueError("complete accepted account/capture/identity required")
    packet = read_output(root/"packet", manifest_sha256=capture["manifest_sha256"])
    complete_capture(packet, capture["binding"])
    history = FinancialObservationHistory.from_native(packet.result.native.observation_history)
    b = history.buffers
    indices = np.flatnonzero(b["kinds"] == 4)
    if (not history.complete or len(indices) != 730 or b["flow_counts"].any()
            or daily["opening_nav"] != float(b["nav"][0]) or not b["valid"][0]
            or any(period["period_end"] != int(b["clocks"][i, 0])
                or period["valid"] != bool(b["valid"][i])
                or period["nav"] != (float(b["nav"][i]) if b["valid"][i] else None)
                for i, period in zip(indices, daily["periods"], strict=True))):
        raise ValueError("saved daily facts differ from the immutable native grid")
    daily_rows(daily)
    footprint = grid_footprint(history)
    native = packet.result.native
    fills = _fills(native)
    counts, fees = Counter(), Counter()
    for fill in fills:
        counts[str(fill["symbol"])] += 1
        fees[str(fill["currency"])] += fill["fee"]
    trace = np.asarray(native.carry_trace).reshape(-1, 9)
    paid = [r for r in trace if int(r[0]) % (1 << 64) in payments]
    if len(paid) != len(payments) or any(int(r[4]) != 0 or int(r[8]) != 0 for r in paid):
        raise ValueError("full independently identified USDT funding payment trace required")
    def first(group, field):
        lo, hi = map(int, b[group+"_offsets"][:2])
        return b[field][lo:hi].tolist()
    opening = dict(accounts=first("account", "account_ids"), wallet_keys=first("wallet", "wallet_keys"),
        wallet_counts=first("wallet", "wallet_counts"), position_keys=first("position", "position_keys"),
        position_lots=first("position", "position_lots"), position_basis=first("position", "position_basis"),
        reporting_currency="USDT")
    stats = dict(native_status=native.status, lifecycle_complete=row["lifecycle_complete"],
        orders=row["order_count"], original_fills=len(fills), fills_by_symbol=dict(counts),
        fee_counts_by_currency=dict(fees), fee_currency_quantum="0.00000001",
        currency_names={"0":"USDT", "1":"ETH", "2":"USD"},
        funding=dict(currency="USDT", quantum="0.00000001", payments=len(paid),
            net_count=sum(int(r[6]) for r in paid),
            received_count=sum(max(0, int(r[6])) for r in paid),
            paid_count=-sum(min(0, int(r[6])) for r in paid)),
        grid_footprint=footprint,
        event_drawdown={label:event_drawdown(history, start, end) for label, start, end in
                        (("whole", OPENING, CLOSING), ("2022", OPENING, SPLIT), ("2023", SPLIT, CLOSING))},
        attribution="FEES_RETAIN_NATIVE_CURRENCY_NO_TERMINAL_FX_CONVERSION_OR_FAKE_ADDITIVE_DD",
        known_missing="COMPLETE_CLOSED_CAMPAIGN_ATTRIBUTION_NOT_DERIVED_FROM_FILL_COUNT")
    binding = dict(capture["binding"], artifact_ref=str(root.relative_to(context.root)/"packet/manifest.json"))
    proof = dict(result_sha256=q.digest(root/"result.json"), daily_sha256=q.digest(root/"daily-nav.json"),
        capture_sha256=q.digest(root/"capture.json"), financial_manifest_sha256=capture["manifest_sha256"],
        opening_state_digest=__import__("hashlib").sha256(json.dumps(opening, sort_keys=True).encode()).hexdigest())
    print("COLD_ACCOUNT_ADMITTED "+name, flush=True)
    return daily, stats, binding, proof


def analysis(context):
    from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
    from quantbt.diagnostics.apf.service import QuantBTDiagnostics
    from quantbt.mode5.diagnostics.identity import digest
    from . import joint166_apf_inputs as schema
    from .joint166_documents import read_document, write_document
    known = lane.verify(context)["known_at_ns"]
    payments = source_payments(context.root)
    bundles, bindings, inventory, footprints = [], {}, {}, {}
    code = digest({n:q.digest(context.root/n) for n in (
        "tools/q121_runtime/apf166_coordinator.py", "tools/q121_runtime/joint166_request.py",
        "tools/q121_runtime/joint166_ta_bound.py", "examples/_q121_carry_policy.py")})
    common = dict(coordinator=code, market=digest({n:q.digest(lane.BASE/n) for n in (
        "joint-pilot-runtime-01/inputs/prepared.json", "packet-b-fx-f1-01/reference-pack.json",
        "packet-b-native-schedules-02/schedules.json")}))
    for name in schema.CASES:
        daily, stats, binding, proof = account(context, name, payments)
        inventory[name], footprints[name], bindings[name] = proof, stats, binding
        bundles.append(schema.bundle(name, daily, known_at=known, code_digest=code,
            parameter_digest=binding["request_sha256"], flow_attestation=digest(proof),
            receipt_digest=proof["result_sha256"]))
        gc.collect()
    if len({v["opening_state_digest"] for v in inventory.values()}) != 1:
        raise ValueError("actual common opening evidence differs")
    common["opening"] = inventory["P0"]["opening_state_digest"]
    options = schema.comparison_options(tuple(bundles), known_at=known, bindings=bindings, common=common)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(tuple(bundles)))
    result = service.compare_joint_replays(**options)
    binding = dict(source_seal_sha256=q.digest(context.lane/"seal.json"), canonical_result_id=result.identity)
    out = context.lane/"analysis"
    data = result.record.data
    documents = {}
    def keep(name, value):
        doc = write_document(out/name, value, binding=binding)
        if read_document(out/name, manifest_sha256=doc["manifest_sha256"], binding=binding) != value:
            raise ValueError("whole derived document readback mismatch")
        documents[name] = doc
    keep("canonical", data)
    keep("footprints", footprints)
    calendar = schema.calendar_metrics(result)
    keep("calendar", calendar)
    from .joint166_dependence_view import dependence_view
    dependence = dependence_view(result, footprints, options["recipe"])
    keep("dependence", dependence)
    q.save(out/"inputs.json", dict(inventory=inventory, common=common, bindings=bindings,
        manifest_keys=[b.manifest.record.data["key"] for b in bundles], financial_invocations=0))
    q.save(out/"documents.json", dict(binding=binding, documents=documents, service_work=service.work))
    (out/"canonical.md").write_text(result.markdown(), encoding="utf-8")
    if data["joint_replay"]["status"] != "SUPPLIED_JOINT_PATH_COMPARISON" or service.work["financial_replays"]:
        raise ValueError("complete supplied-account comparison required; no financial execution")
    value = dict(status="PASS_COLD_CANONICAL_COMPARISON_NOT_ECONOMIC_PROMOTION",
        result_identity=result.identity, financial_invocations=0, unique_accounts=5,
        evaluation_intervals=365, documents=documents, service_work=service.work,
        contrasts=data["joint_replay"]["contrasts"])
    q.save(context.lane/"result.json", value)
    return value


if __name__ == "__main__":
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(lane.ROOT)
    boundary = NoNative(); sys.meta_path.insert(0, boundary); sys.addaudithook(no_runtime_io)
    context = lane.Context(); lane.verify(context)
    if sys.argv[1] == "pure":
        from .packet_native.worker import pure
        raise SystemExit(pure(context))
    if sys.argv[1] != "analysis":
        raise ValueError("registered cold-only worker command required")
    value = analysis(context)
    if boundary.denied or IO_DENIALS:
        raise ValueError("cold analysis boundary denied runtime I/O")
    print(json.dumps(value, sort_keys=True), flush=True)
