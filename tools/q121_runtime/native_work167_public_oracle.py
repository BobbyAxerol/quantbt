"""Cold exact work/monetary oracles; never creates or advances an account."""
from dataclasses import fields
from math import isclose

import numpy as np

from . import qualify as q


def require(condition, reason):
    if not condition:
        raise ValueError("native work public oracle: " + reason)


def work_snapshot(native):
    from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1, read_native_work
    require(set(vars(native.actual_work)) == {field.name for field in fields(NativeWorkSnapshotV1)},
            "full cold scalar work roster")
    return read_native_work(native.actual_work)


def check_retention(native, case):
    if not case.startswith("FACTS_"):
        return
    rows = native.audit_posting_rows
    require(native.posting_count > 0 and native.accepted_operations == 3 and native.duplicate_operations == 1,
            "nonzero posting authority and exact retry/correction operations")
    metadata, counts = np.asarray(native.posting_metadata), np.asarray(native.posting_counts)
    if case == "FACTS_AUDIT":
        require(rows > 0 and metadata.size == rows * 7 and counts.size == rows * 2,
                "audit retains complete posting detail")
    else:
        require(rows == 0 and metadata.size == counts.size == 0,
                "score/compact explicitly omit audit posting detail")


def check(result, expected, *, case):
    native = result.native
    check_retention(native, case)
    work = work_snapshot(native)
    require(native.status == expected["status"], "financial status")
    require((native.nav is None and expected["nav"] is None) or
        native.nav is not None and expected["nav"] is not None and isclose(
            native.nav, expected["nav"], rel_tol=0, abs_tol=1e-9), "independent native NAV")
    keys = np.asarray(native.balance_keys).reshape(-1, 2)
    counts = np.asarray(native.balance_counts).reshape(-1, 7)
    actual = {tuple(map(int, key)): tuple(map(int, row)) for key, row in zip(keys, counts, strict=True)}
    require(set(actual) == {(0, 0), (0, 1)}, "exact declared account/currency rows")
    for currency, total in ((0, expected["cash_total"]), (1, expected["base_total"])):
        row = actual[(0, currency)]
        require(sum(row[:3]) == total and all(value == 0 for value in row[3:]),
                "owned counts separate from borrowing/claims")
        require(all(value >= 0 for value in row[:3]), "nonnegative finite cash buckets")
        if expected["status"] == "COMPLETE":
            require(row[0] == total and row[1:3] == (0, 0), "completed order releases reserves")
    require(np.asarray(native.position_lots).size == 0, "no undeclared derivatives")
    require(work.original_nonzero_fills == expected["fills"], "authoritative original fill count")
    require(work.capture_complete and work.command_status == expected["command_status"], "work applicability/completeness")
    require(work.submitted_commands == expected["commands"], "submitted population")
    for name, value in expected["origins"].items():
        require(getattr(work, name) == value, "disjoint command origin: " + name)
    if native.order_execution is not None:
        order = native.order_execution
        require(order.original_fill_count == expected["fills"], "order authority fill count")
        require(int(np.asarray(order.report_fee_counts).sum()) == expected["fee_count"], "posted per-fill quote fees")
    return dict(status="PASS_INDEPENDENT_AMOUNTS_AND_NATIVE_WORK", balances={
        f"{a}:{c}": list(row) for (a, c), row in actual.items()}, native_work=work.metadata())


def packet(output, result, *, binding, error=None, kind="actual_native"):
    from .limited165.packets import write_packet, read_packet
    manifest = write_packet(output, result, binding=binding,
        provenance=dict(kind=kind, fidelity="REGISTERED_SYNTHETIC_COUNTER_CONTROL_NOT_VENUE"),
        exception=error, failure_custody=True)
    q.save(output.parent / "packet-reference.json", dict(manifest_sha256=manifest["manifest_sha256"]))
    saved = read_packet(output, manifest_sha256=manifest["manifest_sha256"])
    require(saved.manifest["complete_output"] and not saved.result.capture_errors,
            "complete original success/partial packet custody")
    return saved, manifest
