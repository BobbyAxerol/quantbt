"""Independent literal financial controls, not an execution simulator."""
from dataclasses import dataclass
from math import isclose

from .controller_controls import COUNT, HOUR, MS


@dataclass(frozen=True)
class Golden:
    usd_available: int
    usd_receivable: int
    position_lots: int
    fees_count: int
    realized_count: int
    fills: tuple
    residual: bool = False


GOLDENS = {
    "paid_open": Golden(100_096_000_000, 0, 1000, 4_000_000, 0,
        ((HOUR + 2 * MS, "ENTRY", 1000, 1000),)),
    "unpaid_open": Golden(0, 100_100_000_000, 0, 0, 0, ()),
    "insufficient_open": Golden(10_000, 100_099_990_000, 0, 0, 0, ()),
    "dual_touch": Golden(99_092_400_000, 0, 0, 7_600_000, -1_000_000_000,
        ((HOUR + 2 * MS, "ENTRY", 1000, 1000), (2 * HOUR + MS, "STOP", 1000, 0))),
    "partial_reversal": Golden(100_095_920_000, 0, 980, 4_080_000, 0,
        ((HOUR + 2 * MS, "ENTRY", 1000, 1000),
         (2 * HOUR + 2 * MS, "REVERSAL_EXIT", 20, 980))),
    "residual_exit": Golden(99_895_280_000, 0, 0, 4_720_000, -200_000_000,
        ((HOUR + 2 * MS, "ENTRY", 600, 600), (2 * HOUR + MS, "STOP", 200, 400),
         (2 * HOUR + 2 * MS, "RESIDUAL_EXIT", 400, 0))),
}


def _array(value, width, kind):
    import numpy as np
    if type(value) is not np.ndarray or value.ndim != 1 or value.dtype.kind not in kind or value.size % width:
        raise ValueError("exact one-dimensional typed output and complete row width required")
    return value.reshape(-1, width)


def audit_money(name, native):
    """Check all balance buckets/posting chains and literal controller fills.

    This consumes a cold output, never assigns balances or manufactures a fill.
    Whole-packet capture/origin/ownership remain independent required gates.
    """
    expected = GOLDENS[name]
    keys, counts = _array(native.balance_keys, 2, "u"), _array(native.balance_counts, 7, "i")
    if len(keys) != len(counts) or len({tuple(k) for k in keys}) != len(keys):
        raise ValueError("balance key cardinality/uniqueness")
    balances = {tuple(map(int, k)): tuple(map(int, v)) for k, v in zip(keys, counts)}
    target = {(0, 0): (1_900_000_000_000, 0, 0, 0, 0, 0, 0),
              (0, 2): (expected.usd_available, 0, 0, 0, 0, expected.usd_receivable, 0)}
    if any(any(v) for k, v in balances.items() if k not in target) or any(balances.get(k) != v for k, v in target.items()):
        raise ValueError("literal native-currency buckets differ")
    metadata, changes = _array(native.posting_metadata, 7, "i"), _array(native.posting_counts, 2, "i")
    if len(metadata) != len(changes) or len(metadata) != native.audit_posting_rows or not len(metadata):
        raise ValueError("complete audit posting rows required")
    state = {(0, 0): [20_000 * COUNT, 0, 0, 0, 0, 0, 0]}
    for row, (before, after) in zip(metadata, changes):
        _, _, economic, available, account, currency, bucket = map(int, row)
        if not 0 <= bucket < 7 or economic > available:
            raise ValueError("posting bucket/clock")
        fields = state.setdefault((account, currency), [0] * 7)
        if fields[bucket] != before:
            raise ValueError("posting chain discontinuity")
        fields[bucket] = int(after)
    if {k: tuple(v) for k, v in state.items() if any(v)} != {k: v for k, v in balances.items() if any(v)}:
        raise ValueError("postings do not reconcile to terminal balances")
    pkeys, lots = _array(native.position_keys, 2, "u"), _array(native.position_lots, 1, "i")
    realized = _array(native.position_realized_counts, 1, "i")
    if len(pkeys) != len(lots) or len(pkeys) != len(realized) or len({tuple(k) for k in pkeys}) != len(pkeys):
        raise ValueError("position cardinality/uniqueness")
    positions = {tuple(map(int, k)): int(v[0]) for k, v in zip(pkeys, lots)}
    if positions.get((0, 1), 0) != expected.position_lots or any(v for k, v in positions.items() if k != (0, 1)):
        raise ValueError("TA/carry position ownership or actual lots differ")
    if sum(int(v[0]) for v in realized) != expected.realized_count:
        raise ValueError("literal realized PnL differs")
    report = native.bar_controller
    if (report["actual_position_lots"] != expected.position_lots or report["audit_dropped"] != 0
            or report["audit_detail_status"] != "AVAILABLE" or report["residual_exit_latched"] != expected.residual):
        raise ValueError("controller terminal/audit availability differs")
    actual = tuple((r["committed_at"], r["reason"], r["actual_fill_lots"], r["actual_position_lots"])
                   for r in report["audit"] if r["status"] == "IOC_COMMITTED")
    if actual != expected.fills:
        raise ValueError("literal actual-fill clocks/quantities differ")
    if not expected.fills and not any(r["status"] == "IOC_NO_FILL" and r["reason"] == "ENTRY"
            and r["committed_at"] == HOUR + 2 * MS for r in report["audit"]):
        raise ValueError("missing actual unpaid/insufficient USD attempt")
    if name == "dual_touch" and not any(r["status"] == "IOC_COMMITTED"
            and r["reason"] == "STOP" and r["ambiguous"] is True for r in report["audit"]):
        raise ValueError("dual-touch must retain stop-first ambiguity")
    for row in report["audit"]:
        if row["status"] == "IOC_COMMITTED" and row["reason"] == "ENTRY":
            if row["stop_ticks"] != 9000 or row["take_ticks"] != 12000 or row["average_entry"] != 100.:
                raise ValueError("actual entry protection differs")
    nav = 19019. + (expected.usd_available + expected.usd_receivable) / COUNT
    if native.nav is None or not isclose(native.nav, nav, rel_tol=0, abs_tol=1e-7):
        raise ValueError("independent USD NAV differs")
    return dict(status="PASS_LITERAL_COLD_MONEY", scope="supplied_packet_not_native_execution",
                fees_count=expected.fees_count, realized_count=expected.realized_count, nav=nav)
