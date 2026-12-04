"""Prove the one retained retention-mismatch intent never reached an account."""
import ast
import hashlib

from .night_control import HOME, ROOT, q, read, save
from .requests import build, identity

ORIGINAL = "N08/round-06/commands/g01-literal-score"
CERTIFICATE = "preflight-g01-literal-score.json"
ADAPTER = "src/quantbt/backends/financial_order_adapter.py"
FACTORY = "src/quantbt/endpoint.py"


def require(ok, reason):
    if not ok:
        raise ValueError("zero-account source proof: "+reason)


def certify(out):
    original = HOME/ORIGINAL
    old = read(original/"financial-intent.json")
    seal = read(original.parent.parent/"seal.json")
    worker = "tools/q121_runtime/packet_public/night_native.py"
    copy = read(original.parent.parent/"source"/(hashlib.sha256(worker.encode()).hexdigest()+".json"))
    require(copy["sha256"] == seal["pins"][worker] == hashlib.sha256(copy["utf8"].encode()).hexdigest(),
        "authenticated original worker before-image")
    tree = ast.parse(copy["utf8"])
    owner = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "make_endpoint")
    calls = [node for node in ast.walk(owner) if isinstance(node, ast.Call) and
        isinstance(node.func, ast.Attribute) and node.func.attr == "event_driven"]
    require(len(calls) == 1 and any(item.arg == "profile" and isinstance(item.value, ast.Constant)
        and item.value.value == "audit" for item in calls[0].keywords), "original audit facade profile")
    pins = {name: seal["pins"][name] for name in (ADAPTER, FACTORY, "src/quantbt/core/financial_transport.py")}
    require(all(q.digest(ROOT/name) == value for name, value in pins.items()), "unchanged public core sources")
    factory = ast.parse((ROOT/FACTORY).read_bytes())
    levels = [node for node in ast.walk(factory) if isinstance(node, ast.Assign) and
        any(isinstance(target, ast.Name) and target.id == "level" for target in node.targets) and
        ast.unparse(node.value) ==
        "{NativeEventProfile.RESEARCH: 'compact', NativeEventProfile.OPTIMIZE: 'score', NativeEventProfile.AUDIT: 'audit'}[selected_profile]"]
    require(len(levels) == 1, "exact public profile-to-retention mapping")
    body = ast.parse((ROOT/ADAPTER).read_bytes())
    function = next(node for node in body.body if isinstance(node, ast.FunctionDef) and node.name == "run_native_financial_orders")
    guards = [node for node in function.body if isinstance(node, ast.If) and
        ast.unparse(node.test) == "component.retention != report_level"]
    require(len(guards) == 1 and ast.unparse(guards[0].body[0]) ==
        "raise ValueError('financial_request.retention must match endpoint profile')", "deterministic retention guard")
    call = next(node for node in ast.walk(function) if isinstance(node, ast.Call) and
        isinstance(node.func, ast.Name) and node.func.id == "run_financial_replay")
    require(guards[0].end_lineno < call.lineno, "guard precedes native owner")
    request = build("G01", retention="score")
    require(old["request_sha256"] == identity(request) and old["retention"] == "score", "exact frozen score request")
    require(not (original/"financial-debit.json").exists() and
        read(original/"surface.json")["public_profile"] == "audit", "zero counter and original facade evidence")
    proof = dict(status="PASS_ZERO_ACCOUNT_PREFLIGHT", original=str(original.relative_to(ROOT)),
        original_intent_sha256=q.digest(original/"financial-intent.json"), request_sha256=old["request_sha256"],
        source_pins=pins, source_guard="score != audit before run_financial_replay",
        original_error_record="UNAVAILABLE_MASKED_BY_OLD_PUBLISHER_NOT_RECONSTRUCTED",
        actual_financial_invocations=0, source_command=str(out.relative_to(ROOT)),
        original_fail_preserved=True, account_replacement=False)
    save(out/"zero-account-proof.json", proof)
    save(HOME/"N08"/CERTIFICATE, proof)
    return 0


def verify_zero_account(old):
    proof = read(HOME/"N08"/CERTIFICATE)
    original = ROOT/proof["original"]
    require(proof["status"] == "PASS_ZERO_ACCOUNT_PREFLIGHT" and
        proof["actual_financial_invocations"] == 0 and
        old["request_sha256"] == proof["request_sha256"] and
        (ROOT/old["output"]).parent == original, "exact unused original intent only")
    require(not (original/"financial-debit.json").exists() and
        q.digest(original/"financial-intent.json") == proof["original_intent_sha256"], "unused intent custody")
    require(all(q.digest(ROOT/name) == value for name, value in proof["source_pins"].items()), "preflight source still current")
    require(read(ROOT/proof["source_command"]/"receipt.json")["status"] == "PASS", "executed zero-account proof")
    return proof
