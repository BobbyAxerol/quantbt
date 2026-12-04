"""Source-only wire contributions, exported before any capture admission."""
import gzip
import hashlib
import json
import os

from .wire_schema import measure
from .wire_pretty import pretty_upper

LIMITS = dict(depth=24, array_count=256, array_bytes=4*1024**2,
              expanded_npy_bytes=4*1024**2, header_bytes=256*1024,
              archive_plus_header_bytes=4*1024**2, encoded_bytes=4*1024**2)


def breakdown(proof):
    plan = proof.capture_plan
    wire = plan.preflight()
    values = dict(wire)
    row = measure(plan.root)
    values["depth"] = None if row is None else row[5]
    values["archive_plus_header_bytes"] = (wire.get("archive_bytes", 0) + wire.get("header_bytes", 0)
                                                 if row is not None else None)
    constraints = {name: dict(value=values.get(name), limit=cap,
        fits=values.get(name) is not None and values[name] <= cap) for name, cap in LIMITS.items()}
    fields = []
    depth = 0 if row is None else row[5]

    def visit(node, path, level=0):
        current = measure(node, level)
        fields.append([path, node.kind, node.maximum,
            None if current is None else current[0],
            None if current is None else current[1],
            None if current is None else current[0] + current[1]*(2*depth+8),
            None if current is None else current[2],
            None if current is None else current[3],
            None if current is None else current[4],
            None if current is None else pretty_upper(node)])
        for name, child in node.fields:
            visit(child, path+"."+name, level+1)
        # A list item is a symbolic domain; its parent row includes multiplicity.
        if node.item is not None:
            visit(node.item, path+"[]", level+1)
    visit(plan.root, "root")
    return dict(case_id=proof.case_id, request_sha256=proof.request_sha256,
        status=wire["status"], constraints=constraints, wire=wire,
        failed_constraints=[name for name, check in constraints.items() if not check["fits"]],
        field_columns=["path", "kind", "maximum", "compact_json_upper", "nodes", "coarse_header_contribution",
                       "array_bytes", "expanded_npy_bytes", "array_count", "standalone_indent2_upper"],
        fields=fields, field_rows_overlap="Nested rows overlap; only siblings are additive; list [] row is per item",
        actual_output_measured=False, native_execution_authorized=False)


def publish(path, value):
    raw = json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()
    compressed = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(compressed)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(path=path.name, raw_bytes=len(raw), gzip_bytes=len(compressed),
                sha256=hashlib.sha256(compressed).hexdigest(), raw_sha256=hashlib.sha256(raw).hexdigest())


def export(lane, *, certificates=False):
    from .combined_closure import plan_for
    from .combined_requests import CASES, build
    proofs = [plan_for(build(case), case_id=case) for case in CASES]
    data = [breakdown(proof) for proof in proofs]
    ref = publish(lane/"diagnostic/bounds.json.gz", dict(
        schema="quantbt.q121165.source_bound_breakdown.v1", cases=data,
        source_pins="entry.json authenticated predecessor plus reviewed delta"))
    result = dict(status="DIAGNOSIS_COMPLETE_NOT_QUALIFICATION", artifact=ref,
        cases=[dict(case_id=row["case_id"], status=row["status"],
                    failed_constraints=row["failed_constraints"], wire=row["wire"]) for row in data],
        capture_attempted=False, native_execution_authorized=False)
    if certificates:
        result["provisional_certificates"] = [proof.certificate() for proof in proofs]
        result["certificate_qualification"] = "SOURCE_DOMAIN_ONLY_TESTS_PENDING"
    return result
