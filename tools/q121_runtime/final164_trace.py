"""U10 cold, independent common-contract comparison of the saved U07 successor.

No runner, endpoint, native import, account replay or output writer lives here.
The graph is authored from request164/u07.py, common.py, the U07 contract and
the prior input-authored u04_u07_literal.py, NOT from decoded report values.
Report IDs start at 1 by execution_v1/state.rs and reports.rs. Financial
operation IDs are compared by first-occurrence/foreign-key relations only;
their raw values remain in the diagnostic. History uses the unchanged account
oracle, plus explicit opening/grid/closing comparisons. Internally allocated
dispatch IDs are never invented as independent expected literals.
"""
from collections.abc import Mapping
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

from .final164_trace_expected import expected_u07
from .final164_trace_projection import project_u07
from .final164_trace_schema import (
    BINDING, CASE, Event, Field, LANE, NOT_ASSERTED, PACKET_SHA256, REASON,
    RISK_FIELDS, ROOT, SCHEMA,
)

_MISSING = object()


def _plain(value):
    if value is _MISSING:
        return "MISSING"
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    if type(value) is float and not math.isfinite(value):
        return repr(value)
    return value


def _equal(actual, field):
    expected = field.expected
    if isinstance(expected, tuple):
        return (type(actual) is tuple and len(actual) == len(expected)
                and all(_equal(a, Field(field.name, e, field.units, field.approximate))
                        for a, e in zip(actual, expected, strict=True)))
    if field.approximate:
        # Exactly the existing pilot164.oracle._near component law, not a new
        # epsilon for integer counts, ticks, clocks, IDs, codes or masks.
        return (type(actual) in (int, float) and math.isfinite(actual)
                and abs(actual - float(expected)) <=
                1e-8 + 1e-12 * max(abs(actual), abs(float(expected))))
    return type(actual) is type(expected) and actual == expected


def compare_streams(actual, expected):
    """Compare in the declared graph order, retaining original order per stream.

    No sorting, best-match search, row dropping or terminal-equality shortcut.
    Callers supply a frozen independent Event tuple. End-of-stream/count fields
    are explicit events in that contract. A prefix includes raw matched rows;
    matched_fields retains the equal part of the first divergent row as well.
    """
    prefix = []
    for event in expected:
        rows = actual.get(event.stream, ())
        row = rows[event.index] if event.index < len(rows) else _MISSING
        matched = {}
        fields = event.fields if row is not _MISSING else (Field("event", event.key, "event"),)
        for field in fields:
            value = row.get(field.name, _MISSING) if row is not _MISSING else _MISSING
            if event.stream == "counts" and field.name in actual:
                value = len(actual[field.name])
            if not _equal(value, field):
                return dict(schema=SCHEMA, status="FAIL_FIRST_DIVERGENCE",
                    matched_prefix=_plain(prefix), first_divergence=dict(
                        event=event.key, stream=event.stream, index=event.index,
                        field=field.name, expected=_plain(field.expected), actual=_plain(value),
                        units=field.units, cause=event.cause,
                        cause_dag="NOT_ASSERTED", expected_clocks=dict(economic_at=event.at,
                            available_at=event.at, received_at=None if event.stream in (
                                "postings", "positions") else event.at),
                        actual_clocks={} if row is _MISSING else _plain({
                            k: row[k] for k in ("sampled_at", "economic_at", "available_at", "received_at")
                            if k in row}),
                        raw_ids={} if row is _MISSING else _plain(row.get("raw_ids", {})),
                        matched_fields=_plain(matched)), not_asserted=dict(NOT_ASSERTED))
            matched[field.name] = value
        prefix.append(dict(event=event.key, stream=event.stream, index=event.index, actual=row))
    return dict(schema=SCHEMA, status="PASS_COMMON_CONTRACT", matched_prefix=_plain(prefix),
                first_divergence=None, not_asserted=dict(NOT_ASSERTED))


def audit_u07(case, result, *, expected=None):
    """Structured comparison first, then unchanged full account/history audit.

    A prior-oracle failure is a separate gate, never a fabricated first-field
    diagnosis of an unexposed internal dispatch. It cannot produce full PASS.
    """
    if case.key != CASE:
        raise ValueError("only the saved U07 main successor is in scope")
    from quantbt.contracts._shared import canonical_json
    from .request164.preflight import validate_case
    if (sha256(case.expected_json.encode()).hexdigest() != BINDING["expected_sha256"]
            or sha256(canonical_json(validate_case(case)).encode()).hexdigest() != BINDING["request_sha256"]):
        raise ValueError("frozen successor input/expectation binding differs")
    contract = expected_u07()
    if expected is not None and expected != contract:
        raise ValueError("the independent U07 contract may not be replaced by observed values")
    report = compare_streams(project_u07(result), contract)
    report["case"] = CASE
    report["asserted_scope"] = dict(
        graph="Ordered 5 reports, 9 wallet postings, 1 position posting, 1 fee row; relative operation joins",
        reports="All exposed report IDs/clocks/keys/codes/sides/quantities/masks/prices/reasons/fee-currency joins",
        terminal="Wallet, positions, reservations, NAV, 8 risk measures/buffers/masks, status/profile/method",
        checkpoints="All 9 independently specified opening/grid/closing states and price provenance",
        event_history="Unchanged independent account oracle over every saved snapshot; not literal internal IDs",
        first_divergence="Declared graph and field order; preserved raw rows and matched prefix")
    report["history_oracle"] = dict(status="NOT_RUN_ON_PRIOR_DIVERGENCE")
    if report["first_divergence"] is not None:
        return report
    from .pilot164.oracle import audit
    try:
        proof = audit(case, result)
    except (ValueError, KeyError, AttributeError, IndexError, TypeError) as exc:
        report["status"] = "FAIL_INDEPENDENT_ACCOUNT_ORACLE"
        report["history_oracle"] = dict(status="FAIL", error=str(exc),
            first_internal_field="NOT_ASSERTED", cause_dag="NOT_ASSERTED")
    else:
        report["status"] = "PASS_COLD_BOUNDED_FULL_COMMON_CONTRACT"
        report["history_oracle"] = proof
    return report


def read_saved_u07(root=ROOT):
    """Read the exact retained packet only when explicitly called by a parent.

    Expectations and typed request hashes are checked before cold decoding.
    No historical execution context is resumed, and no grant is consumed.
    """
    from .pilot164.packet import read_packet
    from .pilot164.u07 import cases

    expected = expected_u07()
    root = Path(root)
    if root.resolve() != ROOT:
        raise ValueError("only the source-bound retained repository packet is admitted")
    case, _, _ = cases()[CASE]
    lane = root / LANE
    output = lane / "commands/case-01"
    entry = lane / "entry.json"
    packet = output / "full-output.json"
    for path, digest in ((entry, BINDING["entry_sha256"]), (packet, PACKET_SHA256)):
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("saved U07 custody differs: " + path.name)
    pins = json.loads(entry.read_text())["source_pins"]
    for name in ("tools/q121_runtime/pilot164/packet.py", "tools/q121_runtime/pilot164/oracle.py",
            "tools/q121_runtime/pilot164/order_oracle.py", "tools/q121_runtime/pilot164/committed_dispatch.py",
            "tests/tools/u04_u07_literal.py"):
        path = root / name
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != pins[name]:
            raise ValueError("unchanged independent oracle/input custody differs: " + name)
    if json.loads((output / "binding.json").read_text()) != BINDING:
        raise ValueError("saved U07 request/expected/wheel binding differs")
    intent = json.loads((lane / "native-session-intents/01.json").read_text())
    if intent["binding"] != BINDING or intent["native_calls"] != 1 or intent["output"] != str(output.relative_to(root)):
        raise ValueError("saved U07 intent join differs")
    result = read_packet(output, store_root=lane / "blobs", binding=BINDING)
    return case, result, expected


def main():
    case, result, expected = read_saved_u07()
    report = audit_u07(case, result, expected=expected)
    print(json.dumps(report, allow_nan=False))
    return 0 if report["status"] == "PASS_COLD_BOUNDED_FULL_COMMON_CONTRACT" else 1


if __name__ == "__main__":
    raise SystemExit(main())
