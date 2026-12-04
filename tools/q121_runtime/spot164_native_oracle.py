"""Independent cold all-spot wallet/NAV oracle; not execution or margin policy."""
from fractions import Fraction

import numpy as np

from .family164_oracle import _array, _check_prices, _eligible, _history, _near, _pairs, _price, _require, _slice
from .spot164_reports import reports, prefixes


class PostingChain:
    """Check observed reservation bucket continuity, not independent sizing."""
    def __init__(self, native, request):
        self.meta = _array(native, "posting_metadata", 7, kind="i")
        self.values = _array(native, "posting_counts", 2, kind="i")
        _require(len(self.meta) == len(self.values), "posting column lengths differ")
        self.count = len(request.currencies)
        self.wallet = {tuple(row[:2]): list(row[2]) for row in request.opening_balances}
        self.cursor = 0

    def check(self, actual, at, *, flush=False):
        def equal():
            return all(tuple(actual.get(k, (0,)*7)) == tuple(self.wallet.get(k, (0,)*7))
                       for k in actual.keys() | self.wallet.keys())
        while self.cursor < len(self.meta) and (flush or not equal()):
            first = self.meta[self.cursor]
            if int(first[3]) > at:
                break
            operation = int(first[0])
            while self.cursor < len(self.meta) and int(self.meta[self.cursor, 0]) == operation:
                row = self.meta[self.cursor]
                account, currency, bucket = map(int, row[4:])
                before, after = map(int, self.values[self.cursor])
                _require(account == 0 and 0 <= currency < self.count and bucket in (0, 1)
                         and int(row[3]) <= at and after >= 0, "unsupported posting/clock")
                values = self.wallet.setdefault((account, currency), [0]*7)
                _require(values[bucket] == before, "posting before-count discontinuity")
                values[bucket] = after
                self.cursor += 1
        _require(equal(), "observed wallet differs from full posting chain")


def contract(result, request):
    native = result.native
    _require(request.accounts == (0,) and len(request.currencies) in (3, 4)
             and request.reporting_currency == 0 and not request.instruments and not request.marks
             and not request.operations and not request.opening_positions
             and not request.opening_reservations and not request.opening_transfer_claims
             and request.product_bundle is None, "oracle scope is one flat all-spot/no-debt opening")
    _require(request.opening_balances == ((0, 0, (20_000*100_000_000, 0, 0, 0, 0, 0, 0)),), "opening capital differs")
    _require(all(c.quantum == "0.00000001" and c.rounding == "half_even" and c.principal_limit == 0
                 for c in request.currencies), "oracle currency convention differs")
    _require(not np.asarray(native.transfer_claims).size and not np.asarray(native.capital_flows).size
             and not native.carry_pending_events and not native.carry_rejected and not native.carry_shortfalls,
             "unexpected pending/rejected carry, transfer or external flow")
    for name in ("position_keys", "position_lots", "position_basis", "position_realized_counts"):
        _require(not np.asarray(getattr(native, name)).size, "derivative position outside spot oracle")


def carry(request, native):
    events = {e.event_id: e for e in request.carry_bundle.events}
    _require(len(events) == len(request.carry_bundle.events), "duplicate carry identity")
    expected = {}
    for identifier, e in events.items():
        _require(e.kind == "fx" and not e.fees and e.revision == 0 and Fraction(e.reference) > 0,
                 "oracle supports only exact no-fee FX observations")
        currency, _age = e.payload
        _require(0 < currency < len(request.currencies), "unknown FX currency")
        expected[(identifier,)] = (identifier, e.economic_at, e.available_at, -1, currency, 0, 0, 0, 1)
    values = _array(native, "carry_trace", 9, kind="i")
    actual = _pairs(values[:, :1], [tuple(map(int, row)) for row in values], "carry trace")
    _require(actual == expected, "actual carry trace differs from original FX witnesses")
    return events


def audit(result, request, family):
    contract(result, request)
    currencies, fills, resource_checks = reports(result.native, request, family)
    states, fee_totals = prefixes(fills, currencies, (20_000*100_000_000,)+(0,)*(len(currencies)-1))
    events = carry(request, result.native)
    b = _history(result.observation_history, request)
    chain = PostingChain(result.native, request)
    prices = {(0, i): _price(p) for i, p in enumerate(request.fx) if p is not None}
    cursor, seen, max_error = 0, set(), 0.
    for i, kind in enumerate(b["kinds"]):
        sampled, economic, available, received = map(int, b["clocks"][i])
        identity, source, sequence = map(int, b["identities"][i])
        _require(economic <= available <= received and available <= sampled and kind in (0, 1, 4, 5),
                 "unsupported observation kind/clock")
        if kind != 1:
            _require((economic, available, received) == (sampled,)*3 and (identity, source, sequence) == (0, 0, 0),
                     "opening/grid/closing clock identity differs")
        else:
            _require(identity and identity not in seen, "duplicate committed clock identity")
            seen.add(identity)
        event = events.get(identity) if kind == 1 else None
        if event is not None:
            _require((economic, available, received, source, sequence) == (event.economic_at, event.available_at,
                event.received_at, event.source_id, event.source_sequence), "FX source event clock differs")
            currency, age = event.payload
            prices[0, currency] = (economic, available, age, event.revision, Fraction(event.reference))
        _check_prices(b, i, prices)
        wallet = _pairs(_slice(b, "wallet", i, "wallet_keys"),
            [tuple(map(int, v)) for v in _slice(b, "wallet", i, "wallet_counts")], "wallet")
        _require(all(a == 0 and 0 <= c < len(currencies) and min(v[:2]) >= 0 and not any(v[2:])
                     for (a, c), v in wallet.items()), "undeclared currency/debt/claim/locked resource")
        _require(not _slice(b, "position", i, "position_keys").size, "observed derivative outside spot scope")
        actual_counts = tuple(sum(wallet.get((0, c), (0,)*7)[:2]) for c in range(len(currencies)))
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
            high = low = cursor
        matches = [j for j in range(low, high+1) if states[j] == actual_counts]
        _require(len(matches) == 1, f"snapshot {i} has missing/ambiguous actual-fill prefix")
        cursor = matches[0]
        _require(cursor == len(fills) or fills[cursor].available >= sampled, "overdue actual fill absent")
        chain.check(wallet, sampled, flush=kind in (4, 5))
        nav = sum((count*currency.quantum*_eligible(prices, (0, c), sampled)
            for c, (currency, count) in enumerate(zip(currencies, states[cursor], strict=True)) if count), Fraction(0))
        _require(bool(b["valid"][i]), "invalid native NAV observation")
        _near(b["nav"][i], nav, f"spot NAV {i}")
        max_error = max(max_error, abs(float(b["nav"][i])-float(nav)))
        _require(tuple(map(int, _slice(b, "account", i, "account_ids"))) == (0,)
                 and all(_slice(b, "account", i, "account_valid")), "account identity/validity differs")
        _near(_slice(b, "account", i, "account_nav")[0], nav, "spot account NAV")
    _require(events.keys() <= seen and cursor == len(fills) and chain.cursor == len(chain.meta), "unreconciled terminal facts")
    terminal = _pairs(_array(result.native, "balance_keys", 2),
        [tuple(map(int, v)) for v in _array(result.native, "balance_counts", 7, kind="i")], "terminal wallet")
    _require(terminal == wallet, "terminal wallet differs from closing history")
    _near(result.native.nav, nav, "terminal spot NAV")
    return dict(status="RECONCILED_BOUNDED_SPOT_COUNTS_AND_NAV", observations_checked=len(b["nav"]),
        original_fills=len(fills), terminal_nav=float(nav), maximum_nav_abs_error=max_error,
        terminal_currency_counts=dict(zip((c.code for c in currencies), states[-1], strict=True)),
        fees_currency_counts=dict(zip((c.code for c in currencies), fee_totals, strict=True)), resource_checks=resource_checks,
        limits=["Reservation continuity is checked, not independent margin/admission sizing",
            "Same-clock dispatch uses unique monotone actual-fill prefix, not exact causal fill identity",
            "No venue liquidity calibration or profitability claim"])
