"""Certify a complete saved control without rerunning its native account."""
from . import codec_v2
from .night_control import HOME, ROOT, q, read, save
from .requests import build, manifest
from .report_contract import SCHEMA, encode, encode_public
from .n07_audit import audit


def recover(out, key):
    rows = [row for row in manifest() if key == "-".join(row[k] for k in ("case", "variant", "retention"))]
    if len(rows) != 1:
        raise ValueError("one frozen cold recovery request")
    row = rows[0]
    attempts = [path.parent for path in (HOME/"N08").glob("round-*/commands/*/financial-intent.json")
        if read(path)["request_sha256"] == row["request_sha256"]]
    if len(attempts) != 1:
        raise ValueError("one original account; no implicit rerun")
    old = attempts[0]
    if read(old/"financial-debit.json") != dict(native_invocations=1):
        raise ValueError("one original native invocation")
    identity = read(old/"packet-manifest-receipt.json")["manifest_sha256"]
    request = build(row["case"], variant=row["variant"], retention=row["retention"])
    packet = codec_v2.read(old/"packet", manifest_sha256=identity, case=row["case"], request=request)
    if packet.manifest["provenance"]["kind"] != "actual_native":
        raise ValueError("actual native packet required for cold recovery")
    financial, public = read(old/"financial-report.json"), read(old/"public-report.json")
    encode(financial, request=request, schema=SCHEMA)
    encode_public(public, request=request)
    if financial != public:
        raise ValueError("saved full public financial projection")
    proof = dict(status="PASS_ACTUAL_WHOLE_PACKET_CONTROL", request=row, financial_calls=1,
        new_financial_invocations=0, original=str(old.relative_to(ROOT)),
        original_receipt_sha256=q.digest(old/"receipt.json"), packet_manifest_sha256=identity,
        money=audit(row["case"], packet, variant=row["variant"], retention=row["retention"], request=request),
        ownership=dict(status="NOT_REACHED_ORIGINAL_PROCESS", required_witness="remaining same-case same-class control"),
        financial_json_bytes=len((old/"financial-report.json").read_bytes()),
        public_json_bytes=len((old/"public-report.json").read_bytes()))
    save(out/"result.json", proof)
    save(HOME/"N08"/("recovery-"+key.lower()+".json"),
        dict(original=proof["original"], result=str((out/"result.json").relative_to(ROOT)),
            result_sha256=q.digest(out/"result.json")))
    return 0
