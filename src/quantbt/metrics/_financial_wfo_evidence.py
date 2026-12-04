"""Cold evidence checks for the opt-in financial daily scorer, never a ledger."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import math

import numpy as np

from ..contracts._shared import ContractError
from .reporting.flow_units import ExactBoundary
from .reporting.snapshots import immutable_storage

DAY_NS = 86_400_000_000_000


class MissingEvidence(ValueError):
    """Structurally readable evidence cannot certify an exact return."""


def fail(field, message):
    raise ContractError("FINANCIAL_WFO_EVIDENCE_INVALID", field, message)


def array(value, name, dtype, width=None):
    if not isinstance(value, np.ndarray) or np.ma.isMaskedArray(value) or value.dtype != np.dtype(dtype):
        fail(name, f"expected native {np.dtype(dtype)} array")
    if width is None:
        if value.ndim != 1:
            fail(name, "expected a flat native array")
    elif value.ndim != 2 or value.shape[1] != width:
        fail(name, f"expected native rows of width {width}")
    return immutable_storage(np.ascontiguousarray(value))


def timestamps(values, name):
    original = np.asarray(values)
    if original.ndim != 1 or (original.size and original.dtype.kind not in "iu"):
        fail(name, "expected exact UTC nanoseconds")
    if original.size and (int(original.min()) <= -(1 << 63) or int(original.max()) >= 1 << 63):
        fail(name, "timestamp outside usable int64 UTC range")
    return immutable_storage(np.ascontiguousarray(original, dtype=np.int64))


def daily_grid(values, opening_at_ns):
    if type(opening_at_ns) is not int or not -(1 << 63) < opening_at_ns < 1 << 63:
        fail("opening_at_ns", "expected an exact int64 UTC timestamp")
    times = timestamps(values, "expected_grid_times_ns")
    previous = opening_at_ns
    if opening_at_ns % DAY_NS:
        fail("opening_at_ns", "complete UTC days require a midnight opening boundary")
    for at in times:
        if int(at) - previous != DAY_NS:
            fail("expected_grid_times_ns", "expected every consecutive UTC midnight after opening")
        previous = int(at)
    return times


_COLUMNS = {
    "clocks": (np.int64, 4), "identities": (np.uint64, 3),
    "kinds": (np.uint8, None), "nav": (np.float64, None), "valid": (np.bool_, None),
    "flow_counts": (np.uint64, None), "account_offsets": (np.int64, None),
    "account_ids": (np.uint32, None), "account_nav": (np.float64, None),
    "account_valid": (np.bool_, None), "price_offsets": (np.int64, None),
    "price_keys": (np.uint32, 2), "price_clocks": (np.int64, 3),
    "price_revisions": (np.uint64, None), "price_values": (np.float64, None),
}


@dataclass(frozen=True)
class Evidence:
    buffers: dict
    issues: tuple
    flows: np.ndarray
    complete: bool

    @classmethod
    def read(cls, result, accounts):
        history = getattr(result, "observation_history", None)
        if history is None:
            raise MissingEvidence("MISSING_NATIVE_OBSERVATION_HISTORY")
        header = getattr(history, "header", {})
        if not isinstance(header, Mapping):
            fail("observation_history.header", "expected immutable history metadata")
        version = getattr(history, "schema_version", header.get("schema_version"))
        complete = getattr(history, "complete", header.get("complete"))
        issues = getattr(history, "issues", header.get("issues"))
        if type(version) is not int or version != 1 or type(complete) is not bool:
            fail("observation_history", "expected schema 1 and explicit completion status")
        source = getattr(history, "buffers", None)
        if not isinstance(source, Mapping):
            fail("observation_history.buffers", "expected native observation columns")
        buffers = {}
        for name, (dtype, width) in _COLUMNS.items():
            if name not in source:
                raise MissingEvidence("MISSING_OBSERVATION_COLUMN:" + name)
            buffers[name] = array(source[name], name, dtype, width)
        count = len(buffers["nav"])
        for name in ("clocks", "identities", "kinds", "valid", "flow_counts"):
            if len(buffers[name]) != count:
                fail(name, "unaligned observation rows")
        if type(issues) not in (tuple, list) or len(issues) != count:
            fail("issues", "expected one reason tuple per observation")
        if any(type(row) not in (tuple, list) or any(type(s) is not str for s in row) for row in issues):
            fail("issues", "expected explicit native reason strings")
        issues = tuple(tuple(row) for row in issues)
        _validate_rows(buffers, accounts)
        native = getattr(result, "native", None)
        if native is None or not hasattr(native, "capital_flows"):
            raise MissingEvidence("MISSING_NATIVE_CAPITAL_FLOW_BUFFER")
        flows = array(native.capital_flows, "capital_flows", np.int64)
        if flows.size % 6:
            fail("capital_flows", "expected opID/economicAt/from/to/currency/count rows")
        flows = flows.reshape(-1, 6)
        if len(set(map(int, flows[:, 0]))) != len(flows):
            fail("capital_flows", "duplicate native capital operation identity")
        if count and int(buffers["flow_counts"][-1]) != len(flows):
            fail("flow_counts", "terminal counter differs from authoritative capital rows")
        return cls(buffers, issues, flows, complete)

    def reason(self, row):
        if not self.buffers["valid"][row]:
            return "INVALID_NATIVE_NAV:" + (",".join(self.issues[row]) or "UNSPECIFIED_NATIVE_VALUATION")
        if self.issues[row]:
            return "NATIVE_VALUATION_ISSUES:" + ",".join(self.issues[row])
        return None


def _offsets(values, rows, population, name):
    if (len(values) != rows + 1 or values[0] != 0 or values[-1] != population
            or np.any(values[1:] < values[:-1]) or np.any(values < 0)):
        fail(name, "invalid native row offsets")


def _validate_rows(b, accounts):
    n = len(b["nav"])
    clocks = b["clocks"]
    sampled, economic, available, received = clocks.T
    # Exchange observations may be sampled before the client receives them.
    if (np.any(sampled[1:] < sampled[:-1]) or np.any(economic > available)
            or np.any(available > received) or np.any(available > sampled)):
        fail("clocks", "invalid sampled/economic/available/received ordering")
    if np.any(clocks == -(1 << 63)) or np.any(b["kinds"] > 5):
        fail("clocks", "invalid native clock or observation kind")
    boundary = np.isin(b["kinds"], (0, 4, 5))
    if np.any(clocks[boundary, 1:] != clocks[boundary, :1]) or np.any(b["identities"][boundary] != 0):
        fail("clocks", "opening/grid/closing clocks and identities must be native boundaries")
    if (not np.isfinite(b["nav"][b["valid"]]).all()
            or not np.isnan(b["nav"][~b["valid"]]).all()):
        fail("nav", "invalid valuations require NaN, valid valuations must be finite")
    if np.any(b["flow_counts"][1:] < b["flow_counts"][:-1]):
        fail("flow_counts", "capital counters must not decrease")
    _offsets(b["account_offsets"], n, len(b["account_ids"]), "account_offsets")
    if len(b["account_nav"]) != len(b["account_ids"]) or len(b["account_valid"]) != len(b["account_ids"]):
        fail("account_nav", "unaligned native account valuations")
    if (not np.isfinite(b["account_nav"][b["account_valid"]]).all()
            or not np.isnan(b["account_nav"][~b["account_valid"]]).all()):
        fail("account_nav", "account validity and values disagree")
    for row in range(n):
        start, stop = b["account_offsets"][row:row + 2]
        ids = b["account_ids"][start:stop]
        if len(ids) != len(accounts) or set(map(int, ids)) != set(accounts):
            fail("account_ids", "observation scope differs from request accounts")
        if b["valid"][row] and not b["account_valid"][start:stop].all():
            fail("account_valid", "valid aggregate NAV has invalid scoped accounts")
    m = len(b["price_values"])
    _offsets(b["price_offsets"], n, m, "price_offsets")
    if any(len(b[name]) != m for name in ("price_keys", "price_clocks", "price_revisions")):
        fail("prices", "unaligned native price witnesses")
    if (np.any(b["price_keys"][:, 0] > 1) or np.any(b["price_clocks"][:, 2] < 0)
            or not np.isfinite(b["price_values"]).all()):
        fail("prices", "invalid native price witness")


def select_rows(evidence, times, opening_at_ns):
    b = evidence.buffers
    opening = np.flatnonzero(b["kinds"] == 0)
    if len(opening) != 1 or opening[0] != 0 or int(b["clocks"][0, 0]) != opening_at_ns:
        raise MissingEvidence("MISSING_AUTHORITATIVE_OPENING_VALUATION")
    if int(b["flow_counts"][0]) != 0:
        fail("opening", "scope opening must precede its capital flow history")
    selected = []
    for at in times:
        rows = np.flatnonzero((b["kinds"] == 4) & (b["clocks"][:, 0] == at))
        if not len(rows):
            raise MissingEvidence("MISSING_DAILY_GRID:" + str(int(at)))
        if len(rows) != 1:
            fail("grid", "duplicate authoritative daily sample")
        selected.append(int(rows[0]))
    closing = np.flatnonzero(b["kinds"] == 5)
    if len(closing) != 1 or int(closing[0]) != len(b["nav"]) - 1:
        raise MissingEvidence("MISSING_TERMINAL_OBSERVATION")
    if len(times) and int(b["clocks"][closing[0], 0]) != int(times[-1]):
        fail("closing", "native horizon differs from scored daily scope")
    if selected and (b["valid"][selected[-1]] != b["valid"][closing[0]]
                     or b["flow_counts"][selected[-1]] != b["flow_counts"][closing[0]]
                     or b["valid"][closing[0]] and b["nav"][selected[-1]] != b["nav"][closing[0]]):
        fail("closing", "daily terminal sample differs from completed native state")
    return tuple(selected)


def _fx(b, row, currency, reporting):
    if currency == reporting:
        return 1.0
    start, stop = b["price_offsets"][row:row + 2]
    keys = b["price_keys"][start:stop]
    selected = np.flatnonzero((keys[:, 0] == 0) & (keys[:, 1] == currency))
    if not len(selected):
        raise MissingEvidence("MISSING_FLOW_FX_WITNESS")
    if len(selected) != 1:
        fail("price_keys", "duplicate boundary FX witness")
    index = int(start) + int(selected[0])
    economic, available, age = map(int, b["price_clocks"][index])
    at = int(b["clocks"][row, 0])
    value = float(b["price_values"][index])
    if economic > available or available > at or value <= 0 or age and at - economic > age:
        raise MissingEvidence("INELIGIBLE_FLOW_FX_WITNESS")
    return value


def _same_prices(b, before, after):
    a, z = b["price_offsets"][before:before + 2], b["price_offsets"][after:after + 2]
    if any(not np.array_equal(b[name][a[0]:a[1]], b[name][z[0]:z[1]])
           for name in ("price_keys", "price_clocks", "price_revisions", "price_values")):
        fail("prices", "a capital boundary changed valuation witnesses")


def _capital_fee(b, row, operation, request):
    total, seen = 0.0, set()
    for fee in operation.fees:
        if (type(fee) is not tuple or len(fee) != 3
                or any(type(v) is not int for v in fee)):
            fail("capital_fees", "expected currency/count/source identity tuples")
        currency, count, source = fee
        if not 0 <= currency < len(request.currencies) or source < 0 or source in seen:
            fail("capital_fees", "invalid currency or duplicate fee source")
        seen.add(source)
        if count == 0:
            continue
        try:
            quantum = Decimal(request.currencies[currency].quantum)
            if not quantum.is_finite() or quantum <= 0:
                raise ValueError("invalid fee quantum")
            total += float(quantum * count) * _fx(b, row, currency, request.reporting_currency)
        except (InvalidOperation, ValueError, OverflowError) as error:
            if isinstance(error, MissingEvidence):
                raise
            fail("capital_fees", f"invalid exact fee amount: {error}")
    if not math.isfinite(total):
        raise MissingEvidence("FLOW_FEE_NUMERIC_DOMAIN")
    return total


def _static_operation_sources(request):
    carry = any(getattr(request, name) is not None for name in ("carry_bundle", "product_bundle", "order_bundle"))
    operations = {}
    for index, op in enumerate(request.operations):
        source = (0, index) if carry else (op.source_event_id, 0)
        known = operations.setdefault(op.operation_id, (op, source))
        if known[0] != op:
            fail("operations", "conflicting financial source identity")
    return operations


def capital_boundaries(evidence, request, *, operation_sources=None):
    b, flows = evidence.buffers, evidence.flows
    operations = _static_operation_sources(request) if operation_sources is None else operation_sources
    pairs, used_ids = {}, set()
    for before in np.flatnonzero(b["kinds"] == 2):
        before, after = int(before), int(before) + 1
        if after >= len(b["nav"]) or b["kinds"][after] != 3:
            raise MissingEvidence("MISSING_EXACT_POST_FLOW_VALUATION")
        ordinal = int(b["flow_counts"][before])
        if ordinal >= len(flows) or int(b["flow_counts"][after]) != ordinal + 1 or ordinal in used_ids:
            fail("flow_counts", "pre/post boundaries do not bind exactly one capital row")
        used_ids.add(ordinal)
        op_id, economic, source, destination, currency, count = map(int, flows[ordinal])
        if count <= 0 or source == destination or source < -1 or destination < -1:
            fail("capital_flows", "invalid capital endpoints or count")
        if any(account != -1 and account not in request.accounts for account in (source, destination)):
            fail("capital_flows", "capital flow is outside the complete declared scope")
        if not 0 <= currency < len(request.currencies):
            fail("capital_flows", "unknown capital currency")
        if op_id not in operations:
            raise MissingEvidence("CAPITAL_FLOW_SOURCE_OPERATION_UNAVAILABLE")
        op, source_clock = operations[op_id]
        if (op.kind != "capital" or op.payload != (source, destination, currency, count)
                or op.economic_at != economic or op.revision != 0):
            fail("capital_flows", "capital row disagrees with its financial source operation")
        expected_identity = (op_id, *source_clock)
        expected_clock = (op.available_at, op.economic_at, op.available_at, op.available_at)
        if (tuple(map(int, b["identities"][before])) != expected_identity
                or not np.array_equal(b["identities"][before], b["identities"][after])
                or tuple(map(int, b["clocks"][before])) != expected_clock
                or not np.array_equal(b["clocks"][before], b["clocks"][after])):
            fail("capital_flows", "capital operation identity/source/clock binding failed")
        if evidence.reason(before) or evidence.reason(after):
            raise MissingEvidence("INVALID_FLOW_BOUNDARY_VALUATION")
        _same_prices(b, before, after)
        fx = _fx(b, before, currency, request.reporting_currency)
        if fx != _fx(b, after, currency, request.reporting_currency):
            fail("capital_flows", "boundary FX changed during a capital event")
        try:
            quantum = Decimal(request.currencies[currency].quantum)
            if not quantum.is_finite() or quantum <= 0:
                raise ValueError("invalid quantum")
            amount = float(quantum * count) * fx
        except (InvalidOperation, ValueError, OverflowError) as error:
            fail("capital_flows", f"invalid exact currency quantum: {error}")
        if not math.isfinite(amount) or amount <= 0:
            raise MissingEvidence("FLOW_NUMERIC_DOMAIN")
        external = amount if source == -1 else -amount if destination == -1 else 0.0
        pre, post = float(b["nav"][before]), float(b["nav"][after])
        fee = _capital_fee(b, before, op, request)
        if fee == 0:
            pairs[after] = (ExactBoundary(pre, post, external),)
        else:
            capital_nav = pre + external
            if not math.isfinite(capital_nav) or not math.isclose(post, capital_nav-fee, rel_tol=1e-12, abs_tol=0.):
                raise MissingEvidence("FLOW_FEE_RECONCILIATION_FAILED")
            # Native stages capital first, then fees. Only unitization uses the
            # known capital component; physical marks remain native pre/post.
            pairs[after] = (ExactBoundary(pre, capital_nav, external),
                ExactBoundary(capital_nav, post, 0.0, investment_event=True))
    posts = set(map(int, np.flatnonzero(b["kinds"] == 3)))
    if posts != set(pairs) or used_ids != set(range(len(flows))):
        raise MissingEvidence("MISSING_EXACT_CAPITAL_FLOW_BOUNDARIES")
    for row in range(1, len(b["nav"])):
        change = int(b["flow_counts"][row]) - int(b["flow_counts"][row - 1])
        if change != int(row in pairs):
            fail("flow_counts", "capital counter changed without its bound post-flow observation")
    return pairs
