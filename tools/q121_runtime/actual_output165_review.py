"""Create-only stdlib source/metadata review; never decode or execute finance."""
import ast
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
LANE = PHASE / "actual-output-admission-01"
RESULT = DOC / "actual_output_review_result.json"
REVIEWER = "01a1cf6b-2b80-7a50-b992-49ea1c9b2f0e"
OWNED = (
    DOC / "ACTUAL_OUTPUT_REVIEW_ADMISSION.md",
    DOC / "ACTUAL_EMITTER_AND_CASE_ADMISSION.md",
    ROOT / "docs/maintenance/Q121_16_5_ACTUAL_OUTPUT_REVIEW_CLEANUP.md",
    Path(__file__),
)


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def guard(event, args):
    if event == "import" and args[0].startswith(("quantbt", "_quantbt", "numpy", "zlib", "gzip", "zipfile")):
        raise RuntimeError("METADATA_ONLY_NO_RUNTIME_OR_DECODER")
    if event == "open" and isinstance(args[0], (str, bytes)):
        name = os.fsdecode(args[0])
        if name.endswith((".blob", ".gz", ".zip", ".payload", ".data", ".whl", ".so", ".npz", ".npy")):
            raise RuntimeError("NO_ENCODED_PAYLOAD_OPEN")
    if event.startswith("socket.") or event in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.exec"}:
        raise RuntimeError("NO_NETWORK_OR_CHILD")


def read(path):
    need(not path.is_symlink() and path.resolve().is_relative_to(ROOT), "TEXT_PATH_CUSTODY")
    need(path.stat().st_size <= 16 * 1024**2, "TEXT_SIZE")
    return path.read_bytes()


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def load(path):
    def pairs(items):
        value = dict(items)
        need(len(value) == len(items), "DUPLICATE_JSON_KEY")
        return value
    return json.loads(read(path), object_pairs_hook=pairs)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write((json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o444)


def stats():
    return {str(p.relative_to(ROOT)): [s.st_size, s.st_mtime_ns, s.st_ino, s.st_dev]
            for p in PHASE.rglob("*") if p.is_file() and not p.is_relative_to(LANE)
            for s in [p.stat()]}


def allocated(root):
    seen, total = set(), 0
    for parent, _, names in os.walk(root):
        for name in names:
            info = (Path(parent) / name).lstat()
            key = info.st_dev, info.st_ino
            if key not in seen:
                seen.add(key)
                total += info.st_blocks * 512
    return total


def resources():
    disk = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    nonraw = allocated(PHASE) - allocated(PHASE / "one-day-source-01/archives")
    new = allocated(LANE) + sum(p.stat().st_blocks * 512 for p in (*OWNED, RESULT) if p.exists())
    need(disk.f_bavail * disk.f_frsize >= 5 * 1024**3 + 512 * 1024**2
         and disk.f_favail >= 10_000 and ram >= 512 * 1024**2
         and nonraw <= 96 * 1024**2 and new <= 256 * 1024, "METADATA_RESOURCE_CAP")
    return dict(free_bytes=disk.f_bavail * disk.f_frsize, free_inodes=disk.f_favail,
                ram_available_bytes=ram, phase_nonraw_bytes=nonraw, new_metadata_bytes=new)


def links():
    count = 0
    for path in OWNED[:3]:
        for target in re.findall(r"\]\(([^)]+)\)", read(path).decode()):
            name, _, anchor = target.partition("#")
            dest = (path.parent / name).resolve() if name else path
            need(dest == RESULT or dest.is_file(), "DOC_LINK_MISSING: " + target)
            if anchor:
                text = read(dest).decode()
                explicit = set(re.findall(r'<a id="([^"]+)"', text))
                headings = {re.sub(r"[^\w -]", "", row.lstrip("# ").lower()).replace(" ", "-")
                            for row in text.splitlines() if row.startswith("#")}
                need(anchor in explicit | headings, "DOC_ANCHOR_MISSING: " + target)
            count += 1
    return count


def integer(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    need(isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mult, ast.Pow)), "STATIC_INTEGER_EXPRESSION")
    left, right = integer(node.left), integer(node.right)
    return left * right if isinstance(node.op, ast.Mult) else left ** right


def main():
    started = time.monotonic()
    sys.addaudithook(guard)
    need(not LANE.exists() and not RESULT.exists(), "CREATE_ONLY_NO_AUTOMATIC_RETRY")
    before, old_stats = resources(), stats()
    LANE.mkdir()
    save(LANE / "intent.json", dict(scope="SOURCE_AND_PLAIN_METADATA_ONLY", native_calls=0,
                                    payload_decode_authorized=False, scratch_inventory=[], resources=before))
    try:
        seal = load(PHASE / "fx-regression-guard-successor-01/seal.json")
        protected = {n: h for n, h in seal["pins"].items() if n.startswith(("src/", "rust/", "tests/", "tools/"))}
        need(all(sha(ROOT / n) == h for n, h in protected.items()), "PRIOR_SOURCE_CHANGED")
        prior = load(DOC / "normalized_read_execution_result.json")
        current = load(DOC / "fx_regression_guard_result.json")
        task = load(DOC / "limited_pilot_task_manifest.json")
        expected = {"W0-BASE": (3, 109), "W0-COMPETE": (4, 109), "W0-GAP": (0, 21),
                    "W1-BASE": (2, 191), "W1-COMPETE": (2, 191), "W1-GAP": (0, 24)}
        cases = {row["case_id"]: row for row in prior["cases"] if row["case_id"] in expected}
        need(set(cases) == set(expected) == {r["case_id"] for r in task["source_model_cases"]}, "SIX_CASE_ROSTER")
        case_pins, out = {}, []
        for key, (prepared, holds) in expected.items():
            row = cases[key]
            path = PHASE / "preparation-successor-05/normalize" / (key + ".json")
            need(load(path) == row and sha(path) == prior["delta_pins"][str(path.relative_to(ROOT))], "DESCRIPTOR_SEAL")
            need(row["prepared_slots"] == prepared and row["registered_slots"] == 4
                 and len(row["blocked_slots"]) == 4 - prepared
                 and row["valuation_invalidation_hold_count"] == holds
                 and row["native_execution"] == "NOT_RUN", "CASE_MEASUREMENT")
            case_pins[str(path.relative_to(ROOT))] = sha(path)
            out.append(dict(case_id=key, registered_slots=4, historical_prepared_slots=prepared,
                            blocked_slots=row["blocked_slots"], historical_holds=holds,
                            native_execution="NOT_RUN", output_bound_bytes=None,
                            current_admission="HELD_BRIDGE_OUTPUT_AND_SOURCE_PROOF"))
        checkpoints = [s["source_data"]["rows_ref"] for s in prior["stage_timings"] if s["phase"] == "normalized-read"]
        need([r["raw_bytes"] for r in checkpoints] == [5_875_250, 6_492_658], "CHECKPOINT_METADATA")
        need(sum(r["raw_bytes"] for r in checkpoints) == 12_367_908, "CHECKPOINT_SUM")
        need(prior["progress"]["cumulative_decompression_upper_debit"] == 1_806_944_841
             and current["cumulative_bounded_attempts"] == 45, "OLD_BUDGET_NOT_RESET")
        packet = ast.parse(read(ROOT / "tools/q121_runtime/pilot164/packet.py"))
        constants = {n.targets[0].id: integer(n.value) for n in packet.body if isinstance(n, ast.Assign)
                     and isinstance(n.targets[0], ast.Name) and n.targets[0].id in {"MAX_RAW", "MAX_HEADER"}}
        need(constants == {"MAX_RAW": 4_194_304, "MAX_HEADER": 262_144}, "PACKET_SOURCE_BINDING")
        need(sum(row["historical_prepared_slots"] for row in out) == 11
             and sum(len(row["blocked_slots"]) for row in out) == 13, "PROBE_TOTALS")
        metadata = {str(p.relative_to(ROOT)): sha(p) for p in OWNED}
        for name in ("normalized_read_execution_result.json", "fx_regression_guard_result.json",
                     "limited_pilot_task_manifest.json", "limited_pilot_data_manifest.json"):
            metadata[str((DOC / name).relative_to(ROOT))] = sha(DOC / name)
        source_seal = PHASE / "fx-regression-guard-successor-01/seal.json"
        seal_sha = sha(source_seal)
        save(LANE / "pins.json", dict(source_pin_reference=str(source_seal.relative_to(ROOT)),
                                     source_pin_reference_sha256=seal_sha,
                                     unchanged_source_count=len(protected), metadata=metadata, descriptor_seals=case_pins))
        link_count = links()
        need(stats() == old_stats, "HISTORICAL_STAT_CUSTODY")
        need(all(sha(ROOT / n) == h for n, h in protected.items()), "EXIT_SOURCE_CHANGED")
        need(sha(source_seal) == seal_sha, "EXIT_SOURCE_SEAL_CHANGED")
        need(all(sha(ROOT / n) == h for n, h in metadata.items()), "EXIT_METADATA_CHANGED")
        elapsed, peak = time.monotonic() - started, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        need(elapsed <= 30 and peak <= 512 * 1024**2, "METADATA_TIME_RSS")
        result = dict(schema="quantbt.q121165.actual_output_review.v1", phase="Q121-16.5_OPEN",
            status="PREPARATION_COMPLETE_EXECUTION_HELD", baseline="9e5a500", cases=out,
            financial_tests="NOT_RUN", native_calls=0, source_payload_opens=0, payload_decodes=0,
            runtime_source_changed=False, full_output_bound="UNKNOWN_HOLD", exact_wheel="REUSED_METADATA_NOT_OPENED",
            prior_source_pins_verified=len(protected), descriptor_seals_verified=len(case_pins), links_checked=link_count,
            historical_stat_identities=len(old_stats), historical_payload_integrity="NOT_REHASHED_OR_DECODED",
            prepared_slots=11, blocked_slots=13, registered_slots=24,
            checkpoints=checkpoints, proposed_read_reserved_upper_debit=1_806_944_841 + 16 * 1024**2,
            proposed_read_complete_debit=1_806_944_841 + 12_367_908,
            bound_arithmetic=dict(packet_bytes=4_194_304, header_bytes=262_144, array_count=256,
                                  reserve_bytes=9_175_040, generic_depth_bytes=65_536 * 66),
            current_budget=dict(old_read_charged_seconds=prior["cumulative_charged_command_seconds"],
                                old_decompression_upper_debit=1_806_944_841, bounded_control_attempts=45,
                                old_native_qualification_seconds=current["terminal_static_verification"]["aggregate_charged_seconds"]),
            metadata_seconds=elapsed, peak_self_rss_bytes=peak, resources_before=before, resources_after=resources(),
            reviewer=dict(id=REVIEWER, state="COMPLETED_AND_CLOSED_READ_ONLY"),
            cleanup=dict(status="METADATA_ONLY_NO_SCRATCH_OR_DELETION", scratch_inventory=[],
                         removed_paths=[], reclaimed_bytes_claimed=0, host_wide_inactivity_claimed=False),
            pins_sha256=sha(LANE / "pins.json"))
        save(RESULT, result)
        save(LANE / "terminal.json", dict(status=result["status"], result_sha256=sha(RESULT),
                                         pins_sha256=result["pins_sha256"], resources=resources()))
        print(json.dumps({k: result[k] for k in ("status", "prepared_slots", "blocked_slots",
                                                "prior_source_pins_verified", "metadata_seconds", "peak_self_rss_bytes")}))
    except BaseException as error:
        save(LANE / "failure.json", dict(status="FAIL_RETAINED", error_type=type(error).__name__,
                                         error=str(error), native_calls=0, scratch_inventory=[]))
        raise


if __name__ == "__main__":
    main()
