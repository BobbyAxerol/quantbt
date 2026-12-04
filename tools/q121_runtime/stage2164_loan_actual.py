"""Cold base-loan witness for PairPilot requests and supplied native buffers.

No matching, wallet reconstruction, scheduling or native execution occurs here.
FINANCIAL_EFFECTIVE binds each package node's clock to a unique actual carry
identity; requested/template IDs and expected amounts never supply that identity.
The caller supplies independently reconstructed pre-event available-plus-reserved
base counts. Reserved must be zero at repayment under the caller's fixed policy;
this loan-only witness does not reconstruct or certify reservation state.
Completion certifies observed facts, not repayment in full or campaign acceptance.
"""

from dataclasses import replace
from fractions import Fraction

import numpy as np

from quantbt.core.package_execution import PackageFinancial, PackageTrade

from .spot164_math import Currency, CurrencyCount
from .stage2164_loan import YEAR_NS, LoanFact, LoanPoint, LoanTerms, evaluate

__all__ = ("LoanWitness", "UnsupportedLoanPath")


class UnsupportedLoanPath(ValueError):
    """The supplied request exceeds the bounded Stage 2 base-loan contract."""


def _support(condition, message):
    if not condition:
        raise UnsupportedLoanPath(message)


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _rows(owner, name, width, kind="iu"):
    value = getattr(owner, name)
    array = np.asarray(value)
    if (value is None or array.dtype.kind not in kind or array.ndim not in (1, 2)
            or array.size > 1_000_000 or array.size % width
            or array.ndim == 2 and array.shape[1] != width):
        raise ValueError("missing or invalid " + name + " buffer")
    return tuple(tuple(map(int, row)) for row in array.reshape(-1, width))


def _plain(event):
    _support(not event.fees and not event.revision and not event.causes,
             "loan fees, revisions and correction dependencies are unsupported")
    _support(event.economic_at == event.available_at
             and event.received_at in (None, event.available_at),
             "on-time economic/available/received loan clocks required")
    _support(all(type(value) is int for value in event.payload), "integer loan payload required")
    for name in ("event_id", "economic_at", "available_at", "source_id", "source_sequence"):
        _integer(getattr(event, name), name)
    _support(event.event_id < 1 << 56 and event.source_id < 1 << 63,
             "external loan identity/source overlaps internal namespace")


class LoanWitness:
    """Advance exact loan evidence only when its bound actual event is observed.

    Supports account 0, base currency 1 or 2, fixed simple 5% Actual/365,
    one accepted package draw and one interest-first partial-enabled repayment.
    Spot trades and FX observations do not advance the accrual cursor. Shortfall
    (including zero repayment) preserves debt and is a valid complete witness.
    """

    def __init__(self, request, native):
        _support(request.accounts == (0,) and type(request.accounts[0]) is int
                 and len(request.currencies) == 3,
                 "explicit account 0 and USDT/ETH/BTC currency roster required")
        _support(not request.operations and not request.opening_positions
                 and not request.opening_reservations and not request.opening_transfer_claims
                 and request.product_bundle is None,
                 "direct finance, positions, reservations, transfers and products are unsupported")
        for account, currency, buckets in request.opening_balances:
            _support(type(account) is int and account == 0 and type(currency) is int
                     and currency in (0, 1, 2) and len(buckets) == 7
                     and all(type(v) is int and v >= 0 for v in buckets)
                     and not any(buckets[1:]), "available-only opening without debt required")
        observation = request.observation_plan
        _support(observation is not None and observation.capture_events,
                 "complete event-capturing observation plan required")
        opening = _integer(observation.opening_at, "opening_at")
        bundle = request.order_bundle
        _support(bundle is not None and bundle.package_bundle is not None,
                 "declared package financial nodes required")
        _support(bundle.profile.submit_latency_ns == bundle.profile.feedback_latency_ns == 0,
                 "zero-latency on-time loan actions required")
        financial, keys = [], set()
        for plan in bundle.package_bundle.plans:
            _support(type(plan.account) is int and plan.account == 0
                     and plan.policy in ("concurrent", "sequential")
                     and plan.maximum_attempts == 1 and plan.hedge is None
                     and not plan.risk_recovery and plan.recovery_policy == "abandon",
                     "single-attempt account-0 packages without recovery required")
            for node in plan.nodes:
                key = (plan.package_id, node.node_id)
                _support(key not in keys, "duplicate package node identity")
                keys.add(key)
                _support(type(node) in (PackageFinancial, PackageTrade), "unknown package node")
                _support(not node.recovery, "package recovery is unsupported")
                if type(node) is PackageFinancial:
                    _support(node.resource is None and node.reference_node is None,
                             "resource-sized or referenced financial nodes are unsupported")
                    _plain(node.event)
                    _support(node.event.rate == node.event.reference == "0"
                             and node.event.law == "per_period", "unexpected financial rate/law")
                    financial.append((plan, node))
        _support(len(financial) == 2 and financial[0][1].event.kind == "borrow"
                 and financial[1][1].event.kind == "repay", "one package draw and repayment required")
        (plan, borrow), (repay_plan, repayment) = financial
        _support(plan is repay_plan and not borrow.after and repayment.after == (borrow.node_id,),
                 "repayment must depend on the sole draw in the same package")
        draw_payload, repay_payload = borrow.event.payload, repayment.event.payload
        _support(len(draw_payload) == 3 and type(draw_payload[0]) is int and draw_payload[0] == 0
                 and type(draw_payload[1]) is int and draw_payload[1] in (1, 2),
                 "account-0 base currency 1 or 2 required, never quote credit")
        self._base_currency = draw_payload[1]
        _support(len(repay_payload) == 5 and repay_payload[:2] == draw_payload[:2]
                 and repay_payload[3:] == (1, 1), "interest-first partial repayment required")
        principal = _integer(draw_payload[2], "draw count", 1)
        budget = _integer(repay_payload[2], "repayment budget", 1)
        spec = request.currencies[self.base_currency]
        _support(spec.rounding == "half_even" and Fraction(spec.quantum) == Fraction(1, 100_000_000),
                 "base quantum 1e-8 and half_even rounding required")
        limit = _integer(spec.principal_limit, "principal limit", 1)
        coin = Currency({1: "ETH", 2: "BTC"}[self.base_currency], spec.quantum)
        times = (max(plan.starts_at, borrow.not_before), max(plan.starts_at, repayment.not_before))
        _support(opening <= times[0] < times[1] < plan.deadline_at <= request.as_of,
                 "explicit loan clocks must fit the capture horizon")
        _support(request.carry_bundle is not None, "explicit borrow terms and accruals required")
        events = tuple(request.carry_bundle.events)
        _support(len({e.event_id for e in events}) == len(events), "duplicate requested carry identity")
        terms = [e for e in events if e.kind == "borrow_terms"]
        _support(len(terms) == 1, "one fixed borrow-terms vintage required")
        term = terms[0]
        _plain(term)
        payload = term.payload
        _support(len(payload) == 7 and payload[:4] == (0, self.base_currency, YEAR_NS, 0)
                 and payload[5] == 0 and term.rate == "0.05" and term.reference == "0"
                 and term.law == "nominal_apr" and opening <= term.economic_at <= times[0],
                 "fixed simple 5% Actual/365 terms without free/grace/minimum credit required")
        capacity = _integer(payload[4], "capacity", 1)
        age = _integer(payload[6], "maximum age")
        _support(principal <= min(capacity, limit) and times[1] <= term.available_at + age,
                 "finite fresh capacity/principal limit required for accepted draw")
        contract = LoanTerms(coin, term.available_at, age, capacity, limit)
        facts = {term.event_id: LoanFact(str(term.event_id), term.economic_at, "terms", terms=contract)}
        sources = {term.event_id: (term.source_id, term.source_sequence)}
        accrual_clocks = []
        for event in events:
            if event.kind == "borrow_terms":
                continue
            if event.kind == "fx":
                _support(not event.fees and not event.revision, "FX financing fees/revisions are unsupported")
                continue
            _support(event.kind == "accrue", "unknown or unsupported carry/financing event")
            _plain(event)
            _support(event.payload == (0, self.base_currency, 0)
                     and event.rate == event.reference == "0" and event.law == "per_period"
                     and times[0] < event.economic_at < times[1],
                     "explicit noncapitalizing base accrual between draw and repayment required")
            facts[event.event_id] = LoanFact(str(event.event_id), event.economic_at, "accrue")
            sources[event.event_id] = (event.source_id, event.source_sequence)
            accrual_clocks.append(event.economic_at)
        _support(accrual_clocks and len(set(accrual_clocks)) == len(accrual_clocks),
                 "distinct explicit accrual clocks required")

        trace = _rows(native, "carry_trace", 9, "i")
        rows = {row[0]: row for row in trace}
        _require(len(rows) == len(trace), "duplicate native carry identity")
        request_ids = {e.event_id for e in events}
        _require(request_ids <= rows.keys(), "missing declared carry trace")
        endogenous = {key: row for key, row in rows.items() if key not in request_ids}
        _require(len(endogenous) == 2, "exactly two actual endogenous loan actions required")
        packages = native.order_execution.packages
        _require(packages is not None, "missing native package traces")
        leg_ids = _rows(packages, "leg_ids", 2)
        dispositions = packages.leg_dispositions
        _require(len(leg_ids) == len(dispositions) and len(set(leg_ids)) == len(leg_ids)
                 and set(leg_ids) == keys, "native package leg identity/length differs")
        legs = dict(zip(leg_ids, dispositions, strict=True))
        trace_ids = _rows(packages, "trace_ids", 3)
        trace_values = _rows(packages, "trace_values", 2, "i")
        trace_valid = _rows(packages, "trace_valid", 3, "b")
        kinds = packages.trace_kinds
        _require(kinds is not None and len(trace_ids) == len(trace_values) == len(trace_valid) == len(kinds),
                 "package effective trace lengths differ")
        effective = [i for i, kind in enumerate(kinds) if kind == "FINANCIAL_EFFECTIVE"]
        _require(len(effective) == 2, "exactly two effective financial package nodes required")
        for node, at, count, kind in zip((borrow, repayment), times, (principal, budget), ("draw", "repay")):
            key = (plan.package_id, node.node_id)
            matches = [i for i in effective if trace_ids[i][:2] == key]
            _require(len(matches) == 1, "missing or duplicate financial effective node")
            index = matches[0]
            _require(trace_valid[index] == (1, 1, 0) and trace_ids[index][2] == 0
                     and trace_values[index] == (at, count), "financial effective clock/count/validity differs")
            # Match clocks only, never the expected amount/disposition. Ambiguity
            # cannot be resolved from requested outcomes or guessed generated IDs.
            matches = [identifier for identifier, row in endogenous.items() if row[1:3] == (at, at)]
            _require(len(matches) == 1, "ambiguous or missing actual endogenous loan clock")
            identity = matches[0]
            _require(1 << 57 <= identity < 1 << 58, "actual loan identity outside internal order namespace")
            allowed = ("APPLIED",) if kind == "draw" else ("APPLIED", "TERMINAL_PARTIAL")
            _support(legs[key] in allowed,
                     "accepted draw and applied/shortfall repayment package outcomes required")
            facts[identity] = LoanFact(str(identity), at, kind, count=count)
            sources[identity] = ((1 << 63) | identity, 0)
            if kind == "repay":
                self._repay_disposition = legs[key]
        self._rows = {identity: rows[identity] for identity in facts}
        self._order = tuple(row[0] for row in trace if row[0] in facts)
        _require(all(self._rows[a][1] <= self._rows[b][1] for a, b in zip(self._order, self._order[1:])),
                 "unordered native loan clocks")
        self._facts, self._sources, self._seen = facts, sources, set()
        self._point = LoanPoint(coin, opening)
        self._asset_delta_count = self._interest_count_total = 0

    @property
    def point(self) -> LoanPoint:
        return self._point

    @property
    def base_currency(self) -> int:
        return self._base_currency

    @property
    def asset_delta_count(self) -> int:
        return self._asset_delta_count

    @property
    def interest_count_total(self) -> int:
        return self._interest_count_total

    def observe(self, identity: int, clocks: tuple[int, int, int, int], source: int,
                sequence: int, available_base_count: int) -> bool:
        """Check one actual event; unrelated identities return False unchanged.

        available_base_count may include reserved base outside repayment. Only
        repayment uses it for funding; the caller must prove zero reserved then.
        """
        _integer(identity, "identity")
        if identity not in self._rows:
            return False
        _require(identity not in self._seen, "duplicate observed loan identity")
        _require(identity == self._order[len(self._seen)], "missing or unordered loan observation")
        _require(len(clocks) == 4, "four loan observation clocks required")
        for clock in clocks:
            _integer(clock, "observation clock")
        _integer(source, "source")
        _integer(sequence, "sequence")
        _integer(available_base_count, "available_base_count")
        sampled, economic, available, received = clocks
        row = self._rows[identity]
        _require(row[1:3] == (economic, available) and sampled == received == available == economic,
                 "loan observation economic/available/received clocks differ")
        _require((source, sequence) == self._sources[identity], "loan observation source/sequence differs")
        fact = self._facts[identity]
        _require(fact.at_ns == economic, "declared loan economic clock differs")
        if fact.kind == "repay":
            fact = replace(fact, available=(CurrencyCount(self.point.currency, available_base_count),))
        effect = evaluate(self.point, (fact,), as_of_ns=economic)[0]
        amount = {"terms": 0, "accrue": effect.accrued_count,
                  "draw": effect.drawn_count, "repay": effect.paid_count}[fact.kind]
        disposition = {"APPLIED": 0, "OBSERVATION": 1, "SHORTFALL": 2, "REJECTED": 3}[effect.disposition]
        payload = (0, self.base_currency, effect.before.principal_count if fact.kind == "accrue" else 0,
                   amount, effect.requested_count, disposition)
        _require(row[3:] == payload, "native loan trace differs from independent exact arithmetic")
        if fact.kind == "repay":
            expected = "TERMINAL_PARTIAL" if effect.disposition == "SHORTFALL" else "APPLIED"
            _require(self._repay_disposition == expected, "package repayment disposition differs")
        self._point = effect.point
        self._asset_delta_count += effect.drawn_count - effect.paid_count
        self._interest_count_total += effect.accrued_count
        self._seen.add(identity)
        return True

    def complete(self) -> None:
        """Require all declared facts, without forgiving or demanding zero debt."""
        _require(self._seen == self._rows.keys(), "missing committed loan observations")
