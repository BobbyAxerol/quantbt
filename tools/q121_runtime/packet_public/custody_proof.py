"""Finite writer/quarantine composition; unknown failures never become PASS."""
import ast
import hashlib

from ..limited165 import packets
from . import failure_custody
from .requests import ROOT

WITNESS = "docs/upgrades/q121-16-5/NIGHT_PACKET_A_V2_CUSTODY_SOURCE_PROOF.md"
WITNESS_SHA256 = "0edcfe9f4cc9b56f4d85b667475dfe1c880722beb2f37fb0d77d1f8e9a2746c9"
SOURCES = (WITNESS, "tools/q121_runtime/limited165/packets.py",
    "tools/q121_runtime/packet_public/failure_custody.py", "tools/q121_runtime/packet_public/codec_v2.py",
    "tools/q121_runtime/packet_public/codec.py", "tools/q121_runtime/packet_public/night_native.py",
    "tools/q121_runtime/campaign164_store.py")


def need(ok, reason):
    if not ok:
        raise ValueError("custody source proof: "+reason)


def _line(tree, function, statement):
    wanted = ast.dump(ast.parse(statement).body[0])
    owners = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == function]
    need(len(owners) == 1, "unique source function "+function)
    found = [node.lineno for node in ast.walk(owners[0]) if ast.dump(node) == wanted]
    need(len(found) == 1, "exact source statement "+statement)
    return found[0]


def certificate(rows, *, pins):
    need(type(rows) is list and len(rows) == 15, "complete fifteen source components")
    for name in SOURCES:
        path = ROOT/name
        need(name in pins and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == pins[name],
             "immutable source pin "+name)
    need(hashlib.sha256((ROOT/WITNESS).read_bytes()).hexdigest() == WITNESS_SHA256, "reviewed custody witness")
    need((packets.MAX_BYTES, packets.MAX_HEADER, packets.MAX_ARRAYS, failure_custody.MAX_CUSTODY) ==
         (4194304, 262144, 256, 4194304), "unchanged wire and quarantine caps")
    tree = ast.parse((ROOT/SOURCES[1]).read_bytes())
    root = _line(tree, "_encode", 'capture_state["root"] = root')
    header = _line(tree, "_encode", 'capture_state["header"] = header')
    cap = _line(tree, "_encode", '_need(len(header) <= MAX_HEADER, "complete output header exceeds budget")')
    need(root < header < cap, "capture precedes cap assertion")
    intent = _line(tree, "write_packet", "_publish(output, INTENT, intent_raw)")
    encode = _line(tree, "write_packet", '''payloads, specs, native_class, complete = _encode(result, exception, capture_plan,
        proof_kind=provenance["kind"], tree_codec=tree_codec, capture_state=capture_state)''')
    need(intent < encode, "publication intent precedes capture")
    _line(tree, "write_packet", 'failure["failure_custody"] = retain(output, error, capture_state)')
    native = ast.parse((ROOT/SOURCES[5]).read_bytes())
    publish = _line(native, "run", '''packet_manifest = codec_v2.publish(out/"packet", result,
        case=row["case"], request=request, proof_kind="actual_native", exception=error)''')
    saved = _line(native, "run", 'save(out/"packet-manifest-receipt.json", packet_manifest)')
    audited = _line(native, "run", '''money = audit(row["case"], packet, variant=row["variant"],
        retention=row["retention"], request=request)''')
    need(publish < saved < audited, "full custody identity before financial oracle")
    domains = []
    for row in rows:
        need(row["normal"].get("normal_source_certified") is True, "qualified normal source")
        partial = row["partial"]
        need(partial is not None and partial["status"] == "DECLARED_PARTIAL_ERROR_DOMAIN_FITS", "partial/error wire")
        domains.extend((row["normal"]["wire"]["bounds"], partial["bounds"]))
    header = max(row["header_bytes"] for row in domains)
    arrays = max(row["array_count"] for row in domains)
    npy = max(row["expanded_npy_bytes"] for row in domains)
    schema_upper = arrays*512
    diagnostic_upper = 6*(16*(512+512+64+64)+3*512)+2048
    need(schema_upper <= 262144 and diagnostic_upper <= 262144, "finite schema and known guard diagnostics")
    quarantine = npy+arrays*256+98+2*header+2*262144
    need(quarantine <= failure_custody.MAX_CUSTODY, "full uncompressed failure custody")
    return dict(schema="quantbt.packet_a.finite_custody_source.v2", status="PASS_FINITE_CUSTODY_SOURCE",
        witness_sha256=WITNESS_SHA256, quarantine_upper_bytes=quarantine, quarantine_cap_bytes=4194304,
        known_diagnostic_json_upper_bytes=diagnostic_upper, array_schema_upper_bytes=schema_upper,
        allowed_getter_errors=[], allowed_codec_errors=[],
        guard_counterexample="UNCERTIFIED_RETAIN_COMPLETE_AVAILABLE_TREE_STOP",
        unknown_io_oom_interruption="UNCERTIFIED_NO_MUTATION_INFERENCE_NO_ACCOUNT_PASS",
        native_execution_authorized=False)
