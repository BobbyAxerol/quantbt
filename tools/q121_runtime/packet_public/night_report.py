"""Reconcile finite source receipts; a rejection never becomes phase PASS."""
import json
import ast
import time

from .night_control import HOME, ROOT, START, DEADLINE, q, read, resources, save
from .requests import WHEEL, WHEEL_SHA256, manifest

AUTHORED_TESTS = frozenset("tests/tools/"+name+".py" for name in (
    "test_packet_frontier_columns", "test_packet_codec_custody_v2", "test_packet_n06_bounds",
    "test_packet_night_control", "test_packet_night_cleanup", "test_packet_n07_complete",
    "test_packet_n07_codec", "test_packet_n07_render", "test_packet_night_report",
    "test_packet_report_contract", "test_packet_failure_custody_v2", "test_packet_night_native",
    "test_packet_successor_bounds", "test_packet_error_catalog_v2", "test_packet_error_provenance_v2",
    "test_packet_error_output_bounds", "test_packet_source_traceback_plan", "test_packet_known_errors",
    "test_packet_custody_proof", "test_packet_qualification_v2", "test_packet_actual_v2"))


def historical_subtests(node, *, root=ROOT, source=None):
    """Old logs predate the marker; only an authenticated unittest body qualifies."""
    parts = node.split("::")
    if len(parts) != 3 or source is None and not (root/parts[0]).is_file():
        return False
    tree = ast.parse(source if source is not None else (root/parts[0]).read_bytes())
    classes = [value for value in tree.body if isinstance(value, ast.ClassDef) and value.name == parts[1]
        and any(ast.unparse(base) == "unittest.TestCase" for base in value.bases)]
    return any(isinstance(value, ast.FunctionDef) and value.name == parts[2] and any(
        isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and
        ast.unparse(call.func) == "self.subTest" for call in ast.walk(value))
        for owner in classes for value in owner.body)


def test_ledger(home=HOME, *, authored_tests=AUTHORED_TESTS):
    passed, failed, latest, attempts, subtests, historical_ambiguous = [], [], {}, 0, 0, 0
    commands = []
    for path in sorted(home.glob("N*/round-*/commands/*/receipt.json")):
        row = read(path)
        commands.append(dict(path=str(path.relative_to(ROOT)), **row))
        nodes = path.parent/"nodes.jsonl"
        if not nodes.exists():
            continue
        seen = set()
        for line in nodes.read_text().splitlines():
            item = json.loads(line)
            if item["when"] != "call":
                continue
            if item.get("subtest") is True:
                subtests += 1
                if item["outcome"] != "passed":
                    failed.append(item["nodeid"]+"::subtest")
                continue
            if item["nodeid"] in seen:
                import hashlib
                lane = path.parent.parent.parent
                sealed = read(lane/"seal.json") if (lane/"seal.json").exists() else {}
                file = item["nodeid"].split("::")[0]
                copy = lane/"source"/(hashlib.sha256(file.encode()).hexdigest()+".json")
                source = read(copy)["utf8"] if copy.is_file() else None
                if (source is None or not historical_subtests(item["nodeid"], source=source)
                        or sealed.get("pins", {}).get(file) != hashlib.sha256(source.encode()).hexdigest()):
                    raise ValueError("duplicate call identity in one invocation")
                # Older writers omitted/misclassified SubtestReport. Preserve
                # these as ambiguous records, never new distinct test PASS.
                historical_ambiguous += 1
                if item["outcome"] != "passed":
                    failed.append(item["nodeid"]+"::historical_subtest_or_parent")
                continue
            seen.add(item["nodeid"])
            attempts += 1
            latest[item["nodeid"]] = item["outcome"]
            (passed if item["outcome"] == "passed" else failed).append(item["nodeid"])
    valid = sorted(k for k, v in latest.items() if v == "passed")
    return dict(valid_distinct_pass=len(valid), passed_call_attempts=len(passed),
        historical_failed_call_attempts=len(failed), total_call_attempts=attempts,
        failed_nodes_retained=failed, currently_failed=[k for k, v in latest.items() if v != "passed"],
        newly_authored_distinct_nodes=sum(x.split("::")[0] in authored_tests for x in valid),
        existing_regression_distinct_nodes=sum(x.split("::")[0] not in authored_tests for x in valid),
        all_valid_distinct_executed_in_this_package=True, subtest_call_records=subtests,
        historical_ambiguous_unittest_records=historical_ambiguous,
        commands=commands, measured_command_seconds=sum(x["seconds"] for x in commands),
        metadata_allowance_seconds=60, stage_measured_seconds={stage: sum(x["seconds"] for x in commands
            if x["stage"] == stage) for stage in ("N06", "N07", "N08", "N09")},
        peak_sampled_owned_rss_bytes=max((x["peak_owned_rss_bytes"] for x in commands), default=0))


def collect_sizes(home=HOME):
    lane = home/"N07/round-02/scratch/pytest"
    if lane.exists():
        facts = [read(x) for x in lane.glob("*/facts.json")]
        packets = [read(x) for x in lane.glob("*/packet/limited-output.json")]
    else:
        from .night_archive import size_records
        facts, packets = size_records(home)
    wanted = list(manifest())
    if len(facts) != 15 or len({(x["case"], x["variant"], x["retention"]) for x in facts}) != 15:
        raise ValueError("full fifteen renderer custody rows required")
    lookup = {x["request_sha256"]: x for x in wanted}
    transport = []
    for row in packets:
        source = lookup[row["binding"]["request_sha256"]]
        transport.append(dict(case=source["case"], variant=source["variant"], retention=source["retention"],
            native_measured=False, arrays=len(row["arrays"]), header_bytes=row["payloads"]["header"]["raw_bytes"],
            raw_wire_bytes=sum(x["raw_bytes"] for x in row["payloads"].values())))
    if len(transport) != 15 or len({(x["case"], x["variant"], x["retention"]) for x in transport}) != 15:
        raise ValueError("full fifteen codec custody rows required")
    return dict(renderer=sorted(facts, key=lambda x: (x["case"], x["variant"], x["retention"])),
        transport=sorted(transport, key=lambda x: (x["case"], x["variant"], x["retention"])))


def report(*, final=False):
    sizes_path = HOME/"N09/synthetic-sizes.json"
    if not sizes_path.exists():
        save(sizes_path, collect_sizes())
    sizes = read(sizes_path)
    ledger = test_ledger()
    if ledger["currently_failed"] or q.digest(ROOT/WHEEL) != WHEEL_SHA256:
        raise ValueError("current tests/artifact reconciliation failed")
    cleanup = read(HOME/"N09/cleanup-final.json") if final else dict(status="PENDING")
    if final and cleanup.get("status") != "PASS_HOST_CLEANUP":
        raise ValueError("final custody is not qualified")
    row = dict(schema="quantbt.packet_a.night_v2.closeout.v1", status="PARTIAL_WITH_NAMED_HOLDS",
        phase="Q121-16.5", phase_closed=False, goal_objective_achieved=False,
        launched_utc="2026-11-14T00:14:00Z", hard_stop_utc="2026-11-14T12:14:00Z",
        launch_epoch=START, hard_stop_epoch=DEADLINE, elapsed_wall_seconds=time.time()-START,
        baseline="ddcfdfa", native_wheel_sha256=WHEEL_SHA256,
        current_source_seals={stage: dict(path=str(path.relative_to(ROOT)), sha256=q.digest(path))
            for stage in ("N06", "N07", "N09")
            for paths in (sorted((HOME/stage).glob("round-*/seal.json")),)
            for path in paths[-1:]},
        stages=dict(N06="CODEC_AND_SCOPED_CUSTODY_PASS_COMPLETE_BOUNDS_HELD",
            N07="COMPLETE_AUTHORED_SYNTHETIC_TREE_PASS_NATIVE_AND_ERROR_GATES_HELD",
            N08="NOT_LAUNCHED_REQUIRED_OUTPUT_GATE_REJECTED",
            N09="REPORT_AND_HOST_CLEANUP_PASS_PHASE_OPEN" if final else "REPORT_READY_CLEANUP_PENDING"),
        tests=ledger, sizes=sizes, requests=list(manifest()), resources=resources(), cleanup=cleanup,
        cost_snapshot="completed receipts at read; current metadata writer charged to60s allowance",
        holds=[dict(id="FINANCIAL_JSON", status="PROVED_CONTRACT_CONTRADICTION",
                case="G02 literal/future/score/compact", lower_bound_bytes=279774, cap_bytes=262144,
                changing_cap_or_registered_plain_report_requires_owner_decision=True),
            dict(id="FULL_NORMAL_ERROR_BOUND", status="NOT_SOURCE_CLOSED",
                scope="complete wire/public JSON/allowed error/getter failure/overflow custody catalogue"),
            dict(id="PUBLIC_NATIVE_WITNESSES", status="NOT_RUN",
                scope="15 admitted purposes including actual ownership, future/default/retention parity")],
        execution=dict(native_imports=0, financial_invocations=0, native_sessions=0,
            staged_targets=0, builds=0, optimizer=0, network=0, next_phase_activated=False, ci_release=False),
        claims=dict(allowed=["versioned lossless research transport with legacy regression",
                "independently authored full finite synthetic event/field fixtures",
                "unchanged plain financial JSON cap contradiction proved before finance"],
            not_allowed=["whole-packet native PASS", "Q121-16.5 closed", "all guide records PASS",
                "full exception catalogue certified", "new strategy economics", "release ready"]),
        historical=dict(source302_and_rust685="RETAINED_ORIGINAL_SCOPES",
            component144_and_g03slice5="RETAINED_NOT_ADDED_AS_NEW_NATIVE_PROOF",
            observed_strict_support="0/6_UNCHANGED", prior_seven_controls="RETAINED_ORIGINAL_SCOPE",
            G04_G09="UNCHANGED_NAMED_PRIOR_WITNESSES_NOT_RERUN",
            accepted_16_4_limits="UNCHANGED"))
    name = "closeout-final.json" if final else "before-cleanup-successor.json"
    save(HOME/"N09"/name, row)
    return row


if __name__ == "__main__":
    import sys
    if sys.argv[1:] not in (["before"], ["final"]):
        raise SystemExit("use before/final; metadata only")
    row = report(final=sys.argv[1:] == ["final"])
    print(json.dumps(dict(status=row["status"], tests=row["tests"]["valid_distinct_pass"],
        phase_closed=row["phase_closed"], native_calls=0, cleanup=row["cleanup"]["status"])))
