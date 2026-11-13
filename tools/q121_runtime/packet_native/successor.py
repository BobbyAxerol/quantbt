"""Approved one-assert fixture recovery; prior PASS nodes remain explicit reuse."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import time

from .. import qualify as q
from ..owner import runtime_owner
from .context import Context, resources
from .register import verify_absolute

RUST_TEST = "rust/crates/quantbt-engine/src/orders/algorithms_v1/tests.rs"
FAILED = "orders::algorithms_v1::tests::expired_stop_report_preserves_working_tp_and_unfilled_protection_obligation"
OLD = b"    assert_eq!(out.pending_protection_lots, 6);"
NEW = (b"    assert_eq!(out.pending_protection_lots, 10);\n"
       b"    assert_eq!(out.open_protection_lots - out.exit_committed_lots, 6);")
CHANGED = (RUST_TEST,*["tools/q121_runtime/packet_native/"+name+".py"
                       for name in ("context","register","run","worker","cleanup")])


def unit_reuse(text):
    rows = re.findall(r"^test (\S+) \.\.\. (ok|FAILED)$",text,re.M)
    passed = sorted(name for name,status in rows if status == "ok")
    failed = [name for name,status in rows if status == "FAILED"]
    if (len(passed) != len(set(passed)) or len(passed) != 476 or failed != [FAILED]
            or "test result: FAILED. 476 passed; 1 failed; 0 ignored;" not in text):
        raise ValueError("exact retained engine unit roster required")
    return passed


def fixture_delta(before,after):
    if before.count(OLD) != 1 or after != before.replace(OLD,NEW):
        raise ValueError("only approved pending10/free6 assertion recovery allowed")


def seal(context):
    if context.generation != "fixture-successor" or context.lane.exists():
        raise ValueError("fresh registered fixture successor required")
    prior = context.phase/"packet-a-native-qualification-01"
    old = json.loads((prior/"seal.json").read_bytes())
    pins = dict(old["pins"])
    for name,expected in pins.items():
        path = prior/"source-before-successor"/name.split("/")[-1] if name in CHANGED else context.root/name
        if q.digest(path) != expected:
            raise ValueError("retained source/evidence changed: " + name)
    fixture_delta((prior/"source-before-successor/tests.rs").read_bytes(),(context.root/RUST_TEST).read_bytes())
    log = prior/"commands/rust-engine/command.log"
    receipt = json.loads(log.with_name("receipt.json").read_bytes())
    if receipt["exit_code"] != 101 or not receipt["source_unchanged"] or q.digest(log) != receipt["log_sha256"]:
        raise ValueError("retained failed engine receipt required")
    passed = unit_reuse(log.read_text())
    integration = sorted(path.stem for path in (context.root/"rust/crates/quantbt-engine/tests").glob("*.rs"))
    if not integration:
        raise ValueError("real integration targets required")
    costs = [json.loads(path.read_bytes()) for path in prior.glob("commands/*/receipt.json")]
    if len(costs) != 3 or sum(value["status"] != "PASS" for value in costs) != 1:
        raise ValueError("exact G0/toolchain/G1 predecessor ledger required")
    if time.time()+60 >= context.grant()["deadline"]:
        raise ValueError("original deadline expired")
    with runtime_owner(context.root/".maturin/q121-runtime-owner.lock",phase="Packet-A-fixture-successor",
                       command="seal approved successor without retrying PASS nodes"):
        context.lane.mkdir()
        q.save(context.lane/"reuse.json",dict(passed_unit_nodes=passed,failed_unit_node=FAILED,
            integration_targets=integration,reused_unit_passes=476,old_log_sha256=q.digest(log)))
        extras = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
            "tools/q121_runtime/packet_native",*context.tests,
            "docs/upgrades/q121-16-5/PACKET_A_NATIVE_FIXTURE_SUCCESSOR_REGISTRATION.md"],cwd=context.root).decode().split("\0")
        for name in {*filter(None,extras),*CHANGED}:
            pins[name] = q.digest(context.root/name)
        for path in prior.rglob("*"):
            if path.is_file():
                pins[str(path.relative_to(context.root))] = q.digest(path)
        pins[str((context.lane/"reuse.json").relative_to(context.root))] = q.digest(context.lane/"reuse.json")
        test_functions = {name:[node.name for node in ast.parse((context.root/name).read_text()).body
            if isinstance(node,ast.FunctionDef) and node.name.startswith("test_")] for name in context.tests}
        value = dict(old,pins=pins,commands={name:context.command(name) for name in context.order},
            tests=list(context.tests),test_functions=test_functions,prior_failed_seal_sha256=q.digest(prior/"seal.json"),
            predecessor_actual_command_seconds=sum(value["wall_seconds"] for value in costs),
            corrected_rust_function=FAILED.split("::")[-1],reused_engine_unit_passes=476,
            approved_source_deltas={name:dict(previous=old["pins"][name],current=q.digest(context.root/name))
                                    for name in CHANGED},resources=resources(context,entry=True,full=True))
        q.save(context.lane/"seal.json",value)
        verify_absolute(context)
    return dict(status="SEALED_FIXTURE_SUCCESSOR",pins=len(pins),reused_unit_passes=476,
                integration_targets=len(integration),deadline=context.grant()["deadline"])
