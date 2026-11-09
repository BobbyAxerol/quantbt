"""Cold long-campaign identity, accounting, support and descriptive JSON report."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import resource
import time

from quantbt.contracts._shared import canonical_json
from . import campaign164_metrics as metrics
from . import campaign164_store as store
from . import family164_oracle as linear
from .campaign164_calendar import SourceIndex, calendar
from .campaign164_combined_oracle import audit as audit_loan
from .campaign164_facts import START, STOP, prepare
from .campaign164_packet import read_packet, read_entry, read_policy
from .campaign164_request import make_long_request
from .pilot164_readback import compare
from .pilot164_request import family_spec

ROOT = Path(__file__).resolve().parents[2]
QUEUE = ROOT/".maturin/q121-16-4/attempt-001/long-campaign"
ADMISSION = ROOT/"docs/upgrades/q121-16-4/long_campaign_admission.json"
RECIPES = ("funding", "basis", "financed_carry")
CASES = tuple(f"{r}-{f}-{rate}" for r in RECIPES
              for f, rate in (("family", "00004"), ("generic", "00004"), ("family", "00008")))
MID = 1672531200000000000


def _bytes(path):
    return store.read_file(path.parent, path.name, store.MAX_DECODED)


def _digest(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def _read(path, pins):
    raw = _bytes(path)
    name = str(path.relative_to(ROOT))
    digest = hashlib.sha256(raw).hexdigest()
    if name in pins and pins[name] != digest:
        raise AssertionError("cold input changed: "+name)
    pins[name] = digest
    return store.json_object(raw)


def _guard(folder, pins):
    entry = _read(folder/"entry.json", pins)
    receipt = _read(folder/"receipt.json", pins)
    if receipt["status"] != "PASS" or not receipt["source_unchanged"] or receipt["exit_code"] != 0:
        raise ValueError("parent guard not PASS")
    source = ROOT/entry["source_manifest"]
    manifest = _read(source, pins)
    if _digest(source) != entry["source_sha256"]:
        raise AssertionError("guard source manifest identity differs")
    for name, digest in manifest.items():
        if _digest(ROOT/name) != digest:
            raise AssertionError("guarded source changed: "+name)
        pins[name] = digest
    log = folder/"command.log"
    if _digest(log) != receipt["log_sha256"]:
        raise AssertionError("guard log changed")
    pins[str(log.relative_to(ROOT))] = receipt["log_sha256"]
    return entry


def _gates(pins):
    grant = _read(ADMISSION, pins)
    if grant["status"] != "OWNER_APPROVED_CONDITIONAL_ON_PREFLIGHT" or grant["cases"] != list(CASES):
        raise ValueError("exact nine-case long admission required")
    seal = _read(QUEUE/"admission.json", pins)
    gate = _read(ROOT/seal["receipt"], pins)
    if (seal["status"] != "PASS_LONG_SOURCE_OUTPUT_ACCOUNTING_PREFLIGHT"
            or gate["status"] != seal["status"] or _digest(ROOT/seal["receipt"]) != seal["receipt_sha256"]
            or seal["admission_sha256"] != _digest(ADMISSION)
            or gate["admission_sha256"] != seal["admission_sha256"]):
        raise ValueError("source/output/accounting gate missing or changed")
    _guard(ROOT/gate["unit_command"], pins)
    finance = []
    for path in sorted((QUEUE/"commands").glob("*/entry.json")):
        entry = store.json_object(_bytes(path))
        if entry["role"] in ("finance", "preflight"):
            guarded = _guard(path.parent, pins)
            if guarded["admission_sha256"] != seal["admission_sha256"]:
                raise AssertionError("parent used different admission")
            if entry["role"] == "finance":
                finance.append(path.parent)
    if len(finance) != 1:
        raise ValueError("exactly one completed finance parent required")
    complete = _read(QUEUE/"finance-complete.json", pins)
    if (complete["status"] != "NINE_FINANCIAL_RUNS_ACCOUNTING_PASS_READBACK_PENDING"
            or complete["sessions"] != 9):
        raise ValueError("nine completed accounting runs required")
    ledger = sorted((QUEUE/"native-session-intents").iterdir())
    if [p.name for p in ledger] != [f"{i:02}.json" for i in range(1, 10)]:
        raise ValueError("exact ordered nine-intent ledger required")
    if {p.name for p in (QUEUE/"finance").iterdir()} != set(CASES):
        raise ValueError("unexpected or missing financial case")
    return grant, gate, ledger


def _case(path, key, facts, request, gate, grant, pins, ordinal):
    intent = _read(path, pins)
    folder = QUEUE/"finance"/key
    if intent["key"] != key or intent["output"] != str(folder.relative_to(ROOT)):
        raise AssertionError("native intent order/output differs")
    inputs = _read(folder/"input.json", pins)
    receipt = _read(folder/"receipt.json", pins)
    manifest = _read(folder/"packet-manifest.json", pins)
    if (receipt["status"] != "PASS_LONG_ACCOUNTING" or receipt["error"] is not None
            or receipt["new_native_sessions"] != 1 or receipt["cumulative_long_sessions"] != ordinal
            or receipt["old_pilot_or_controls_repeated"] != 0):
        raise ValueError("long accounting receipt not complete")
    if manifest["store"] != str(QUEUE/"blobs"):
        raise ValueError("original campaign blob store required")
    for ref in manifest["blobs"].values():
        blob = QUEUE/"blobs"/(ref["encoded_sha256"]+".blob")
        pins[str(blob.relative_to(ROOT))] = ref["encoded_sha256"]
    entry, policy = read_entry(folder), read_policy(folder)
    recipe, facade, fee_key = key.split("-")
    fee = "0.0004" if fee_key == "00004" else "0.0008"
    encoded = canonical_json(request)
    identity = hashlib.sha256(encoded.encode()).hexdigest()
    family = {"funding": "funding", "basis": "basis", "financed_carry": "spot_perp_cash_carry"}[recipe]
    expected = dict(key=key, recipe=recipe, facade=facade, fee=fee, facts_identity=facts.source_identity,
        family_digest=family_spec(request, family).fingerprint, native_wheel_sha256=grant["native_wheel_sha256"])
    if (entry != dict(expected, request=encoded) or inputs != dict(expected,
            request_ref=manifest["blobs"]["request"], request_sha256=identity)
            or intent["request_sha256"] != identity
            or gate["requests"][recipe+"-"+fee]["request_sha256"] != identity):
        raise AssertionError("canonical original request/source/family identity differs")
    result = read_packet(folder)
    audit = audit_loan(result, request, fee_rate=fee) if recipe == "financed_carry" else linear.audit(result, request, fee_rate=fee)
    if audit != _read(folder/"oracle.json", pins):
        raise AssertionError("original packet cold accounting oracle differs")
    return result, policy, audit, receipt


def run(output):
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise ValueError("fresh cold JSON output required")
    started, pins = time.monotonic(), {}
    grant, gate, ledger = _gates(pins)
    facts, market = prepare(ROOT)
    index, slots = SourceIndex(facts), calendar()
    if (facts.source_identity != gate["facts_identity"] or market.identity != gate["market_identity"]
            or [asdict(s) for s in slots] != gate["weekly_slots"] or len(slots) != 103):
        raise AssertionError("original source/calendar differs from gate")
    cache, baselines, rows, comparisons = {}, {}, [], []
    for ordinal, (key, path) in enumerate(zip(CASES, ledger, strict=True), 1):
        recipe, facade, rate = key.split("-")
        fee = "0.0004" if rate == "00004" else "0.0008"
        pair = recipe, fee
        if pair not in cache:
            cache[pair] = make_long_request(facts, recipe, fee=fee, index=index, slots=slots)
        request = cache[pair]
        result, policy, audit, receipt = _case(path, key, facts, request, gate, grant, pins, ordinal)
        fills = linear._fills(result.native, linear._rational(fee))
        boundaries = [e.economic_at for e in request.carry_bundle.events if e.kind == "funding_entitlement"]
        points = metrics.economics(result, request, fills, audit)
        scopes = {label: metrics.scope_report(points, fills, slots, boundaries, a, b, key)
                  for label, a, b in (("whole", START, STOP), ("2022", START, MID), ("2023", MID, STOP))}
        if facade == "generic":
            base = baselines[recipe]
            compare(base[0], result, full=True)
            if base[1] != policy:
                raise AssertionError("family/generic full received policy differs")
            comparisons.append(dict(kind="EXACT_FAMILY_GENERIC_BUFFERS_AND_POLICY", a=recipe+"-family-00004", b=key))
        elif rate == "00004":
            baselines[recipe] = result, policy, fills, audit
        else:
            base = baselines.pop(recipe)
            comparisons.append(dict(kind="DOUBLE_RATE_CONTROL", a=recipe+"-family-00004", b=key,
                **metrics.fee_control(base[2], fills, base[3], audit)))
        rows.append(dict(key=key, reconciliation=audit, finance_receipt=receipt, scopes=scopes, daily=points))
    if any(_digest(ROOT/n) != digest for n, digest in pins.items()):
        raise AssertionError("cold input custody changed")
    record = dict(status="PASS_LONG_CAMPAIGN_READBACK", cases=rows, comparisons=comparisons,
        facts_identity=facts.source_identity, market_identity=market.identity, weekly_slots=[asdict(s) for s in slots],
        support_status="MET" if all(v["status"] == "MET" for r in rows
            for v in r["scopes"]["whole"]["activity"]["support"].values()) else "INSUFFICIENT",
        pnl_acceptance_gate=False, new_native_sessions=0, native_sessions_reused=9, network_requests=0,
        optimizer_attempts=0, build_commands=0, cold_seconds=time.monotonic()-started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, pins=pins,
        units=dict(currency_quantum="1e-8", quantity_lot="1e-4 ETH", quote_currency="USDT"),
        limitations=["Continuous original account, not stitched weekly diagnostics or invented trade statistics.",
            "Calendar splits are descriptive, not learned market regimes or adaptive profitability evidence.",
            "Accounting PASS is separate from actual support and profitability; no positive-PnL gate."])
    store.write_file(output.parent, output.name, store.json_bytes(record))
    print(json.dumps(dict(status=record["status"], support_status=record["support_status"], output=str(output))))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()
