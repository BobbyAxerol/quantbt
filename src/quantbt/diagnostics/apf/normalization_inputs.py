"""Availability, source-revision, scope and FX checks for APF normalization."""
from math import isclose
from bisect import bisect_right

from .contracts import integer, number, text
from .errors import EvidenceError


def revision_reasons(manifest):
    nodes = {r["source_id"]: r for r in manifest["source_revisions"]}
    reasons = []
    if manifest["reconciliation"] != "RECONCILED":
        reasons.append("SOURCE_RECONCILIATION_REQUIRED")
    for node in nodes.values():
        if node["independent"] and node["depends_on"]:
            reasons.append("INDEPENDENT_SOURCE_HAS_DERIVATION:" + node["source_id"])
        if node["kind"] in {"carry", "settlement", "reward"} and not node["independent"] and not node["depends_on"]:
            reasons.append("DERIVED_REVISION_LINK_UNKNOWN:" + node["source_id"])
        for dep in node["depends_on"]:
            source = nodes.get(dep["source_id"])
            if source is None or source["revision"] != dep["revision"]:
                reasons.append("DEPENDENCY_REVISION_MISMATCH:" + node["source_id"])
    # A cycle is not evidence of reconciled derivation.
    visited, active = set(), set()
    for root in nodes:
        stack = [(root, False)]
        while stack:
            key, leaving = stack.pop()
            if leaving:
                active.discard(key)
                visited.add(key)
            elif key in active:
                reasons.append("SOURCE_DEPENDENCY_CYCLE")
            elif key not in visited:
                active.add(key)
                stack.append((key, True))
                stack.extend((dep["source_id"], False) for dep in nodes[key]["depends_on"] if dep["source_id"] in nodes)
    return sorted(set(reasons))


def clock(row):
    return integer(row["time_ns"]), integer(row["sequence"], "sequence", minimum=0)


def reporting_amount(value, rate):
    """Convert a native amount without turning a nonzero value into zero."""
    try:
        converted = number(value * rate)
    except (EvidenceError, OverflowError) as error:
        raise EvidenceError("FX_CONVERSION_NONFINITE") from error
    if converted == 0 and value != 0:
        raise EvidenceError("FX_CONVERSION_UNDERFLOW")
    return converted


def validate_points(rows, manifest):
    required = {"time_ns", "sequence", "available_at_ns", "equity", "status", "segment_id",
                "active_exposure", "event_refs"}
    previous = None
    for row in rows:
        if set(row) != required:
            raise EvidenceError("exact economic_path observation fields required")
        key = clock(row)
        if previous is not None and previous[0] >= key[0]:
            raise EvidenceError("strictly increasing mark times required; use flow sequence at boundaries")
        previous = key
        integer(row["available_at_ns"])
        if row["available_at_ns"] < key[0]:
            raise EvidenceError("valuation availability precedes observation")
        if not manifest["clock"]["start_ns"] <= key[0] <= manifest["clock"]["watermark_ns"]:
            raise EvidenceError("economic_path outside committed coverage")
        if row["status"] not in {"VALID", "MISSING", "STALE", "UNVALUED", "NOT_LISTED"}:
            raise EvidenceError("explicit mark validity required")
        number(row["equity"], nullable=True)
        if row["status"] == "VALID" and row["equity"] is None:
            raise EvidenceError("valid mark needs full economic NAV")
        text(row["segment_id"])
        number(row["active_exposure"], nullable=True)
        if type(row["event_refs"]) is not list:
            raise EvidenceError("explicit event references required")
        for ref in row["event_refs"]:
            text(ref)


class FXView:
    """Backward event-and-knowledge lookup; no future prices or implicit peg."""
    def __init__(self, rows, manifest, plan):
        self.rows, self.native, self.report, self.cutoff = [], manifest["economics"]["native_currency"], plan.reporting_currency, plan.asof_ns
        refs = {r["source_id"]: r for r in manifest["source_revisions"]}
        for row in rows:
            if set(row) != {"time_ns", "available_at_ns", "native_currency", "reporting_currency", "rate", "max_age_ns", "source_id", "revision"}:
                raise EvidenceError("exact FX source/availability/revision fields required")
            integer(row["time_ns"])
            integer(row["available_at_ns"])
            integer(row["max_age_ns"], "FX staleness", minimum=0)
            if number(row["rate"]) <= 0 or row["available_at_ns"] < row["time_ns"]:
                raise EvidenceError("positive, causally available FX required")
            source = refs.get(row["source_id"])
            if source is None or source["kind"] != "fx" or source["revision"] != row["revision"]:
                raise EvidenceError("FX source revision absent from manifest")
            self.rows.append(row)
        self.rows = sorted([r for r in self.rows if r["native_currency"] == self.native
            and r["reporting_currency"] == self.report and r["available_at_ns"] <= self.cutoff],
            key=lambda r: (r["time_ns"],r["available_at_ns"]))
        self.times = [r["time_ns"] for r in self.rows]

    def at(self, time_ns, available_ns):
        """Return the qualified rate and its knowledge clock."""
        if self.native == self.report:
            return 1., available_ns
        # Typical monotone histories resolve in O(log n), without scanning the
        # complete FX tape again for every account mark.
        eligible, latest = [], None
        for i in range(bisect_right(self.times, time_ns)-1, -1, -1):
            row = self.rows[i]
            if latest is not None and (row["time_ns"], row["available_at_ns"]) < latest:
                break
            if row["available_at_ns"] <= min(available_ns, self.cutoff):
                latest = row["time_ns"],row["available_at_ns"]
                eligible.append(row)
        if not eligible:
            raise EvidenceError("FX_MISSING_OR_STALE")
        rates = {r["rate"] for r in eligible if (r["time_ns"], r["available_at_ns"]) == latest}
        if len(rates) != 1:
            raise EvidenceError("FX_REVISION_CONFLICT")
        if any(time_ns-r["time_ns"] > r["max_age_ns"] for r in eligible):
            raise EvidenceError("FX_MISSING_OR_STALE")
        return rates.pop(), latest[1]


def external_amount(flow, manifest):
    fields = {"flow_id", "time_ns", "sequence", "available_at_ns", "kind", "from_scope", "to_scope",
              "quantity", "currency", "pre_equity", "post_equity", "legs", "source_id", "revision"}
    if set(flow) != fields:
        raise EvidenceError("exact flow/scope/boundary/source fields required")
    clock(flow)
    integer(flow["available_at_ns"])
    if flow["available_at_ns"] < flow["time_ns"]:
        raise EvidenceError("flow knowledge precedes event")
    for name in ("flow_id", "from_scope", "to_scope", "currency"):
        text(flow[name])
    quantity = number(flow["quantity"])
    if quantity < 0 or flow["from_scope"] == flow["to_scope"]:
        raise EvidenceError("directed nonnegative flow required")
    if flow["currency"] != manifest["economics"]["native_currency"]:
        raise EvidenceError("FLOW_CURRENCY_REQUIRES_AUTHORITY_VALUATION")
    refs = {r["source_id"]: r for r in manifest["source_revisions"]}
    src = refs.get(flow["source_id"])
    if src is None or src["kind"] != "flow" or src["revision"] != flow["revision"]:
        raise EvidenceError("flow source revision absent")
    members = set(manifest["scope"]["members"]) | {manifest["scope"]["scope_id"]}
    inside_from, inside_to = flow["from_scope"] in members, flow["to_scope"] in members
    if flow["kind"] in {"FUNDING", "FEE", "INTEREST", "REWARD", "PNL", "BORROW_PRINCIPAL"}:
        # These remain in full economic NAV; they are never investor-flow neutralized.
        return 0.
    if flow["kind"] not in {"DEPOSIT", "WITHDRAWAL", "TRANSFER", "ALLOCATION", "RECALL"}:
        raise EvidenceError("FLOW_CLASSIFICATION_UNKNOWN")
    if not inside_from and not inside_to:
        raise EvidenceError("FLOW_OUTSIDE_SCOPE")
    if inside_from and inside_to:
        legs = flow["legs"]
        expected = {flow["from_scope"]: -quantity, flow["to_scope"]: quantity}
        if type(legs) is not list or len(legs) != 2 or any(set(r) != {"scope_id", "amount", "link_id"} for r in legs):
            raise EvidenceError("INTERNAL_TRANSFER_LINKAGE_MISSING")
        if (len({r["link_id"] for r in legs}) != 1 or not all(r["link_id"] for r in legs)
                or len({r["scope_id"] for r in legs}) != 2
                or any(r["scope_id"] not in expected or not isclose(number(r["amount"]), expected[r["scope_id"]], rel_tol=1e-12, abs_tol=0.) for r in legs)):
            raise EvidenceError("INTERNAL_TRANSFER_RECONCILIATION_FAILED")
        return 0.
    if flow["kind"] == "DEPOSIT" and not inside_to or flow["kind"] == "WITHDRAWAL" and not inside_from:
        raise EvidenceError("FLOW_DIRECTION_CONFLICT")
    return quantity if inside_to else -quantity
