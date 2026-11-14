"""Owner-approved finite report policy; legacy serialization stays unchanged."""
import hashlib

from ..campaign164_store import json_bytes
from .requests import ROOT, identity, manifest

SCHEMA = "quantbt.packet_a.financial_json.v2_1mib"
AMENDMENT = "docs/upgrades/q121-16-5/NIGHT_PACKET_A_V2_FINANCIAL_JSON_AMENDMENT.md"
AMENDMENT_SHA256 = "3e9f331c1f768fe03d456c3cf64e45d8e1154fc852485adc1dbe0a9d1bdfcbc9"
FINANCIAL_CAP = 1024**2
PUBLIC_CAP = 2*1024**2


def approval(root=ROOT):
    raw = (root/AMENDMENT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != AMENDMENT_SHA256:
        raise ValueError("Packet A report amendment source changed")
    return dict(schema=SCHEMA, amendment_sha256=AMENDMENT_SHA256,
        financial_json_cap_bytes=FINANCIAL_CAP, public_json_cap_bytes=PUBLIC_CAP,
        native_authorized=False)


def registered(request):
    approval()
    digest = identity(request)
    rows = [row for row in manifest() if row["request_sha256"] == digest]
    if len(rows) != 1:
        raise ValueError("report amendment only covers the fifteen registered requests")
    return rows[0]


def encode(report, *, request, schema):
    if schema != SCHEMA:
        raise ValueError("unknown Packet A financial report contract")
    registered(request)
    raw = json_bytes(report)
    if len(raw) > FINANCIAL_CAP:
        raise ValueError("Packet A full financial JSON exceeds approved one-MiB cap")
    return raw


def full_public_report(result, *, request):
    """The endpoint's complete readable explanation, not the native wire tree.

    Native getters/arrays and both histories are separately retained losslessly
    in the packet. This projection includes the full production summary and
    every metadata field, including all requested business frontiers.
    """
    row = registered(request)
    return dict(schema="quantbt.packet_a.public_explanation.v1", request=row,
        financial_report_contract=approval(), summary=result.summary(), metadata=dict(result.metadata))


def encode_public(report, *, request):
    registered(request)
    raw = json_bytes(report)
    if len(raw) > PUBLIC_CAP:
        raise ValueError("Packet A full public JSON exceeds unchanged two-MiB cap")
    return raw
