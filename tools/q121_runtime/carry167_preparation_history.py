"""Authenticate the retained preparation prefix without rerunning its source."""
import math
from . import qualify as q

BASE = ".maturin/q121-16-7/attempt-001"
SOURCE_FILES = ("tools/q121_runtime/carry167_full_lane.py", "tools/q121_runtime/carry167_full_run.py",
    "tools/q121_runtime/carry167_full_worker.py", "tools/q121_runtime/carry167_full_preparation.py",
    "tests/q12116/test_carry167_full_lane.py", "tests/q12116/test_carry167_full_preparation.py",
    "tools/q121_runtime/carry167_preparation_history.py", "tools/q121_runtime/carry167_preparation_recovery.py",
    "tests/q12116/test_carry167_preparation_history.py", "tests/q12116/test_carry167_preparation_recovery.py")
PREFIX_SHA256 = "c9afd1aac7bbe4fdaa325f430c4aea2c885c2a9655cc415875b4e9fb04a85f42"
INDEX_SHA256 = "786fb5b93bb4f6a66eb8d2efa5d0711c33a0611e2c44faca6ea0cd24198a48ea"
FIRST_FAILURE_SHA256 = "8c7acbe96147901eb7c145b356ed4ae167f943d5576ae54d4c5d4f64c9c2038d"
WATCHER_PRELAUNCH_SHA256 = "feed89fadf31903eebf704cf5f7221a111f0a6e922e4eb1f515eb7eec8bcc455"
THIRD_SEAL = "0ec47e7e1b6a3c0481a234530899cd75b0b85ec77ae405e6a6e97803882d7e01"
THIRD_PREFIX = "0b0044a04adab6c70167d506abd94c9d0ad3abc785cec8288b6b07c8616fddc8"
THIRD_CLEANUP = "b40d96eddc9dcc2dc004ffbf3c790e883dbe0f87582fff7056d65e8cba9171f0"
THIRD_RECEIPTS = dict(pure="6a83edfc10e5c5b2de64a884a27b4e2bcdb5cd876ce993f2174e061282d2e4de",
    architecture="445a12dfd99cac2e797a29a846a91208aab898d153e53163ed6748f5a8b989ee",
    stage="dc1e5774a72da660a7668e76829d24e19afd0014d7128386d41635f594e98745",
    surface="4676b17624d14b931801643ff65d5d550ac415cba7d47a34930b8bb8085bbaa8",
    prepare="f61101b21743e37ff012e7678afdb45536fa28906164694692a8430798879e5f")


def _third(context, *, read, pin=None):
    root = context.root / BASE / "carry-full-preparation-03"
    def anchored(path, sha):
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("third preparation custody anchor drift")
        if pin is not None: pin(path, sha)
        return read(path)
    seal = anchored(root / "seal.json", THIRD_SEAL)
    proof = anchored(root / "completion-prefix-readback.json", THIRD_PREFIX)
    cleanup = anchored(root / "cleanup/receipt.json", THIRD_CLEANUP)
    if (proof["status"] != "PASS_RETAINED_110_PREPARATION_PREFIX_NOT_FULL114"
            or proof["complete_records"] != 110 or proof["financial_invocations"] != 0
            or proof["source_seal_sha256"] != THIRD_SEAL or proof["byte_and_typed_equal_pairs"] != list(range(28))
            or proof["original_lineage"] != {"FRESH": 93, "REUSED_VERIFIED_PREFIX": 17}
            or cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("complete authenticated110-case lineage required")
    values = [cleanup["wall_seconds"], proof["seconds"], 30.]
    for name, sha in THIRD_RECEIPTS.items():
        path = root / "commands" / name / "receipt.json"
        row = anchored(path, sha)
        if (row["source_unchanged"] is not True or row["financial_attempt_slots_debited"] != 0
                or row["status"] != ("FAIL_RETAINED" if name == "prepare" else "PASS")):
            raise ValueError("original third command disposition required")
        values.append(row["wall_seconds"])
        if pin is not None: pin(path.with_name("command.log"), row["log_sha256"])
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("finite third preparation debit required")
    if pin is not None:
        pin(root / "cold-completion-prefix.py", proof["script_sha256"])
        snapshot = root / "recovery-source-03"
        for name, sha in seal["pins"].items():
            old = snapshot / name
            pin(old if name in SOURCE_FILES and old.is_file() else context.root / name, sha)
        expected = {*(f"is-{i:02d}-{s}.json" for i in range(28) for s in ("low", "high")),
            *(f"forward-{i:02d}-{s}.json" for i in range(27) for s in ("score", "audit"))}
        if set(proof["case_files"]) != expected: raise ValueError("exact110-case proof roster required")
        for name, sha in proof["case_files"].items(): pin(root / "preparation" / name, sha)
        for path in root.rglob("*"):
            if path.is_file() and not path.is_relative_to(root / "scratch"): pin(path)
    return dict(seconds=sum(values), cases=110, prefix_root=str((root / "preparation").relative_to(context.root)))


def expected_debit(context, *, read):
    root = context.root
    first, second = (root / BASE / ("carry-full-preparation-0" + n) for n in ("1", "2"))
    def anchored(path, sha):
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("historical Carry debit anchor drift")
        return read(path)
    index = anchored(root / "docs/upgrades/q121-16/carry_full_preparation_result.json", INDEX_SHA256)
    values = [anchored(first / "prelaunch-failure.json", FIRST_FAILURE_SHA256)[
        "registration_and_prelaunch_conservative_debit_seconds"],
        anchored(first / "cleanup/receipt.json", index["original_cleanup_receipt_sha256"])["wall_seconds"]]
    if set(index["receipts"]) != {"pure", "architecture", "stage", "surface", "prepare"}:
        raise ValueError("exact historical debit roster required")
    values += [anchored(second / "commands" / name / "receipt.json", sha)["wall_seconds"]
        for name, sha in index["receipts"].items()]
    values += [anchored(second / "cleanup/receipt.json", index["watcher_held_cleanup_sha256"])["wall_seconds"],
        anchored(second / "cleanup-watcher-successor-01/cleanup/receipt.json", index["cleanup_successor_receipt_sha256"])["wall_seconds"],
        anchored(second / "cleanup-watcher-prelaunch-failure.json", WATCHER_PRELAUNCH_SHA256)["conservative_debit_seconds"],
        anchored(second / "prefix-readback.json", PREFIX_SHA256)["seconds"], 30.]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("finite nonnegative historical Carry debit required")
    return sum(values) + _third(context, read=read)["seconds"]


def validate(context, *, read):
    """Old receipts remain historical; only wrapper/test changes have preimages."""
    root = context.root
    first, second = (root / BASE / ("carry-full-preparation-0" + n) for n in ("1", "2"))
    snapshot = second / "recovery-source-e32"
    pins, cost = {}, expected_debit(context, read=read)
    def pin(path, expected=None):
        if path.is_symlink() or not path.is_file() or path.resolve() != path:
            raise ValueError("regular original Carry custody file required")
        sha = q.digest(path)
        if expected is not None and sha != expected: raise ValueError("old Carry source/input/evidence drift: " + str(path))
        pins[str(path.relative_to(root)) if path.is_relative_to(root) else str(path)] = sha
        return sha
    index_path = root / "docs/upgrades/q121-16/carry_full_preparation_result.json"
    index = read(index_path)
    pin(index_path)
    if (index["lane"] != str(second.relative_to(root)) or index["current_distinct_test_nodes"] != 121
            or index["preparation"]["complete_records"] != 17 or index["financial_invocations"] != 0
            or set(index["receipts"]) != {"pure", "architecture", "stage", "surface", "prepare"}):
        raise ValueError("exact retained seventeen-case source progress required")
    for previous in (first, second):
        old = read(previous / "seal.json")
        pin(previous / "seal.json", index["seal_sha256"] if previous == second else None)
        replacements = {name: snapshot / name for name in SOURCE_FILES if (snapshot / name).is_file()}
        if previous == first:
            replacements.update({"tools/q121_runtime/carry167_full_lane.py": first / "full-lane-before.py",
                "tests/q12116/test_carry167_full_lane.py": first / "full-tests-before.py",
                "tools/q121_runtime/carry167_full_run.py": first / "full-run-before.py"})
        for name, sha in old["pins"].items(): pin(replacements.get(name, root / name), sha)
    failure = read(first / "prelaunch-failure.json")
    cleanup = read(first / "cleanup/receipt.json")
    if (failure["status"] != "FAIL_RETAINED_PRELAUNCH_MODULE_IDENTITY" or failure["financial_invocations"] != 0
            or cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("original failed bootstrap and cleanup required")
    for name, sha in index["receipts"].items():
        path = second / "commands" / name / "receipt.json"
        pin(path, sha)
        row = read(path)
        if row["financial_attempt_slots_debited"] != 0 or row["source_unchanged"] is not True:
            raise ValueError("original zero-account command source drift")
        if ((name == "prepare" and (row["status"] != "FAIL_RETAINED" or
                row["stop_reason"] != "ValueError: FULL_CARRY_TIME_OR_RSS_GUARD"))
                or (name != "prepare" and row["status"] != "PASS")):
            raise ValueError("original command disposition cannot change")
        pin(path.with_name("command.log"), row["log_sha256"])
    cleanup_path = second / "cleanup-watcher-successor-01/cleanup/receipt.json"
    pin(cleanup_path, index["cleanup_successor_receipt_sha256"])
    cleanup = read(cleanup_path)
    if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("original host cleanup required")
    held_path = second / "cleanup/receipt.json"
    pin(held_path, index["watcher_held_cleanup_sha256"])
    prefix_path = second / "prefix-readback.json"
    pin(prefix_path, PREFIX_SHA256)
    prefix = read(prefix_path)
    if (prefix["status"] != "PASS_RETAINED_PREPARATION_PREFIX_NOT_FULL114"
            or prefix["complete_records"] != 17 or prefix["byte_and_typed_equal_pairs"] != list(range(8))
            or prefix["unmatched_folds"] != [8] or prefix["financial_invocations"] != 0
            or prefix["source_seal_sha256"] != index["seal_sha256"]
            or set(prefix["case_files"]) != {*(f"is-{i:02d}-{s}.json" for i in range(8) for s in ("low", "high")),
                "is-08-low.json"}):
        raise ValueError("exact original full-byte prefix readback required")
    for name, sha in prefix["case_files"].items(): pin(second / "preparation" / name, sha)
    for previous in (first, second):
        for path in previous.rglob("*"):
            if path.is_file() and not path.is_relative_to(previous / "scratch"): pin(path)
    third = _third(context, read=read, pin=pin)
    return dict(prior_command_seconds=cost, pins=pins, recovered_cases=third["cases"],
        prefix_root=third["prefix_root"], source_revision="SOURCE_BOUND_03_WITH_E32_LINEAGE",
        metadata_conservative_seconds=60., original_recovered_cases=17)
