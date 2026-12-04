"""Cold source/depletion checks; no matching, accounts, decoding or admission.
SourceEvent.row is a consecutive audit cursor; source_row is original lineage
or None for modeled initialization/GAP. Parent owns source/native bridge custody.
Only observed report deltas debit capacity. Modeled clocks do not qualify
exchange/receive continuity. Fixtures remain SYNTHETIC_TEST_ONLY.
Source/order ingress IDs are signed-i64 scoped, not a full-uint64 claim.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable, Literal

from ..pilot164.oracle import _get, _rows, _LAYOUTS

if TYPE_CHECKING:
    from .cold import ExpectedOrder, SpotUnits
    from .packets import ColdPacket


@dataclass(frozen=True)
class SourceEvent:
    row: int
    at: int
    epoch: int
    sequence: int
    kind: Literal["snapshot", "absolute", "gap"]
    levels: tuple[tuple[int, int, int], ...] = ()
    previous_sequence: int | None = None
    reset: bool = False
    confirmed: bool = True
    source_row: int | None = None


@dataclass(frozen=True)
class Arrival:
    order_id: int
    at: int
    source_prefix: int  # Count through the entire closed availability group.


@dataclass(frozen=True)
class SourcePolicy:
    symbol_id: int
    account_id: int
    as_of: int
    maximum_levels: int = 400
    maximum_age_ns: int = 250_000_000
    global_age_ns: int = 250_000_000
    interval_ns: int = 500_000_000
    submit_ns: int = 1_000_000
    feedback_ns: int = 1_000_000
    lot_multiple: int = 1
    price_multiple: int = 1


def _need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError("source audit: " + message)


def _int(value: int, minimum: int = 0) -> bool:
    return type(value) is int and minimum <= value < 2**63


def _read(obj: object, name: str, layout: tuple) -> list[tuple]:
    declarations = [r for r in _get(obj, "array_schema") if r[0] == name]
    _need(len(declarations) == 1 and len(declarations[0]) == 4
          and (declarations[0][1], tuple(declarations[0][3])) == layout
          and declarations[0][2] == len(layout[1]), "schema: " + name)
    return _rows(obj, name, len(layout[1]), layout[0])


class _Prefix:
    def __init__(self, policy: SourcePolicy):
        self.policy = policy
        self.levels: dict[tuple[int, int], tuple[int, int, int | None]] = {}
        self.origins: dict[tuple[int, int], int | None] = {}
        self.identities: dict[tuple[int, int], tuple] = {}
        self.last: SourceEvent | None = None
        self.epoch = self.sequence = self.at = 0
        self.valid = False
        self.events = self.gaps = self.resets = 0

    def apply(self, e: SourceEvent) -> None:
        _need(isinstance(e, SourceEvent) and all(_int(v) for v in (e.row, e.at, e.epoch, e.sequence))
              and e.kind in ("snapshot", "absolute", "gap")
              and type(e.reset) is type(e.confirmed) is bool
              and type(e.levels) is tuple and all(type(v) is tuple and len(v) == 3 for v in e.levels)
              and (e.source_row is None or _int(e.source_row))
              and (e.previous_sequence is None or _int(e.previous_sequence)), "source shape")
        _need(self.last is None or (e.row == self.last.row + 1 and e.at >= self.last.at), "source cursor/clock")
        payload = (e.kind, e.levels, e.previous_sequence, e.reset)
        key = (e.epoch, e.sequence)
        self.last = e
        if key in self.identities:
            _need(self.identities[key] == payload, "conflicting source identity")
            return  # Exact retries neither refill nor renew freshness.
        _need(not e.reset or e.kind == "snapshot", "reset requires snapshot")
        keys = []
        for side, price, lots in e.levels:
            _need(type(side) is int and side in (-1, 1) and _int(price, 1) and _int(lots), "source level/grid")
            keys.append((side, price))
        _need(len(keys) == len(set(keys)) and (e.kind != "gap" or not keys), "duplicate/gap levels")
        first = not self.identities
        reset = e.kind == "snapshot" and e.reset and (first or e.epoch > self.epoch) and e.previous_sequence is None
        eligible = ((first and e.kind == "snapshot" and e.previous_sequence is None)
                    or (e.at >= self.at and (reset or (self.valid and not e.reset and e.epoch == self.epoch
                        and e.sequence > self.sequence and e.previous_sequence in (None, self.sequence)))))
        _need(first or reset or e.kind == "gap" or e.at - self.at <= self.policy.interval_ns, "source interval requires GAP")
        self.identities[key] = payload
        self.events += 1
        if not eligible or e.kind == "gap":
            self.valid = False
            self.gaps += 1
            if first:
                self.epoch, self.sequence = e.epoch, e.sequence
            elif e.epoch == self.epoch:
                self.sequence = max(self.sequence, e.sequence)
            self.at = max(self.at, e.at)
            return
        if reset:
            self.levels.clear()
            self.origins.clear()
        old = dict(self.levels)
        if e.kind == "snapshot":
            self.levels = {k: (0, 0, e.at) for k in old}
            self.resets += e.reset
        for side, price, lots in e.levels:
            consumed = old.get((side, price), (0, 0, None))[1]
            self.levels[side, price] = (lots, min(consumed, lots), e.at if e.confirmed else None)
            self.origins[side, price] = e.source_row
        bids = [p for (s, p), (q, _, _) in self.levels.items() if s == 1 and q]
        asks = [p for (s, p), (q, _, _) in self.levels.items() if s == -1 and q]
        _need(not bids or not asks or max(bids) < min(asks), "crossed source book")
        self.epoch, self.sequence, self.at, self.valid = e.epoch, e.sequence, e.at, True

    def ranked(self, side: int) -> list[int]:
        return sorted((p for (s, p), (q, _, _) in self.levels.items() if s == side and q), reverse=side == 1)

    def debit(self, price: int, lots: int, at: int) -> tuple[int, int | None, int, int]:
        p = self.policy
        _need(self.valid and 0 <= at - self.at <= p.global_age_ns, "GAP/unknown/global age")
        accessible = self.ranked(-1)[:p.maximum_levels]
        _need(price in accessible, "outside known eligible depth")
        shown, consumed, touched = self.levels[-1, price]
        _need(touched is not None and 0 <= at - touched <= p.maximum_age_ns, "per-price age/unconfirmed")
        _need(lots <= shown - consumed, "shared consumption exceeds source depth")
        # Better asks are within the already-checked buy limit; no fills inferred.
        for better in accessible:
            quantity, used, known = self.levels[-1, better]
            _need(better >= price or known is None or not 0 <= at - known <= p.maximum_age_ns
                  or quantity - used < p.lot_multiple, "fill skips better fresh eligible source price")
        self.levels[-1, price] = (shown, consumed + lots, touched)
        return self.last.row, self.origins[-1, price], touched, shown - consumed

    def reconcile(self, native: object, fills: int, lots: int) -> None:
        p = self.policy
        _need((_get(native, "schema_version"), _get(native, "fidelity"), _get(native, "maximum_levels"),
               _get(native, "maximum_age_ns"), _get(native, "participation_ppm"))
              == (1, "synthetic", p.maximum_levels, p.maximum_age_ns, None), "native liquidity policy")
        layouts = {"level_keys": ("uint64", ("symbol", "epoch", "sequence")),
                   "level_sides": ("int8", ("side",)), "level_valid": ("bool", ("valid",)),
                   "level_values": ("int64", ("price_ticks", "displayed_lots", "consumed_lots", "available_lots", "known_at"))}
        rows = {name: _read(native, name, layout) for name, layout in layouts.items()}
        _need({len(v) for v in rows.values()} == {len(self.levels)}, "native retained row roster")
        expected = {}
        for (side, price), (shown, consumed, touched) in self.levels.items():
            _need(touched is not None, "unconfirmed terminal source age")
            valid = self.valid and price in self.ranked(side)[:p.maximum_levels] and 0 <= p.as_of - touched <= p.maximum_age_ns
            expected[side, price] = ((p.symbol_id, self.epoch, self.sequence), (price, shown, consumed, shown - consumed, touched), (valid,))
        seen = set()
        for key, (side,), value, valid in zip(rows["level_keys"], rows["level_sides"], rows["level_values"], rows["level_valid"], strict=True):
            identity = (side, value[0])
            _need(identity not in seen and expected.get(identity) == (key, value, valid), "native source/consumption/mask mismatch")
            seen.add(identity)
        names = _get(native, "counter_names")
        counts = _rows(native, "counters", dtype="uint64")
        _need(list(names) == ["events", "levels_visited", "consumptions", "lots_consumed", "gaps", "resets"]
              and len(counts) == 6 and tuple(counts[i][0] for i in (0, 2, 3, 4, 5))
              == (self.events, fills, lots, self.gaps, self.resets), "native consumption counters")


def audit_source_fills(packet: ColdPacket, *, source: Iterable[SourceEvent], expected_orders: Iterable[ExpectedOrder],
                       arrivals: Iterable[Arrival], policy: SourcePolicy, valuation_context=None) -> dict:
    """Audit complete buy-limit IOC reports, never invent missing fills.
    Parent owns custody and the source/native bridge; supplies closed prefixes.
    One shared overlay per call; no state across calls. Closed same-clock source
    groups precede arrivals. Source facts after as_of do not renew freshness.
    """
    from .cold import ExpectedOrder
    from .packets import ColdPacket
    _need(isinstance(packet, ColdPacket), "hash-checked cold packet required")
    _need(isinstance(policy, SourcePolicy) and all(_int(v) for v in vars(policy).values())
          and min(policy.maximum_levels, policy.lot_multiple, policy.price_multiple) > 0, "policy integers")
    result = packet.result
    kind = packet.manifest["provenance"]["kind"]
    _need(kind in ("actual_native", "synthetic_test") and (kind != "actual_native" or
          str(packet.manifest.get("native_class", "")).startswith("_quantbt_native.")), "capture provenance")
    _need(result.exception is None and not result.capture_errors and packet.manifest["complete_output"] is True,
          "failed/incomplete output")
    from .valuation import require_completion
    _need(valuation_context is None or (valuation_context.units.account_id,
          valuation_context.units.symbol_id, valuation_context.units.horizon_ns)
          == (policy.account_id, policy.symbol_id, policy.as_of), "valuation: source context join")
    require_completion(packet, valuation_context=valuation_context)
    o = _get(result.native, "order_execution")
    _need(_get(o, "schema_version") == 1 and _get(o, "reports_available") is True
          and _get(o, "callback_failed") is False and _get(o, "correction_count") == 0, "unsupported report state")
    _need(all(_int(_get(o, n)) for n in ("report_count", "original_fill_count", "correction_count", "command_count")), "report counters")
    enums = dict(_get(o, "enum_schema"))
    _need(dict(enums.get("report_kind", ())).get(3) == "Filled"
          and dict(enums.get("liquidity_role", ())).get(1) == "Taker", "report enum schema")
    required = {n: _LAYOUTS[n] for n in ("report_ids", "report_keys", "report_times", "report_codes", "report_sides",
                                       "report_fill_delta_lots", "report_fill_price_ticks")}
    for n in ("report_ids", "report_keys", "report_codes", "report_sides"):
        required[n + "_valid"] = ("bool", required[n][1])
    required["report_fill_price_valid"] = ("bool", ("fill_price_ticks",))
    a = {n: _read(o, n, layout) for n, layout in required.items()}
    nr = len(a["report_ids"])
    _need(all(len(v) == nr for v in a.values()) and _get(o, "report_count") == nr, "report row alignment/counter")
    wanted, joined = {}, {}
    for e in expected_orders:
        _need(isinstance(e, ExpectedOrder) and all(_int(v, 1) for v in vars(e).values())
              and e.order_id not in wanted, "expected order identity")
        wanted[e.order_id] = e
    for arrival in arrivals:
        _need(isinstance(arrival, Arrival) and all(_int(v) for v in vars(arrival).values())
              and arrival.order_id not in joined, "arrival identity")
        joined[arrival.order_id] = arrival
    _need(set(joined) == set(wanted) and len({e.command_id for e in wanted.values()}) == len(wanted), "arrival/order roster")
    command_layouts = {n: _LAYOUTS[n] for n in ("command_ids", "command_times", "command_counts", "command_codes")}
    command_layouts.update({n + "_valid": ("bool", command_layouts[n][1])
                           for n in ("command_ids", "command_counts", "command_codes")})
    commands = {n: _read(o, n, layout) for n, layout in command_layouts.items()}
    _need(all(len(v) == len(wanted) for v in commands.values())
          and _get(o, "command_count") == len(wanted), "command roster")
    seen_commands = set()
    for i, (ids, times) in enumerate(zip(commands["command_ids"], commands["command_times"], strict=True)):
        cid, oid, task, revision = ids
        _need(oid in wanted and cid not in seen_commands, "orphan/duplicate command")
        e = wanted[oid]
        _need(ids == (e.command_id, oid, e.task_id, e.revision_id) and _int(times[0])
              and joined[oid].at == times[0] + policy.submit_ns <= policy.as_of, "command arrival clock/identity")
        _need(all(all(commands[n + "_valid"][i]) for n in ("command_ids", "command_counts", "command_codes"))
              and commands["command_counts"][i] == (e.lots, e.limit_ticks)
              and commands["command_codes"][i] == (0, 0, 1, 1), "masked/unsupported command terms")
        seen_commands.add(cid)
    events = tuple(source)
    _need(all(isinstance(e, SourceEvent) and _int(e.at) for e in events)
          and all(a.at <= b.at for a, b in zip(events, events[1:])), "source clock order")
    _need(all(a.source_prefix == sum(e.at <= a.at for e in events) for a in joined.values()), "source prefix/group not closed")
    prefix, cursor, seen, filled, witnesses = _Prefix(policy), 0, set(), {oid: 0 for oid in wanted}, []
    last_fill_at = -1
    for i, (rid, oid, task, cid, revision, _) in enumerate(a["report_ids"]):
        _need(rid not in seen and oid in wanted and all(a["report_ids_valid"][i][:5]), "orphan/masked/duplicate report")
        seen.add(rid)
        e = wanted[oid]
        _need((task, cid, revision) == (e.task_id, e.command_id, e.revision_id), "report identity join")
        clock = a["report_times"][i]
        _need(0 <= clock[0] <= clock[1] <= clock[2] <= policy.as_of, "report clock bounds")
        code, role = a["report_codes"][i]
        _need(a["report_codes_valid"][i][0] and code in (0, 1, 2, 3, 7), "masked/unsupported report kind")
        delta = a["report_fill_delta_lots"][i][0]
        if code != 3:
            _need(delta == 0, "nonfill delta")
            continue
        arrival = joined[oid]
        at = arrival.at
        _need(a["report_times"][i] == (at, at, at + policy.feedback_ns)
              and at + policy.feedback_ns <= policy.as_of and at >= last_fill_at, "fill clocks/order")
        while cursor < len(events) and events[cursor].at <= at:
            prefix.apply(events[cursor]); cursor += 1
        _need(all(a["report_codes_valid"][i]) and role == 1 and all(a["report_keys_valid"][i])
              and a["report_keys"][i] == (policy.symbol_id, policy.account_id)
              and a["report_sides_valid"][i] == (True,) and a["report_sides"][i] == (1,)
              and a["report_fill_price_valid"][i] == (True,), "masked fill terms/side/role")
        price = a["report_fill_price_ticks"][i][0]
        _need(0 < price <= e.limit_ticks and price % policy.price_multiple == 0
              and delta > 0 and delta % policy.lot_multiple == 0 and filled[oid] + delta <= e.lots, "limit/lot/grid")
        row, origin, touched, available = prefix.debit(price, delta, at)
        witnesses.append(dict(report_id=rid, order_id=oid, source_prefix=cursor, source_cursor=row, source_row=origin,
                              price_ticks=price, lots=delta, source_at=touched, eligible_before=available))
        filled[oid] += delta
        last_fill_at = at
    while cursor < len(events) and events[cursor].at <= policy.as_of:
        prefix.apply(events[cursor]); cursor += 1
    _need(len(witnesses) == _get(o, "original_fill_count"), "original fill counter")
    prefix.reconcile(_get(o, "liquidity"), len(witnesses), sum(filled.values()))
    return dict(status="PASS", proof="ACTUAL_NATIVE_OUTPUT_COLD_SOURCE_AUDIT" if kind == "actual_native" else "SYNTHETIC_TEST_ONLY",
                manifest_sha256=packet.manifest_sha256, fills=witnesses, filled_lots=filled,
                monetary_validation="NOT_PERFORMED", native_qualification="NOT_CLAIMED")


def validate_spot_with_source(packet: ColdPacket, *, units: SpotUnits, expected_orders: Iterable[ExpectedOrder],
                              source: Iterable[SourceEvent], arrivals: Iterable[Arrival], policy: SourcePolicy,
                              zero_base_policy: str = "require_explicit", valuation_context=None) -> dict:
    """Join receipts, forwarding opt-in zero-base policy; never default ledger."""
    from .cold import validate_spot
    expected_orders = tuple(expected_orders)
    _need((units.account_id, units.symbol_id, units.horizon_ns) == (policy.account_id, policy.symbol_id, policy.as_of), "money/source policy join")
    money_options = {} if zero_base_policy == "require_explicit" else {"zero_base_policy": zero_base_policy}
    if valuation_context is not None:
        money_options["valuation_context"] = valuation_context
    money = validate_spot(packet, units=units, expected_orders=expected_orders, **money_options)
    source_options = {} if valuation_context is None else {"valuation_context": valuation_context}
    source_result = audit_source_fills(packet, source=source, expected_orders=expected_orders,
                                      arrivals=arrivals, policy=policy, **source_options)
    _need(money["filled_lots"] == source_result["filled_lots"], "money/source fill join")
    return dict(status="PASS", accounting=money, source=source_result)
