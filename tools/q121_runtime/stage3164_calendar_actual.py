"""Bounded cold calendar reconciliation of supplied actual-shaped outputs.

No matching, scheduling, strategy invocation or native import occurs here.
The caller owns request/source custody and packet decoding. Only the sealed
Stage 3 pre-expiry linear calendar is supported, not expiry or claims. Request
quantities bound fills; only original Filled reports supply economic deltas.
Posting continuity is structural and is never the source of expected PnL.
"""
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

import numpy as np

from .family164_oracle import _check_prices, _near, _pairs, _price, _require, _slice
from .spot164_math import Currency
from .stage2164_native_oracle import PostingChain
from .stage3164_linear_math import LinearFill, LinearPosition, apply_fill, unrealized

__all__ = ("audit", "UnsupportedCalendarPath")

Q = 100_000_000
SETUP = 1 << 56
INTERNAL = 1 << 63
COIN = Currency("USDC", "0.00000001")
TERMS = dict(quantity_quantum="0.001", price_quantum="0.25", multiplier="1",
             currency=COIN, fee_rate="0.0004")


class UnsupportedCalendarPath(ValueError):
    """Not the registered definition-only, flat-opening calendar contract."""


def _support(condition, message):
    if not condition:
        raise UnsupportedCalendarPath(message)


def _rows(owner, name, width=1, kind="iu"):
    value = owner[name] if isinstance(owner, Mapping) else getattr(owner, name)
    array = np.asarray(value)
    if (value is None or np.ma.isMaskedArray(value) or array.dtype.kind not in kind
            or array.size > 1_000_000 or array.ndim not in (1, 2)
            or array.size % width or array.ndim == 2 and array.shape[1] != width):
        raise ValueError("missing, oversized or malformed " + name)
    return array.reshape(-1) if width == 1 else array.reshape(-1, width)


def _contract(request, native):
    _support(request.accounts == (0,) and request.reporting_currency == 0
             and len(request.currencies) == 1 and len(request.instruments) == 2
             and not request.operations and not request.opening_positions
             and not request.opening_reservations and not request.opening_transfer_claims
             and request.opening_balances == ((0, 0, (20_000 * Q, 0, 0, 0, 0, 0, 0)),)
             and request.retention == "audit" and request.admission == "model_proposal",
             "flat 20000 USDC account-0 opening and audit model proposal required")
    c = request.currencies[0]
    _support(c.quantum == "0.00000001" and c.rounding == "half_even"
             and c.principal_limit == 0, "USDC counts/rounding/zero-credit differ")
    _support(all((i.settlement, i.quantity_quantum, i.multiplier, i.product, i.price_domain)
                 == (0, "0.001", "1", "linear", "positive") for i in request.instruments),
             "two multiplier-one linear ETH positions required")
    plan, b = request.observation_plan, request.order_bundle
    _support(plan is not None and plan.capture_events and b is not None
             and plan.opening_at == b.started_at <= request.as_of
             and not b.scheduled_commands and not b.recorded_reports and not b.fee_profiles
             and not b.definition_events and b.algorithm_bundle is None
             and b.liquidity_bundle is None and b.risk_observation_plan is None,
             "complete bounded calendar capture without alternate execution inputs required")
    _support(len(b.instruments) == 2 and tuple(i.symbol for i in b.instruments) == (0, 1),
             "unique ordered near/far symbol bindings required")
    for symbol, i in enumerate(b.instruments):
        _support((i.kind, i.instrument, i.quantity_quantum, i.price_quantum, i.minimum_lots)
                 == ("position", symbol, "0.001", "0.25", 1)
                 and len(i.taker_fees) == 1 and i.maker_fees == i.taker_fees,
                 "calendar binding or fee roster differs")
        f = i.taker_fees[0]
        _support((f.currency, f.basis, f.rate, f.minimum_count)
                 == (0, "quote_notional", "0.0004", 0), "registered per-fill USDC tariff required")
    products = request.product_bundle
    _support(products is not None and len(products.events) == 2, "two actual dated definitions required")
    for symbol, e in enumerate(products.events):
        p = e.profile
        _support(e.kind == "definition" and not e.payload and p is not None
                 and (p.instrument, p.kind, p.quote_currency, p.settlement_currency)
                 == (symbol, "linear_future", 0, 0)
                 and e.economic_at == e.available_at == b.started_at
                 and request.as_of < p.last_trade <= p.expires_at
                 and p.fixing_start <= p.fixing_end <= p.expires_at <= p.earliest_payment,
                 "definition-only pre-expiry product convention required")
    _support(products.events[0].profile.expires_at < products.events[1].profile.expires_at,
             "distinct ordered expiries required")
    _support(len(request.fx) == 1 and request.fx[0] is not None
             and Fraction(str(request.fx[0].value)) == 1
             and len(request.marks) == 2 and all(p is not None for p in request.marks),
             "one USDC self-FX and two original marks required")
    carry = request.carry_bundle
    _support(carry is not None and len(carry.events) == 2
             and all(e.kind == "mark" and len(e.payload) == 2 and e.payload[1] >= 0
                     and Fraction(e.reference) > 0 for e in carry.events)
             and tuple(e.payload[0] for e in carry.events) == (0, 1),
             "two original mark updates only; no funding/debt/flows")
    packages = b.package_bundle
    _support(packages is not None and len(packages.plans) == len(packages.risk_updates) == 1
             and not packages.quotes and not packages.hedge_updates,
             "one primary package and one explicit risk update required")
    p = packages.plans[0]
    _support(p.account == 0 and p.locus == "native" and p.policy == "concurrent"
             and p.maximum_attempts == 1 and len(p.nodes) == 1
             and p.hedge is None and not p.risk_recovery and p.recovery_policy == "abandon",
             "single-attempt native primary package without recovery required")
    node = p.nodes[0]
    _support(hasattr(node, "command") and node.node_id == 101 and not node.after
             and node.resource is None and not node.recovery, "native primary node 101 required")
    c = node.command
    _support((c.task_id, c.account, c.symbol, c.side, c.action, c.style, c.tif,
              c.demand_unit, c.revision_id) == (101, 0, 0, 1, "place", "market", "ioc", "lots", 1)
             and not c.reduce_only and not c.post_only and c.demand_count > 0,
             "registered native primary command required")
    _support(len(b.decision_times) == 4 and b.decision_times[0] == b.started_at
             and b.decision_times[1] == p.starts_at == node.not_before
             and b.decision_times[1] < b.decision_times[2] < b.decision_times[3] == request.as_of
             and p.deadline_at == request.as_of, "registered entry/unwind/closing clocks required")
    for name in ("capital_flows", "transfer_claims", "product_pending_claims"):
        _require(_rows(native, name, kind="i").size == 0, "unexpected flow/transfer/product claim")
    _require(not native.carry_pending_events and not native.carry_rejected and not native.carry_shortfalls,
             "pending/rejected/shortfall carry outside pre-expiry scope")
    return b, c.demand_count


@dataclass(frozen=True, slots=True)
class _Fill:
    identity: int
    task: int
    economic: int
    available: int
    received: int
    fill: LinearFill


def _fills(native, request, maximum):
    order, b = native.order_execution, request.order_bundle
    _require(order is not None and order.reports_available and order.correction_count == 0,
             "complete original report audit required")
    widths = dict(report_ids=6, report_keys=2, report_times=3, report_codes=2, report_quantities=5)
    a = {name: _rows(order, name, width, "i" if name in ("report_times", "report_quantities") else "iu")
         for name, width in widths.items()}
    for name in ("report_sides", "report_fill_delta_lots", "report_fill_price_ticks"):
        a[name] = _rows(order, name, kind="i")
    masks = {name: _rows(order, name + "_valid", width, "b") for name, width in (
        ("report_ids", 6), ("report_keys", 2), ("report_codes", 2), ("report_quantities", 5),
        ("report_sides", 1))}
    masks["report_fill_price_ticks"] = _rows(order, "report_fill_price_valid", kind="b")
    n = len(a["report_ids"])
    _require(n <= 4096 and all(len(v) == n for v in (*a.values(), *masks.values())),
             "report lengths/capacity differ")
    for name, mask in masks.items():
        _require(np.all(a[name][~mask] == 0), "masked report field is not canonical zero")
    identifiers = tuple(map(int, a["report_ids"][:, 0]))
    _require(all(masks["report_ids"][:, 0]) and all(masks["report_codes"][:, 0])
             and len(set(identifiers)) == n and all(0 < k < INTERNAL for k in identifiers),
             "duplicate/masked/out-of-range report identity")
    fees = defaultdict(list)
    fids, currencies, counts = (_rows(order, name, kind="i" if name == "report_fee_counts" else "iu")
                               for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts"))
    _require(len(fids) == len(currencies) == len(counts) <= 4096, "fee lengths/capacity differ")
    for identity, currency, count in zip(fids, currencies, counts, strict=True):
        _require(int(identity) in identifiers and int(currency) == 0 and count >= 0,
                 "orphan, negative or undeclared fee row")
        fees[int(identity)].append((int(currency), int(count)))
    rows, cumulative, consumed, actual_lots = [], defaultdict(int), defaultdict(int), defaultdict(int)
    entry, exit_at = b.decision_times[1:3]
    primary = b.package_bundle.plans[0]
    for i, identity in enumerate(identifiers):
        kind, role = map(int, a["report_codes"][i])
        _require(kind in (0, 1, 2, 3, 7, 10) and all(masks["report_quantities"][i])
                 and np.all(a["report_quantities"][i] >= 0),
                 "correction/reconciliation/amend or masked/negative audit quantities")
        _require(all(masks["report_ids"][i, [0, 1, 3, 4]]), "masked required audit report identity")
        order_key = int(a["report_ids"][i, 1])
        delta = int(a["report_fill_delta_lots"][i])
        if kind == 3:
            _require(delta > 0, "original fill must have positive lot delta")
            actual_lots[order_key] += delta
        _require(int(a["report_quantities"][i, 4]) == actual_lots[order_key]
                 and int(a["report_quantities"][i, 1]) == actual_lots[order_key],
                 "reported cumulative actual lots differ from original fill deltas")
        economic, available, received = map(int, a["report_times"][i])
        _require(b.started_at <= economic <= available <= received <= request.as_of,
                 "report clocks outside captured horizon")
        if kind != 3:
            _require(a["report_fill_delta_lots"][i] == 0 and identity not in fees,
                     "nonfill report changes fills/fees")
            continue
        _require(all(masks["report_ids"][i, :5]) and all(masks["report_keys"][i])
                 and masks["report_codes"][i, 1] and masks["report_sides"][i]
                 and masks["report_fill_price_ticks"][i] and role == 1,
                 "masked actual fill or non-taker role")
        _, order_id, task, command_id, revision = map(int, a["report_ids"][i, :5])
        symbol, account = map(int, a["report_keys"][i])
        side, lots, tick = (int(a[name][i]) for name in
                            ("report_sides", "report_fill_delta_lots", "report_fill_price_ticks"))
        permissions = {101: (0, 1), 102: (1, -1), 103: (0, -1), 104: (1, 1)}
        _require(task in permissions and (symbol, side) == permissions[task] and account == 0
                 and revision == 1 and lots > 0 and tick > 0, "fill differs from calendar task/binding")
        if task == 101:
            c = primary.nodes[0].command
            _require(c.order_id <= order_id <= c.order_id + primary.maximum_attempts + 2
                     and c.command_id <= command_id <= c.command_id + primary.maximum_steps + primary.maximum_attempts + 32,
                     "primary identity outside reserved package range")
        else:
            _require(order_id == command_id == task * 256, "callback command/order identity differs")
        _require(entry <= economic < exit_at if task in (101, 102) else exit_at <= economic,
                 "fill outside task activation clock")
        cumulative[task] += lots
        _require(cumulative[task] <= maximum, "cumulative task lots exceed primary bound")
        if task in (102, 103, 104):
            received_near = sum(r.fill.signed_lots for r in rows
                                if r.fill.instrument == 0 and r.received <= economic)
            if task == 102:
                _require(cumulative[102] <= received_near, "hedge exceeds received actual near entry")
            elif task == 103:
                _require(lots <= received_near, "near reduce-only exceeds received actual position")
            else:
                released = sum(-r.fill.signed_lots for r in rows if r.task == 103 and r.received <= economic)
                short = -sum(r.fill.signed_lots for r in rows
                             if r.fill.instrument == 1 and r.received <= economic)
                _require(cumulative[104] <= released and lots <= short,
                         "far reduce-only exceeds released near/received hedge")
        binding = b.instruments[symbol]
        _require(binding.minimum_lots <= lots <= binding.maximum_lots
                 and binding.lower_price_ticks <= tick <= binding.upper_price_ticks,
                 "fill exceeds frozen unit/price bounds")
        matching = [o for o in b.opportunities if (o.symbol, o.side, o.price_ticks, o.role)
                    == (symbol, side, tick, "taker") and o.economic_at <= o.available_at <= economic
                    and economic - o.economic_at <= o.maximum_age_ns]
        _require(len(matching) == 1, "no unique eligible finite exchange opportunity")
        quote = matching[0]
        consumed[quote.liquidity_id] += lots
        _require(consumed[quote.liquidity_id] <= quote.lots, "shared liquidity capacity exceeded")
        fill = LinearFill(str(identity), symbol, side * lots, tick)
        fee = apply_fill(LinearPosition(), fill, **TERMS).fee_count
        _require(fees.pop(identity, []) == [(0, fee)], "per-fill fee identity/count differs")
        rows.append(_Fill(identity, task, economic, available, received, fill))
    _require(not fees and len(rows) == order.original_fill_count, "unreconciled original fill/fee count")
    _require(all(a.economic <= b.economic and a.available <= b.available
                 for a, b in zip(rows, rows[1:])), "nonmonotone actual economic fills")
    return tuple(rows)


def _history(history, request):
    """Parse observation v1 while retaining, rather than suppressing, issues."""
    h = history.header
    _require(type(h.get("schema_version")) is int and h["schema_version"] == 1
             and h.get("complete") is True, "complete observation schema v1 required")
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7,
                  position_keys=2, price_keys=2, price_clocks=3)
    groups = dict(account=("account_ids", "account_nav", "account_valid"),
                  wallet=("wallet_keys", "wallet_counts"),
                  position=("position_keys", "position_lots", "position_basis", "position_value", "position_valid"),
                  price=("price_keys", "price_clocks", "price_revisions", "price_values"))
    floats = {"nav", "account_nav", "position_basis", "position_value", "price_values"}
    bools = {"valid", "account_valid", "position_valid"}
    names = ("clocks", "identities", "kinds", "nav", "valid", "flow_counts", *(
        name for group, fields in groups.items() for name in (group + "_offsets", *fields)))
    b = {name: _rows(history.buffers, name, widths.get(name, 1),
                    "f" if name in floats else "b" if name in bools else "iu") for name in names}
    n = len(b["nav"])
    plan = request.observation_plan
    _require(2 <= n <= min(plan.maximum_snapshots, 12_000) and all(len(b[name]) == n
             for name in ("clocks", "identities", "kinds", "valid", "flow_counts")), "snapshot lengths/capacity differ")
    cells = 0
    for group, fields in groups.items():
        offsets, size = b[group + "_offsets"], len(b[fields[0]])
        _require(len(offsets) == n + 1 and offsets[0] == 0 and offsets[-1] == size
                 and np.all(offsets[1:] >= offsets[:-1]) and all(len(b[name]) == size for name in fields),
                 "history group offsets/lengths differ")
        cells += size
    _require(cells <= min(getattr(plan, "maximum_cells", 1_000_000), 1_000_000), "history cell capacity exceeded")
    kinds, clocks = b["kinds"], b["clocks"]
    _require(kinds[0] == 0 and kinds[-1] == 5 and np.count_nonzero(kinds == 0) == 1
             and np.count_nonzero(kinds == 5) == 1 and clocks[0, 0] == plan.opening_at
             and clocks[-1, 0] == request.as_of and np.all(clocks[1:, 0] >= clocks[:-1, 0])
             and tuple(map(int, clocks[kinds == 4, 0])) == plan.grid_times
             and not np.any(b["flow_counts"]), "opening/grid/closing/flow capture differs")
    issues = h.get("issues")
    _require(type(issues) in (tuple, list) and len(issues) == n
             and all(type(row) in (tuple, list) and all(type(v) is str for v in row) for row in issues),
             "one explicit issues row per snapshot required")
    return b, issues


def _sources(request, native):
    b = request.order_bundle
    events = (*request.carry_bundle.events, *request.product_bundle.events,
              *b.opportunities, *b.package_bundle.risk_updates)
    result = {}
    for e in events:
        _support(0 < e.event_id < SETUP and e.event_id not in result and 0 < e.source_id < INTERNAL
                 and e.source_sequence >= 0 and not getattr(e, "revision", 0)
                 and not getattr(e, "event_revision", 0) and not getattr(e, "fees", ())
                 and not getattr(e, "causes", ()), "unique original external source without correction required")
        received = e.available_at if e.received_at is None else e.received_at
        _support(e.economic_at <= e.available_at <= received <= request.as_of
                 and e.available_at >= b.started_at, "external source clock outside horizon")
        result[e.event_id] = (e, received)
    # Product definitions are committed kind=1 events, not kind=2 capital flows.
    economic = (*request.carry_bundle.events, *request.product_bundle.events)
    expected = {(e.event_id,): (e.event_id, e.economic_at, e.available_at, -1,
                0 if e.kind == "definition" else -1, 0, 0, 0, 1) for e in economic}
    trace = _rows(native, "carry_trace", 9, "i")
    actual = _pairs(trace[:, :1], [tuple(map(int, row)) for row in trace], "carry event")
    _require(actual == expected, "carry/product trace differs from original definition/mark sources")
    return result


def _prefixes(fills):
    states = [(20_000 * Q, (LinearPosition(), LinearPosition()), (0, 0), 0, frozenset())]
    for row in fills:
        cash, positions, realized, fees, touched = states[-1]
        positions, realized = list(positions), list(realized)
        symbol = row.fill.instrument
        effect = apply_fill(positions[symbol], row.fill, **TERMS)
        positions[symbol] = effect.position
        realized[symbol] += effect.realized_count
        states.append((cash + effect.realized_count - effect.fee_count, tuple(positions),
                       tuple(realized), fees + effect.fee_count, touched | {symbol}))
    return states


def _product_output(native, request, fills, states):
    """Definition action is zero in ProductTraceV1, not an expiry action."""
    definitions = request.product_bundle.events
    metadata = _rows(native, "product_trace_metadata", 10, "i")
    basis = _rows(native, "product_trace_basis", 2, "f")
    expected = {e.event_id: (e.event_id, -1, e.profile.instrument, 0, 0, 0, 0, 0, 0, 0)
                for e in definitions}
    actual = _pairs(metadata[:, :1], [tuple(map(int, row)) for row in metadata], "product definition")
    _require(actual == {(key,): row for key, row in expected.items()}
             and len(basis) == len(metadata) and np.all(basis == 0), "product definition trace/basis differs")
    profiles = _rows(native, "product_profile_metadata", 9, "i")
    strikes = _rows(native, "product_profile_strike", kind="f")
    expected_profiles = [(p.instrument, 0, 0, 0, p.last_trade, p.fixing_start, p.fixing_end,
                          p.expires_at, p.earliest_payment) for p in (e.profile for e in definitions)]
    _require([tuple(map(int, row)) for row in profiles] == expected_profiles
             and len(strikes) == 2 and np.all(strikes == 0), "product profile/strike differs")
    _require(tuple(native.product_status) == tuple(
        f"instrument{e.profile.instrument}:LinearFuture;expiry={e.profile.expires_at};halted=false" for e in definitions),
        "product lifecycle status differs")
    for name, kind in (("product_risk_metadata", "i"), ("product_risk_values", "f"),
                       ("product_risk_valid", "b"), ("product_scenario_ids", "iu"),
                       ("product_scenario_values", "f"), ("product_scenario_valid", "b")):
        _require(not _rows(native, name, kind=kind).size, "unexpected product risk/scenario output")
    _require(native.product_risk_as_of is None and native.product_risk_event_id is None
             and native.product_risk_base_nav is None, "unexpected product risk request")
    final = states[-1]
    trade_basis = _pairs(_rows(native, "product_basis_keys", 2),
                        _rows(native, "product_trade_basis", kind="f"), "product trade basis")
    _require(trade_basis.keys() == {(0, s) for s in final[4]}, "product trade basis roster differs")
    for (_account, symbol), value in trade_basis.items():
        _near(value, final[1][symbol].basis, "product trade basis", tolerance=1e-10)
    keys = _rows(native, "position_posting_keys", 6, "i")
    lots = _rows(native, "position_posting_lots", 2, "i")
    prices = _rows(native, "position_posting_basis", 2, "f")
    _require(len(keys) == len(lots) == len(prices) == len(fills), "position posting audit is incomplete")
    for index, (key, counts, values, row) in enumerate(zip(keys, lots, prices, fills, strict=True)):
        symbol = row.fill.instrument
        _require(0 < int(key[0]) < INTERNAL and 0 <= int(key[1]) < INTERNAL
                 and tuple(map(int, key[2:])) == (row.economic, row.available, 0, symbol)
                 and tuple(map(int, counts)) == (states[index][1][symbol].lots, states[index + 1][1][symbol].lots),
                 "position posting identity/clock/lots differ")
        for value, state in zip(values, states[index:index + 2], strict=True):
            _near(value, state[1][symbol].basis, "position posting basis", tolerance=1e-10)


def _matches(state, wallet, positions):
    cash, expected, _realized, _fees, touched = state
    if sum(wallet.get((0, 0), (0,) * 7)[:2]) != cash or positions.keys() != {(0, s) for s in touched}:
        return False
    return all(int(positions[0, s][0]) == expected[s].lots and isfinite(float(positions[0, s][1]))
               and abs(float(positions[0, s][1]) - float(expected[s].basis)) <= 1e-10 for s in touched)


def _valuation(b, i, issues, state, prices, at):
    cash, positions, _realized, _fees, touched = state
    fx = prices[0, 0]
    _require(fx[0] <= fx[1] <= at and at - fx[0] <= fx[2] and fx[4] == 1,
             "USDC self-FX missing/stale/unavailable")
    expected_issues, upl = [], {}
    for symbol in sorted(touched):
        position = positions[symbol]
        if not position.lots:
            upl[symbol] = None
            continue
        price = prices.get((1, symbol))
        reason = ("MissingMark" if price is None else "UnavailableMark" if price[1] > at
                  else "StaleMark" if at - price[0] > price[2] else None)
        if reason:
            expected_issues.append(f"{reason}(InstrumentId({symbol}))")
            upl[symbol] = None
        else:
            _require(price[0] <= price[1] and price[2] >= 0 and price[4] > 0, "invalid mark domain/clock")
            upl[symbol] = unrealized(position, price[4], quantity_quantum="0.001", multiplier="1")
    _require(tuple(issues) == tuple(expected_issues), "native issues differ from independently eligible marks")
    keys = tuple(map(tuple, _slice(b, "position", i, "position_keys")))
    values, masks = (_slice(b, "position", i, name) for name in ("position_value", "position_valid"))
    for key, value, mask in zip(keys, values, masks, strict=True):
        expected = upl[int(key[1])]
        _require(bool(mask) == (expected is not None), "position UPL validity differs")
        if expected is None:
            _require(np.isnan(value), "invalid/flat UPL must remain NaN")
        else:
            _near(value, expected, "position UPL")
    valid = not expected_issues
    _require(tuple(map(int, _slice(b, "account", i, "account_ids"))) == (0,)
             and bool(b["valid"][i]) == valid
             and tuple(map(bool, _slice(b, "account", i, "account_valid"))) == (valid,),
             "account roster/NAV validity differs")
    nav = cash * COIN.quantum + sum((v for v in upl.values() if v is not None), Fraction(0)) if valid else None
    observed = (b["nav"][i], _slice(b, "account", i, "account_nav")[0])
    if nav is None:
        _require(all(np.isnan(v) for v in observed), "invalid NAV must remain NaN, not zero or stale value")
        return None, 0., expected_issues
    for value in observed:
        _near(value, nav, "calendar NAV/account NAV")
    return nav, max(abs(float(v) - float(nav)) for v in observed), expected_issues


def audit(result, request):
    """Return JSON-safe narrow reconciliation, or fail closed on mismatch/scope.

    AssertionError/ValueError denote a rejected witness, never a PASS payload.
    Sources and input buffers are never changed. Generated order events are
    checked for namespace/clock validity, not certified as a reconstructed actor
    schedule; the caller's separate policy audit owns command-emission proof.
    """
    native = result.native
    bundle, maximum = _contract(request, native)
    fills = _fills(native, request, maximum)
    states, sources = _prefixes(fills), _sources(request, native)
    _product_output(native, request, fills, states)
    b, issues = _history(result.observation_history, request)
    chain = PostingChain(native, request)
    _require(len(chain.meta) <= 16_384 and all(0 < int(r[0]) < INTERNAL and 0 <= int(r[1]) < INTERNAL
             and bundle.started_at <= int(r[2]) <= int(r[3]) <= request.as_of for r in chain.meta),
             "posting structural identity/clocks outside horizon")
    prices = {(0, 0): _price(request.fx[0])}
    marks = {(1, s): _price(p) for s, p in enumerate(request.marks)}
    defined, seen, cursor = set(), set(), 0
    valid_count, invalid_count, maximum_error = 0, 0, 0.
    reasons = Counter()
    for i, kind in enumerate(b["kinds"]):
        sampled, economic, available, received = map(int, b["clocks"][i])
        identity, source, sequence = map(int, b["identities"][i])
        _require(kind in (0, 1, 4, 5) and economic <= available <= received
                 and available <= sampled <= request.as_of, "unsupported observation kind/clock")
        event = None
        if kind != 1:
            _require((economic, available, received) == (sampled,) * 3
                     and (identity, source, sequence) == (0, 0, 0), "boundary identity/clocks differ")
        else:
            _require(identity and identity not in seen, "duplicate/missing committed event identity")
            seen.add(identity)
            if identity in sources:
                event, expected_received = sources[identity]
                _require((economic, available, received, source, sequence) == (
                    event.economic_at, event.available_at, expected_received, event.source_id, event.source_sequence),
                    "original source identity/clocks differ")
                _require(sampled == available, "original exchange event sampled at wrong actor clock")
                if getattr(event, "kind", None) == "definition":
                    defined.add(event.profile.instrument)
                elif getattr(event, "kind", None) == "mark":
                    symbol, age = event.payload
                    marks[1, symbol] = (economic, available, age, event.revision, Fraction(event.reference))
            else:
                _require(SETUP <= identity < 1 << 58 and source == INTERNAL | identity and sequence == 0
                         and sampled in (available, received), "unbound external/generated observation identity")
        effective_prices = {**prices, **{key: value for key, value in marks.items() if key[1] in defined}}
        _check_prices(b, i, effective_prices)
        wallet = _pairs(_slice(b, "wallet", i, "wallet_keys"),
            [tuple(map(int, v)) for v in _slice(b, "wallet", i, "wallet_counts")], "calendar wallet")
        _require(wallet.keys() == {(0, 0)} and all(min(v) >= 0 and not any(v[2:]) for v in wallet.values()),
                 "undeclared calendar wallet/debt/claim/locked resources")
        positions = _pairs(_slice(b, "position", i, "position_keys"), list(zip(
            _slice(b, "position", i, "position_lots"), _slice(b, "position", i, "position_basis"), strict=True)),
            "calendar position")
        _require(positions.keys() <= {(0, s) for s in defined}, "position before product definition/unknown instrument")
        low = cursor
        while low < len(fills) and fills[low].available < sampled:
            low += 1
        high = low
        if kind in (4, 5):
            while high < len(fills) and fills[high].available <= sampled:
                high += 1
            low = high
        elif kind == 1 and event is None:
            while high < len(fills) and (fills[high].economic, fills[high].available) == (economic, available):
                high += 1
        else:
            low = high = cursor
        matches = [j for j in range(low, high + 1) if _matches(states[j], wallet, positions)]
        _require(len(matches) == 1, "snapshot has missing/ambiguous independent actual-fill prefix")
        cursor = matches[0]
        _require(cursor == len(fills) or fills[cursor].available >= sampled, "overdue actual fill absent from snapshot")
        chain.check(wallet, sampled, flush=kind in (4, 5))
        nav, error, row_reasons = _valuation(b, i, issues[i], states[cursor], effective_prices, sampled)
        valid_count += nav is not None
        invalid_count += nav is None
        reasons.update(row_reasons)
        maximum_error = max(maximum_error, error)
    _require(sources.keys() <= seen and cursor == len(fills) and chain.cursor == len(chain.meta),
             "missing original sources or unreconciled final fills/postings")
    terminal = _pairs(_rows(native, "balance_keys", 2),
        [tuple(map(int, v)) for v in _rows(native, "balance_counts", 7, "i")], "terminal wallet")
    _require(terminal == wallet, "terminal wallet differs from closing observation")
    terminal_positions = _pairs(_rows(native, "position_keys", 2), list(zip(
        _rows(native, "position_lots", kind="i"), _rows(native, "position_basis", kind="f"),
        _rows(native, "position_realized_counts", kind="i"), strict=True)), "terminal position")
    cash, expected, realized, fees, touched = states[-1]
    _require(terminal_positions.keys() == {(0, s) for s in touched}, "terminal position roster differs")
    for (_account, s), (lots, basis, pnl) in terminal_positions.items():
        _require(int(lots) == expected[s].lots and int(pnl) == realized[s], "terminal lots/realized PnL differ")
        _near(basis, expected[s].basis, "terminal basis", tolerance=1e-10)
    if nav is None:
        _require(native.nav is None or np.isnan(native.nav), "invalid terminal NAV is not null/NaN")
    else:
        _near(native.nav, nav, "terminal NAV")
    _require(tuple(map(int, _rows(native, "account_ids"))) == (0,)
             and tuple(map(bool, _rows(native, "account_nav_valid", kind="b"))) == (nav is not None,),
             "terminal account NAV roster/validity differs")
    account_nav = _rows(native, "account_nav", kind="f")
    _require(len(account_nav) == 1, "terminal account NAV length differs")
    # Terminal native adapter uses zero + false mask; history uses NaN + false.
    _near(account_nav[0], 0 if nav is None else nav, "terminal masked account NAV")
    if nav is not None:
        maximum_error = max(maximum_error, abs(float(native.nav) - float(nav)),
                            abs(float(account_nav[0]) - float(nav)))
    _require(tuple(native.valuation_issues) == tuple(issues[-1]), "terminal valuation issues differ")
    return dict(status="RECONCILED_STAGE3_CALENDAR_PRE_EXPIRY_ACTUAL_OUTPUTS",
        observations_checked=len(b["nav"]), valid_observations=valid_count, invalid_observations=invalid_count,
        reasons=dict(sorted(reasons.items())), original_fills=len(fills), terminal_nav=None if nav is None else float(nav),
        maximum_nav_abs_error=maximum_error, terminal_wallet_counts={"0/USDC": list(wallet[0, 0])},
        terminal_cash_economic_count=cash, position_lots={str(s): expected[s].lots for s in sorted(touched)},
        terminal_position_lots=[expected[s].lots for s in (0, 1)],
        position_basis={str(s): str(expected[s].basis) for s in sorted(touched)},
        position_realized_counts={str(s): realized[s] for s in sorted(touched)}, fees_quote_count=fees,
        original_sources_checked=len(sources), posting_chain="STRUCTURAL_ONLY_SEPARATE_FROM_ECONOMIC_ORACLE",
        limits=["Supplied actual fills and original source lineage, not an independent matching/margin engine",
                "Generated internal events have namespace/clock checks, not a full actor-schedule reconstruction",
                "Pre-expiry only; no fixing, settlement, payment, funding or economic-performance qualification"])
