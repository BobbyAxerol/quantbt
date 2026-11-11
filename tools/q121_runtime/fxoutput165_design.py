"""Plain-metadata design reconciliation, never financial/runtime qualification."""
import ast
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/upgrades/q121-16-5"
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
PRIOR = PHASE / "preparation-successor-05"
LANE = PHASE / "fx-output-design-01"
SOURCES = (
    "src/quantbt/core/financial_transport.py", "src/quantbt/core/financial_replay.py",
    "src/quantbt/core/carry.py", "src/quantbt/core/financial_observations.py",
    "src/quantbt/core/order_risk_observations.py", "src/quantbt/contracts/compatibility.py",
    "rust/native_event/src/carry_request.rs", "rust/native_event/src/financial_output.rs",
    "rust/native_event/src/order_output/liquidity.rs",
    "rust/crates/quantbt-engine/src/account/carry/income.rs",
    "rust/crates/quantbt-engine/src/account/carry/runtime.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/valuation.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/operations.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/fees.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs",
    "rust/crates/quantbt-engine/src/account/carry/observations.rs",
    "rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs",
    "rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs",
    "tools/q121_runtime/limited165/adapter.py", "tools/q121_runtime/limited165/request.py",
    "tools/q121_runtime/limited165/capacity.py", "tools/q121_runtime/limited165/cold.py",
    "tools/q121_runtime/limited165/packets.py", "tools/q121_runtime/pilot164/packet.py",
)


def guard(event, args):
    if event == "import" and args[0].startswith(("quantbt", "_quantbt", "numpy", "gzip", "zlib", "zipfile")):
        raise RuntimeError("DESIGN_NO_RUNTIME_OR_DECODER_IMPORT")
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = os.fsdecode(args[0])
        if path.endswith((".blob", ".gz", ".zip", ".payload", ".data", ".whl", ".so")):
            raise RuntimeError("DESIGN_NO_PAYLOAD_OPEN")
    if event.startswith("socket.") or event in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"}:
        raise RuntimeError("DESIGN_NO_NETWORK_OR_CHILD")


def read(path):
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or path.stat().st_size > 2 * 1024**2:
        raise ValueError("DESIGN_TEXT_IDENTITY_OR_SIZE")
    return path.read_bytes()


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n")
        stream.flush(); os.fsync(stream.fileno())
    path.chmod(0o444)


def allocated(root):
    seen, total = set(), 0
    for parent, _, names in os.walk(root):
        for name in names:
            info = (Path(parent) / name).lstat()
            key = info.st_dev, info.st_ino
            if key not in seen: seen.add(key); total += info.st_blocks * 512
    return total


def budget():
    disk = os.statvfs(ROOT)
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    nonraw = allocated(PHASE) - allocated(PHASE / "one-day-source-01/archives")
    files = [DOC / name for name in ("FX_OUTPUT_DESIGN_ADMISSION.md", "FX_INVALIDATION_AND_OUTPUT_DESIGN.md",
                                    "fx_output_design_cases.json", "fx_output_design_result.json")]
    used = allocated(LANE) + sum(p.stat().st_blocks * 512 for p in files if p.exists()) + Path(__file__).stat().st_blocks * 512
    if (disk.f_bavail * disk.f_frsize < 5 * 1024**3 + 512 * 1024**2 or disk.f_favail < 10_000
            or ram < 512 * 1024**2 or nonraw > 96 * 1024**2 or used > 256 * 1024):
        raise ValueError("DESIGN_RESOURCE_BUDGET")
    return dict(free_bytes=disk.f_bavail * disk.f_frsize, free_inodes=disk.f_favail,
                ram_available_bytes=ram, design_allocated_bytes=used, phase_nonraw_bytes=nonraw)


def constant(node):
    if type(node) is ast.Constant and type(node.value) is int: return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in (ast.Mult, ast.Pow):
        left, right = constant(node.left), constant(node.right)
        return left * right if isinstance(node.op, ast.Mult) else left ** right
    raise ValueError("UNEXPECTED_SOURCE_CONSTANT")


def main():
    start = time.monotonic()
    sys.addaudithook(guard)
    if LANE.exists(): raise ValueError("DESIGN_COMMAND_CREATE_ONLY_NO_RETRY")
    before = budget()
    entry = json.loads(read(PRIOR / "entry.json"))
    pins = {name: sha(ROOT / name) for name in SOURCES}
    if any(value != entry["pins"][name] for name, value in pins.items()):
        raise ValueError("RUNTIME_SOURCE_CHANGED")
    prior_result = DOC / "normalized_read_execution_result.json"
    terminal = json.loads(read(PRIOR / "normalized-read-terminal.json"))
    if sha(prior_result) != terminal["result_sha256"]: raise ValueError("PRIOR_EXECUTION_RESULT_CHANGED")
    result = json.loads(read(prior_result))
    progress = result["progress"]
    if (progress["completed_reads"] != 2 or progress["read_intents"] != 2
            or progress["normalized_reserved_bytes"] != 0 or progress["normalized_expanded_bytes"] != 8_010_156
            or progress["cumulative_decompression_upper_debit"] != 1_806_944_841
            or len(result["stage_timings"]) != 20): raise ValueError("PRIOR_PROGRESS_MISMATCH")
    cases = {r["case_id"]: r for r in result["cases"]}
    expected_holds = {"W0-BASE": 109, "W0-COMPETE": 109, "W0-GAP": 21,
                      "W1-BASE": 191, "W1-COMPETE": 191, "W1-GAP": 24}
    if len(cases) != 8 or any(cases[k]["valuation_invalidation_hold_count"] != value
            or cases[k]["status"] != "HELD_FX_INVALIDATION_UNREPRESENTABLE" for k, value in expected_holds.items()):
        raise ValueError("PRIOR_HELD_DISPOSITION_CHANGED")
    spec = json.loads(read(DOC / "fx_output_design_cases.json"))
    witnesses = spec["fx_cases"] + spec["output_cases"] + spec["ledger_cases"]
    if (spec["status"] != "PLANNED_RUNTIME_CASES_NOT_EXECUTED" or spec["runtime_implementation_authorized"] is not False
            or len({r["id"] for r in witnesses}) != len(witnesses)):
        raise ValueError("DESIGN_NOT_RUNTIME_AUTHORITY")
    oracle = spec["arithmetic_oracles"]
    owned = oracle["funded_inventory"]
    if owned["cash"] + owned["base"] * owned["fx"] != owned["valid_nav"] or owned["revoked_nav"] is not None:
        raise ValueError("NAV_DESIGN_ARITHMETIC")
    fee = oracle["fee_postings"]
    principal = Fraction(fee["price_quote"]) * fee["base_lots"] / Fraction(fee["quote_quantum"])
    charge = principal * Fraction(fee["fee_rate"])
    if principal != fee["principal_count"] or charge != fee["fee_count"]:
        raise ValueError("FEE_DESIGN_ARITHMETIC")
    balances, keys = {(0, 0): fee["opening_quote_count"], (1, 0): 0}, []
    for row in fee["postings"]:
        key = row["currency"], row["bucket"]
        if balances[key] != row["before"]: raise ValueError("POSTING_DESIGN_CONTINUITY")
        balances[key] = row["after"]; keys.append((row["operation"], *key))
    if (len(keys) == len(set(keys)) or balances[0, 0] != fee["final_quote_count"]
            or balances[1, 0] != fee["final_base_count"]
            or balances[0, 0] != fee["opening_quote_count"] - principal - charge):
        raise ValueError("FALSE_UNIQUENESS_REPRODUCER")
    packet = ast.parse(read(ROOT / "tools/q121_runtime/pilot164/packet.py"))
    constants = {n.targets[0].id: constant(n.value) for n in packet.body if isinstance(n, ast.Assign)
                 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in {"MAX_RAW", "MAX_HEADER"}}
    limits = oracle["byte_limits"]
    cap_text = read(ROOT / "rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs").decode()
    retained = int(re.search(r"MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1: usize = ([0-9_]+)", cap_text)[1].replace("_", ""))
    if (constants["MAX_RAW"] != limits["max_packet_bytes"] or constants["MAX_HEADER"] != limits["max_header_bytes"]
            or 2 * constants["MAX_RAW"] + 3 * constants["MAX_HEADER"] != limits["reserve_bytes"]
            or 3 * 8 + 1 + 5 * 8 + 1 != limits["bytes_per_depth_row"]
            or retained != limits["retained_levels_generic_cap"]
            or retained * limits["bytes_per_depth_row"] != limits["generic_depth_bytes"]
            or limits["generic_depth_bytes"] <= limits["max_packet_bytes"]
            or limits["actual_case_output_bytes"] is not None or limits["full_bound_status"] != "HOLD_OUTPUT_BOUND"):
        raise ValueError("OUTPUT_DESIGN_BOUND_ARITHMETIC")
    for name in ("FX_OUTPUT_DESIGN_ADMISSION.md", "FX_INVALIDATION_AND_OUTPUT_DESIGN.md", "fx_output_design_cases.json"):
        pins[str((DOC / name).relative_to(ROOT))] = sha(DOC / name)
    pins[str(Path(__file__).relative_to(ROOT))] = sha(Path(__file__))
    pins[str(prior_result.relative_to(ROOT))] = sha(prior_result)
    save(LANE / "source-and-metadata-pins.json", pins)
    historical = read(DOC / "README.md")
    with (LANE / "historical-README.md").open("xb") as stream: stream.write(historical)
    elapsed, peak = time.monotonic() - start, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if elapsed > 30 or peak > 512 * 1024**2: raise ValueError("DESIGN_TIME_OR_RSS")
    if any(n.startswith(("quantbt", "_quantbt", "gzip", "zlib", "zipfile", "numpy")) for n in sys.modules):
        raise ValueError("UNEXPECTED_RUNTIME_OR_DECODER_MODULE")
    output = dict(schema="quantbt.q121165.fx_output_design_result.v1",
        status="DESIGN_METADATA_AND_ARITHMETIC_PASS_IMPLEMENTATION_NOT_RUN", runtime_implemented=False,
        native_runtime_tests="NOT_RUN", planned_runtime_cases=len(witnesses),
        fx_cases=len(spec["fx_cases"]), output_cases=len(spec["output_cases"]), ledger_cases=len(spec["ledger_cases"]),
        current_full_output_bound="HOLD_OUTPUT_BOUND", actual_case_output_bytes=None,
        historical_source_cases="SIX_HELD_UNCHANGED", source_decode_calls=0, payload_open_calls=0,
        native_imports=0, financial_calls=0, tests_of_financial_runtime=0, scratch_inventory=[],
        cleanup=dict(status="METADATA_ONLY_NO_SCRATCH_OR_REMOVAL", removed_paths=[], reclaimed_bytes_claimed=0),
        predecessor_result_sha256=sha(prior_result), pins_manifest_sha256=sha(LANE / "source-and-metadata-pins.json"),
        historical_decompression_upper_debit=progress["cumulative_decompression_upper_debit"],
        historical_charged_command_seconds=result["cumulative_charged_command_seconds"],
        reviewer_closed="01a1cc88-a2bd-7ec3-a6b4-ec82cbc9b709", elapsed_metadata_seconds=elapsed,
        peak_self_rss_bytes=peak, resources_before=before, resources_after=budget(),
        checked_oracles=oracle, source_metadata_pins=len(pins))
    save(DOC / "fx_output_design_result.json", output)
    save(LANE / "terminal.json", dict(status=output["status"], result_sha256=sha(DOC / "fx_output_design_result.json"),
        pins_manifest_sha256=output["pins_manifest_sha256"], resources=budget()))
    print(json.dumps({k: output[k] for k in ("status", "planned_runtime_cases", "elapsed_metadata_seconds",
                                          "peak_self_rss_bytes", "source_decode_calls", "native_imports")}))


if __name__ == "__main__": main()
