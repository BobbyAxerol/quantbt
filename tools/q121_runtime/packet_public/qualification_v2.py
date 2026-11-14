"""Join proved finite domains and executed source witnesses, never point sizes."""
from .night_control import HOME, ROOT, ALLOCATIONS, q, read, save, verify, stage_retained

N06_TESTS = frozenset("tests/tools/"+name+".py" for name in (
    "test_packet_custody_proof", "test_packet_known_errors", "test_packet_night_native",
    "test_packet_night_control", "test_packet_source_traceback_plan", "test_packet_successor_bounds",
    "test_packet_error_catalog_v2", "test_packet_error_output_bounds", "test_packet_error_provenance_v2",
    "test_packet_qualification_v2", "test_packet_actual_v2", "test_packet_night_report", "test_packet_preflight_v2"))
N07_TESTS = frozenset("tests/tools/"+name+".py" for name in (
    "test_packet_n07_complete", "test_packet_n07_codec", "test_packet_n07_render",
    "test_packet_report_contract", "test_packet_failure_custody_v2"))


def require(ok, reason):
    if not ok:
        raise ValueError("V2 qualification: "+reason)


def admit_publication(stage, row):
    from ..campaign164_store import json_bytes
    # Complete data, pointer and bounded directory/filesystem overhead.
    needed = ((len(json_bytes(row))+1+4095)//4096)*4096+3*4096
    require(stage_retained(stage)+needed <= ALLOCATIONS[stage][1]*1024**2,
        "destination role retained admission "+stage)
    return needed


def evidence(relative, *, pins, tests=None):
    path = HOME/relative
    require(path.is_relative_to(HOME) and ".." not in path.parts and not path.is_symlink(), "evidence identity")
    receipt = read(path/"receipt.json")
    require(receipt["status"] == "PASS" and receipt["kind"] == "source", "executed source receipt")
    seal = read(path.parent.parent/"seal.json")
    current = {name: value for name, value in pins.items() if name.startswith("tools/q121_runtime/")}
    tested = {name: value for name, value in seal["pins"].items() if name.startswith("tools/q121_runtime/")}
    require(current == tested, "same complete tested helper roster/source")
    result = dict(path=str(path.relative_to(ROOT)), receipt_sha256=q.digest(path/"receipt.json"))
    if tests is not None:
        import json
        argv = read(path/"intent.json")["argv"]
        require(argv[4:5] == ["pytest"] and argv[5:] and
            all(name.startswith("tests/") and name.endswith(".py") and "::" not in name for name in argv[5:])
            and tests <= set(argv[5:]), "unfiltered whole-file invocation")
        collected = read(path/"collected.json")
        rows = [json.loads(line) for line in (path/"nodes.jsonl").read_text().splitlines()]
        require(all(type(row.get("subtest")) is bool for row in rows), "explicit parent/subtest ledger")
        calls = [row for row in rows if row["when"] == "call" and not row["subtest"]]
        require(collected and len(set(collected)) == len(collected), "nonempty unique collection")
        require(all(row["outcome"] == "passed" for row in rows), "every setup/call/teardown PASS")
        require({row["nodeid"] for row in calls} == set(collected) and len(calls) == len(collected), "complete node ledger")
        files = {node.split("::")[0] for node in collected}
        require(tests <= files, "complete required source-test roster")
        require(all(seal["pins"].get(name) == pins.get(name) == q.digest(ROOT/name) for name in files), "same tested files")
        result.update(distinct_pass=len(collected), nodes_sha256=q.digest(path/"nodes.jsonl"),
            collection_sha256=q.digest(path/"collected.json"))
    else:
        require(read(path/"intent.json")["argv"][-1] == "architecture", "architecture invocation")
    return result


def compose(pins):
    from . import successor_bounds as b, error_provenance_v2 as p, source_traceback_plan as t
    from .custody_proof import certificate
    from .error_output_bounds import bound
    from .report_contract import approval
    from .requests import build, manifest
    provenance = p.qualify(ROOT)
    require(provenance.get("source_closed") is True, "constructor source census")
    trace = t.report(pins, message_bytes=168)
    require(trace.get("status") == "FINITE_BOUND_FOR_BOUND_FRAME_DOMAIN", "canonical traceback bound")
    roster = list(manifest())
    rows = []
    for row in roster:
        request = build(row["case"], variant=row["variant"], retention=row["retention"])
        normal = b.certificate(row["case"], variant=row["variant"], retention=row["retention"],
            request=request, trusted_pins=pins)
        require(normal["normal_source_certified"], "normal source bound")
        partial = bound(request, message_bytes=168, traceback_bytes=trace["traceback_bytes"])
        require(partial["status"] == "DECLARED_PARTIAL_ERROR_DOMAIN_FITS", "partial/error bound")
        rows.append(dict(request=row, normal=normal, partial=partial))
    custody = certificate(rows, pins=pins)
    # Normal wire forecast 1.5 MiB plus two full source-bounded reports (1+1 MiB) and
    # 256 KiB per-case filesystem/manifest/oracle allowance. Instrumentation
    # failures reserve an additional full 4 MiB quarantine and 3.25 MiB.
    require(all(row["normal"]["financial"]["public_bytes"] <= 1024**2 for row in rows),
        "source-proved full public report fits one MiB without changing its two-MiB cap")
    require(all(max(row["normal"]["wire"]["bounds"]["encoded_bytes"],
        row["normal"]["wire"]["bounds"]["header_bytes"]+row["normal"]["wire"]["bounds"]["archive_bytes"])
        <= 1.5*1024**2 for row in rows), "source-supported normal wire forecast")
    normal_envelope = 15*(3.5*1024**2+256*1024)
    replacement_envelope = 3*(7*1024**2+256*1024)
    overhead = 3*1024**2
    forecast = normal_envelope+replacement_envelope+overhead
    require(forecast <= ALLOCATIONS["N08"][1]*1024**2, "N08 retained forecast")
    require(custody["quarantine_upper_bytes"]+1024**2 < 3.75*1024**2,
        "known financial failure fits replaced normal reservation")
    return dict(requests=roster, source_pins=pins, report_approval=approval(), provenance=provenance,
        traceback=trace, rows=rows, custody=custody,
        forecast=dict(total_bytes=forecast, normal_bytes=normal_envelope,
            instrumentation_replacements_bytes=replacement_envelope, overhead_bytes=overhead,
            allocation_bytes=ALLOCATIONS["N08"][1]*1024**2),
        unknown_errors="UNCERTIFIED_FULL_AVAILABLE_CUSTODY_STOP_NO_ACCOUNT_RETRY",
        all_required_gates_pass=True, financial_calls=0)


def publish(lane, out, n06_tests, n07_tests, architecture):
    pins = verify(lane)["pins"]
    proofs = dict(N06=evidence(n06_tests, pins=pins, tests=N06_TESTS),
        N07=evidence(n07_tests, pins=pins, tests=N07_TESTS),
        architecture=evidence(architecture, pins=pins))
    bound = compose(pins)
    roster = HOME/"request-roster.json"
    if roster.exists():
        require(read(roster) == bound["requests"], "immutable roster unchanged")
    else:
        save(roster, bound["requests"])
    digest = q.digest(roster)
    planned = []
    for stage, status, contents in (("N06", "PASS_COMPLETE_OUTPUT_BOUND", bound),
            ("N07", "PASS_WHOLE_PACKET_SYNTHETIC", dict(requests=bound["requests"], source_pins=pins,
                all_required_gates_pass=True, financial_calls=0))):
        name = "qualification-approved-1mib-"+lane.name+".json"
        row = dict(contents, status=status, request_roster_sha256=digest, executed_proofs=proofs,
            native_authority="CONDITIONAL_FRESH_STAGE_IDENTITY_LIVE_BINDING_REQUIRED")
        admit_publication(stage, row)
        planned.append((stage, name, row))
    for stage, name, row in planned:
        save(HOME/stage/name, row)
        save(HOME/stage/("qualification-selection-successor-"+lane.name+".json"),
            dict(name=name, sha256=q.digest(HOME/stage/name)))
    save(out/"qualification.json", dict(status="PASS_SOURCE_ADMISSION", proofs=proofs,
        forecast=bound["forecast"], request_roster_sha256=digest, financial_calls=0))
    return 0
