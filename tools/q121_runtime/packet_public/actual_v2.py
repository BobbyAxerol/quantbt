"""Cold reconciliation of fifteen saved actual outputs; no account calls."""
import numpy as np

from . import codec_v2
from .night_control import HOME, ROOT, q, read, save, native_admission
from .requests import build, manifest
from .ownership import check_prefix


def require(ok, reason):
    if not ok:
        raise ValueError("actual V2 reconciliation: "+reason)


def collect():
    proofs = {}
    for path in sorted((HOME/"N08").glob("round-*/commands/*/financial-intent.json")):
        intent = read(path)
        if not (path.parent/"financial-debit.json").exists():
            from .preflight_v2 import verify_zero_account
            verify_zero_account(intent)
            continue
        require(read(path.parent/"financial-debit.json") == dict(native_invocations=1), "one actual native debit")
        key = tuple(intent[name] for name in ("case", "variant", "retention"))
        require(key not in proofs, "no implicit repeated request")
        out = path.parent
        qualified = out
        if read(out/"receipt.json")["status"] != "PASS":
            recovery = read(HOME/"N08"/("recovery-"+"-".join(key).lower()+".json"))
            selected = ROOT/recovery["result"]
            require(recovery["original"] == str(out.relative_to(ROOT)) and
                selected.is_relative_to(HOME) and not selected.is_symlink() and
                q.digest(selected) == recovery["result_sha256"], "cold recovery custody")
            qualified = selected.parent
            require(read(qualified/"receipt.json")["status"] == "PASS", "successful cold qualification")
        proof = read(qualified/"result.json")
        require(proof["status"] == "PASS_ACTUAL_WHOLE_PACKET_CONTROL" and proof["financial_calls"] == 1,
            "actual complete oracle and ownership")
        request = build(key[0], variant=key[1], retention=key[2])
        identity = read(out/"packet-manifest-receipt.json")["manifest_sha256"]
        packet = codec_v2.read(out/"packet", manifest_sha256=identity, case=key[0], request=request)
        proofs[key] = (packet, proof, dict(path=str(out.relative_to(ROOT)),
            result_sha256=q.digest(qualified/"result.json"), qualification=str(qualified.relative_to(ROOT)),
            packet_manifest_sha256=identity))
    expected = {tuple(row[name] for name in ("case", "variant", "retention")) for row in manifest()}
    require(set(proofs) == expected, "complete unique fifteen-purpose roster")
    return proofs


def reconcile(out):
    native_admission()
    rows = collect()
    prefixes, parity, defaults = [], [], []
    for case in ("G01", "G02", "G03"):
        literal = rows[(case, "literal", "audit")][0].result.native
        future = rows[(case, "future", "audit")][0].result.native
        witnesses = [key for key, value in rows.items() if key[0] == case and
            value[1]["ownership"]["status"] == "PASS_GETTER_CONTAINER_COPY"]
        require(witnesses,
            "nonempty same-case native getter ownership")
        prefixes.append(dict(case=case, **check_prefix(literal.order_execution.report_frontiers,
            future.order_execution.report_frontiers, cutoff=19)))
        for retention in ("score", "compact"):
            other = rows[(case, "literal", retention)][0].result.native
            for name in ("balance_counts", "position_lots", "reservation_resources", "liquidity_counts"):
                require(np.array_equal(getattr(literal, name), getattr(other, name)), "retention account "+name)
            require(literal.nav == other.nav, "retention terminal NAV")
            parity.append(dict(case=case, retention=retention, status="PASS_ACCOUNT_RETENTION_PARITY"))
        default = rows[(case, "default", "audit")][0].result.native
        require(default.order_execution.report_frontiers is None, "legacy default frontiers not requested")
        # Each default has its own fully authored trace and financial oracle;
        # explicit delayed/rejected business responses need not mimic default.
        defaults.append(dict(case=case, status="PASS_DEFAULT_FULL_AUTHORED_TRACE",
            comparison="OWN_CONTRACT_NOT_FALSE_RESPONSE_PARITY"))
    result = dict(schema="quantbt.packet_a.actual_v2.reconciliation.v1", status="PASS_FIFTEEN_ACTUAL_CONTROLS",
        controls=[row[2] for row in rows.values()], financial_invocations=15, new_financial_invocations=0,
        prefixes=prefixes, retention_parity=parity, defaults=defaults,
        qualification_scope="FIXED_MODELED_PACKET_A_NOT_OBSERVED_EXCHANGE_CALIBRATION")
    from .preflight_v2 import CERTIFICATE
    if (HOME/"N08"/CERTIFICATE).exists():
        result["zero_account_preflight"] = dict(path=str((HOME/"N08"/CERTIFICATE).relative_to(ROOT)),
            sha256=q.digest(HOME/"N08"/CERTIFICATE), financial_invocations=0)
    save(out/"actual-reconciliation.json", result)
    save(HOME/"N08/actual-reconciliation.json", result)
    return 0
