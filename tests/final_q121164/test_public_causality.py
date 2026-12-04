"""Bounded U01/U02 composition, authored for separately admitted serial execution.

Planned simulate calls: U01 growth 3 forms x 3 arms = 9; payout 2; U02 3.
Total 14, including mutations, with zero new error/rejection simulations. Reuse
the historical-entitlement rejection witnesses below; do not turn their reuse
into a new successful late-accrual claim. No optimizer, downloads or RNG draws.

U01 is synthetic, stops growth comparisons at21 before hedge fill22, and checks
payout separately through25. A deferred yield/rebase is NOT consumed at25:
current capability rejects late historical entitlement, rather than backfilling.
U02 uses retained real prices/rates, modeled calc-time availability/payment and
prior closed candle references, NOT observed publication/receipt/funding marks.
Its rate mutation and explicitly identified correction are modeled sensitivity.
Missing or changed source custody blocks U02 before any simulate call.
"""
from dataclasses import replace
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_EVEN
import csv
import hashlib
import io
import json
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from tests.families_q12112.receipt_options import receipt_request
from tests.families_q12112.support import balances, family_spec, run
from tools.q121_runtime.pilot164_policy import (
    BUDGET, DECISION, END, ENTRY, EXIT, HOUR, LOT, START, WeeklyPolicy,
    decision_view,
)
from tools.q121_runtime.pilot164_request import (
    family_spec as weekly_family_spec, make_request,
)
from tools.q121_runtime.final164.u02_successor import successor_request, FixedLotsWeeklyPolicy


ROOT = Path(__file__).resolve().parents[2]
PLANNED_NATIVE_SIMULATES = {"u01_growth": 9, "u01_payout": 2, "u02": 3,
                           "new_rejection_calls": 0}
REUSED_REJECTION_WITNESSES = (
    "tests/carry_q12105/test_native_carry.py::"
    "test_late_yield_fails_without_using_later_inventory",
    "tests/families_q12112/test_late_entitlement.py::"
    "test_unqualified_late_financial_fill_or_payment_before_entitlement_fails_closed",
)
REUSED_ENTITLEMENT_WITNESS = (
    "tests/families_q12112/test_late_entitlement.py::"
    "test_latest_known_revision_seals_lots_and_later_fill_correction_cannot_rewrite_funding"
)
_ZERO = (0,) * 7
_MONEY = Decimal("0.00000001")
_SOURCE_FOLDER = Path(".maturin/q121-16-3/attempt-001/market-pack/history-202001-202403")
_SOURCE_PINS = {
    "spot": ("ETHUSDT-1h-2022-01.zip",
             "14a3875732b7e404be2522aec94b5f17fc43f81e77c0a68fdd72980ea644ef5a",
             "f84ff5a51395029c204a46c495d46282af71b0478d3d68829d98ceb7cc82d67c"),
    "perpetual": ("ETHUSDT-1h-2022-01.zip",
                  "6d96a19efda6917a3912377ef8e1a5eadc8f1a273f91afa069ae70bd679301bc",
                  "d1c9bca086a7d9b4e5ffd86e229ae19cb668addf065a720024b358cb1c108b22"),
    "funding": ("ETHUSDT-fundingRate-2022-01.zip",
                "9f5bd01450b05a8c5e48cdc99fa147e85c82ecf7ee7919fa543a4e6039a2b98d",
                "32f2f1a3c62dd27a19ae795eeb1dfaad3c35c70edd49aa435cb3ebef5b8cd4ea"),
}
_FUNDING_HEADER = ("calc_time", "funding_interval_hours", "last_funding_rate")
_PRICE_HEADER = ("open_time", "open", "high", "low", "close", "volume", "close_time",
                 "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore")


def _signature(array):
    return array.dtype.str, array.shape, array.tobytes()


class _ActorTrace:
    """Copy every public received field, without retaining a callback view."""

    def __init__(self, policy=None):
        self.policy = policy
        self.contexts = []

    def on_order_event(self, context):
        view = context.observations
        arrays = tuple((name, dtype, width, tuple(columns),
                        _signature(getattr(view, name)))
                       for name, dtype, width, columns in view.array_schema)
        self.contexts.append((int(context.received_at), int(view.decision_id),
                              int(view.event_id), int(view.schema_version),
                              int(view.delivered_financial_reports),
                              int(view.received_report_count), arrays,
                              tuple(view.received_report_reasons)))
        if self.policy is not None:
            return self.policy.on_order_event(context)
        return None


def _table(owner, prefix, clock_name, cutoff, *, identity):
    """Compare submitted rows by their semantic ID, including validity masks."""
    schema = [row for row in owner.array_schema if row[0].startswith(prefix)]
    columns = {name: getattr(owner, name).reshape(-1, width)
               for name, _dtype, width, _names in schema}
    result = {}
    for i, clock in enumerate(columns[clock_name]):
        if int(clock[0]) >= cutoff:
            continue
        key = tuple(map(int, columns[identity][i]))
        assert key not in result
        result[key] = tuple((name, _signature(rows[i])) for name, rows in columns.items())
        if prefix == "command_":
            result[key] += (("early_rejection", owner.command_early_rejections[i]),)
    return result


def _postings(native, cutoff):
    rows = {}
    for meta, counts in zip(native.posting_metadata.reshape(-1, 7),
                            native.posting_counts.reshape(-1, 2), strict=True):
        if int(meta[3]) < cutoff:
            key = tuple(map(int, meta))
            # One operation can debit fee and credit realized PnL in the same
            # bucket. Preserve both rows in journal order, never overwrite.
            ordinal=sum(k[:7] == key for k in rows)
            key=(*key,ordinal)
            rows[key] = tuple(map(int, counts))
    return rows


def _event_postings(result, event_id, cutoff):
    """Join original carry event -> received account report -> operation IDs."""
    orders = result.native.order_execution
    reports = orders.account_report_ids.reshape(-1, 2)
    selected = [i for i, ids in enumerate(reports) if int(ids[1]) == event_id]
    assert len(selected) <= 1
    operation_ids = set()
    for i in selected:
        assert bool(orders.account_report_delivered[i])
        economic, available, received = map(int, orders.account_report_times.reshape(-1, 3)[i])
        assert economic <= available <= received < cutoff
        lo, hi = map(int, orders.account_operation_ptr[i:i + 2])
        identifiers = tuple(map(int, orders.account_operation_ids[lo:hi]))
        assert identifiers and len(set(identifiers)) == len(identifiers)
        operation_ids.update(identifiers)
    postings = {meta: counts for meta, counts in _postings(result.native, cutoff).items()
                if meta[0] in operation_ids}
    assert {meta[0] for meta in postings} == operation_ids
    if selected:
        assert all(meta[2:4] == (economic, available) for meta in postings)
    return postings


def _history_rows(history, cutoff):
    assert history is not None and history.complete and history.schema_version == 1
    b, result = history.buffers, {}
    for i, clocks in enumerate(b["clocks"]):
        if int(clocks[0]) >= cutoff:
            continue
        key = (tuple(map(int, clocks)), int(b["kinds"][i]),
               tuple(map(int, b["identities"][i])))
        assert key not in result
        values = []
        for name, array in b.items():
            if name.endswith("_offsets"):
                continue
            offset = name.split("_", 1)[0] + "_offsets"
            if offset in b:
                lo, hi = map(int, b[offset][i:i + 2])
                selected = array[lo:hi]
            else:
                selected = array[i:i + 1]
            values.append((name, _signature(selected)))
        result[key] = tuple(values), history.issues[i]
    return result


def _coordinator_prefix(result, cutoff):
    package = result.native.order_execution.packages
    assert package is not None and package.audit_available
    rows = []
    for ids, valid, values, kind, reason in zip(
            package.trace_ids.reshape(-1, 3), package.trace_valid.reshape(-1, 3),
            package.trace_values.reshape(-1, 2), package.trace_kinds,
            package.trace_reasons, strict=True):
        if int(values[0]) < cutoff:
            rows.append((tuple(map(int, ids)), tuple(map(bool, valid)),
                         tuple(map(int, values)), kind, reason))
    return tuple(rows)


def _assert_prefix(a, actor_a, b, actor_b, cutoff, *, coordinator=False):
    x = tuple(row for row in actor_a.contexts if row[0] < cutoff)
    y = tuple(row for row in actor_b.contexts if row[0] < cutoff)
    assert x and x == y
    assert _table(a.native.order_execution, "command_", "command_times", cutoff,
                  identity="command_ids") == _table(
                      b.native.order_execution, "command_", "command_times", cutoff,
                      identity="command_ids")
    assert _postings(a.native, cutoff) == _postings(b.native, cutoff)
    assert _history_rows(a.observation_history, cutoff) == _history_rows(b.observation_history, cutoff)
    carry_a = {int(row[0]): tuple(map(int, row)) for row in
               a.native.carry_trace.reshape(-1, 9) if int(row[2]) < cutoff}
    carry_b = {int(row[0]): tuple(map(int, row)) for row in
               b.native.carry_trace.reshape(-1, 9) if int(row[2]) < cutoff}
    assert carry_a == carry_b
    if coordinator:
        assert _coordinator_prefix(a, cutoff) == _coordinator_prefix(b, cutoff)


def _grid(result, at):
    h, b = result.observation_history, result.observation_history.buffers
    indices = [i for i, (kind, clocks) in enumerate(zip(b["kinds"], b["clocks"], strict=True))
               if int(kind) == 4 and int(clocks[0]) == at]
    assert len(indices) == 1
    i = indices[0]
    assert bool(b["valid"][i]) and not h.issues[i]
    lo, hi = map(int, b["wallet_offsets"][i:i + 2])
    wallet = {tuple(map(int, key)): tuple(map(int, counts))
              for key, counts in zip(b["wallet_keys"][lo:hi], b["wallet_counts"][lo:hi], strict=True)}
    lo, hi = map(int, b["position_offsets"][i:i + 2])
    positions = {tuple(map(int, key)): int(lots) for key, lots in
                 zip(b["position_keys"][lo:hi], b["position_lots"][lo:hi], strict=True)}
    return wallet, positions, float(b["nav"][i])


def _fills(result):
    o = result.native.order_execution
    rows = []
    for i, count in enumerate(o.report_fill_delta_lots):
        if int(count) <= 0:
            continue
        assert all(o.report_keys_valid.reshape(-1, 2)[i])
        assert bool(o.report_sides_valid[i]) and bool(o.report_fill_price_valid[i])
        rows.append((int(o.report_times.reshape(-1, 3)[i, 0]),
                     int(o.report_keys.reshape(-1, 2)[i, 0]),
                     int(o.report_sides[i]) * int(count), int(o.report_fill_price_ticks[i])))
    return sorted(rows)


def _receipt(form, arm="baseline", *, payout=False):
    horizon = 25 if payout else 21
    value = receipt_request(form, pilot=True, as_of=horizon)
    growth = 2 if arm == "value" else 1
    deferred = arm == "available_later"
    events = []
    for event in value.carry_bundle.events:
        if event.event_id == 20_003:
            event = replace(event, rate=str(Decimal(growth) / 10) if form == "distribution"
                            else str(Decimal(1) + Decimal(growth) / 10))
            if deferred:
                event = replace(event, available_at=25, received_at=25)
        if deferred and form == "distribution" and event.kind == "claim_payment":
            event = replace(event, available_at=max(25, event.available_at),
                            received_at=max(25, event.received_at))
        if payout and arm == "payout_later" and event.event_id == 20_007:
            event = replace(event, available_at=25, received_at=25)
        events.append(event)
    products = []
    for event in value.product_bundle.events:
        if form == "share" and event.economic_at >= 20:
            factors = tuple(replace(f, fx_d1=(0.0, 1.0, float(Decimal(1) + Decimal(growth) / 10)),
                                    available_at=max(25, f.available_at) if deferred else f.available_at)
                            for f in event.risk.factors)
            event = replace(event, risk=replace(event.risk, factors=factors))
            if deferred:
                event = replace(event, available_at=max(25, event.available_at),
                                received_at=max(25, event.received_at))
        products.append(event)
    bundle = value.order_bundle
    if form == "share":
        updates = tuple(replace(u, available_at=25 if deferred else u.available_at,
                                received_at=25 if deferred else u.received_at,
                                hedge=replace(u.hedge, factor=replace(u.hedge.factor,
                                    available_at=25 if deferred else u.hedge.factor.available_at,
                                    fx_d1=(0.0, 1.0, float(Decimal(1) + Decimal(growth) / 10)))))
                        for u in bundle.package_bundle.hedge_updates)
        bundle = replace(bundle, package_bundle=replace(bundle.package_bundle, hedge_updates=updates))
        fx = value.risk_request.frame.fx
        final_price = 50 if deferred else 50 + growth * 5
        final_risk = replace(value.risk_request, frame=replace(value.risk_request.frame,
                             fx=fx[:2] + (replace(fx[2], value=float(final_price)),)))
    else:
        final_risk = value.risk_request
    return replace(value, carry_bundle=replace(value.carry_bundle, events=tuple(events)),
                   product_bundle=replace(value.product_bundle, events=tuple(products)),
                   order_bundle=replace(bundle, decision_times=(18, 21) if not payout else (18, 23, 24, 25)),
                   risk_request=final_risk, observation_plan=FinancialObservationPlan(
                       opening_at=0, grid_times=(18, 21) if not payout else (18, 23, 24, 25),
                       capture_events=True, maximum_snapshots=256))


def _receipt_ledger(form, growth, *, quote=Decimal("899.9")):
    receipt_units = Decimal(10 + growth) if form == "rebase" else Decimal(10)
    ratio = Decimal(1) + Decimal(growth) / 10 if form == "share" else Decimal(1)
    claim = Decimal(growth) if form == "distribution" else Decimal(0)
    debt, hedge, mark = Decimal(8), Decimal(-2), Decimal(50)
    nav = quote + (receipt_units * ratio + claim - debt) * mark + hedge * (mark - 50)
    delta = receipt_units * ratio + claim - debt + hedge
    return nav, delta, int(receipt_units * 100), int(claim * 100)


def _run_receipt(request):
    sealed = canonical_json(request)
    actor = _ActorTrace()
    try:
        result = run(request, strategy=actor, family="receipt_debt_hedge")
    finally:
        assert canonical_json(request) == sealed
    assert result.summary()["family"]["family"] == "receipt_debt_hedge"
    assert result.metadata["package_authority"] == "RUST_COORDINATOR_EXISTING_FINANCIAL_OWNER"
    return result, actor


@pytest.mark.parametrize("form", ("distribution", "rebase", "share"))
def test_u01_public_receipt_growth_value_and_availability(form):
    requests = tuple(_receipt(form, arm) for arm in ("baseline", "value", "available_later"))
    expected = tuple(_receipt_ledger(form, growth) for growth in (1, 2, 0))
    sealed = tuple(canonical_json(r) for r in requests)
    spec = tuple(family_spec(r, "receipt_debt_hedge").fingerprint for r in requests)
    assert len(set(spec)) == 1
    runs = tuple(_run_receipt(r) for r in requests)  # Exactly three native calls.
    for (result, actor), (nav, delta, receipts, claim) in zip(runs, expected, strict=True):
        wallet, positions, earlier_nav = _grid(result, 18)
        assert sum(wallet[(0, 0)][:2]) == 8_999_000
        assert wallet[(0, 1)] == (0, 0, 0, 800, 0, 0, 0)
        assert wallet[(0, 2)] == (1000, 0, 0, 0, 0, 0, 0)
        assert positions == {(0, 0): -200}
        assert earlier_nav == pytest.approx(float(_receipt_ledger(form, 0)[0]), rel=0, abs=1e-9)
        actual = balances(result)
        assert sum(actual[(0, 0)][:2]) == 8_999_000
        assert actual[(0, 1)] == (0, 0, 0, 800, 0, claim, 0)
        assert actual[(0, 2)] == (receipts, 0, 0, 0, 0, 0, 0)
        later_wallet, later_positions, later_nav = _grid(result, 21)
        assert later_wallet == actual and later_positions == {(0, 0): -200}
        assert later_nav == pytest.approx(float(nav), rel=0, abs=1e-9)
        assert _fills(result) == [(5, 0, 200, 50), (8, 1, 1000, 1), (10, 2, -200, 50)]
        assert result.native.order_execution.original_fill_count == 3
        assert result.native.order_execution.rejected_count == result.native.carry_rejected == 0
        assert result.nav == pytest.approx(float(nav), rel=0, abs=1e-9)
        assert result.summary()["product_risk_values"][0] == pytest.approx(
            (float(delta), 0.0), rel=0, abs=1e-10)
        assert actor.contexts
    for other in runs[1:]:
        _assert_prefix(*runs[0], *other, 20, coordinator=True)
    assert runs[1][0].nav - runs[0][0].nav == pytest.approx(50, rel=0, abs=1e-9)
    assert runs[0][0].nav - runs[2][0].nav == pytest.approx(50, rel=0, abs=1e-9)
    for result, _actor in runs[:2]:
        assert sum(int(row[0]) == 20_003 for row in result.native.carry_trace.reshape(-1, 9)) == 1
    assert all(int(row[0]) != 20_003 for row in runs[2][0].native.carry_trace.reshape(-1, 9))
    assert tuple(canonical_json(r) for r in requests) == sealed


def test_u01_distribution_payout_available_at_25_moves_claim_once():
    requests = (_receipt("distribution", payout=True),
                _receipt("distribution", "payout_later", payout=True))
    expected_nav = _receipt_ledger("distribution", 1, quote=Decimal("899.85"))[0]
    baseline, delayed = tuple(_run_receipt(r) for r in requests)  # Two native calls.
    _assert_prefix(*baseline, *delayed, 24, coordinator=True)
    assert _grid(baseline[0], 24)[0][(0, 1)] == (40, 0, 0, 800, 0, 60, 0)
    assert _grid(delayed[0], 24)[0][(0, 1)] == (0, 0, 0, 800, 0, 100, 0)
    for (result, _actor), available in zip((baseline, delayed), (24, 25), strict=True):
        assert _grid(result, 25)[0][(0, 1)] == (40, 0, 0, 800, 0, 60, 0)
        assert balances(result)[(0, 1)] == (40, 0, 0, 800, 0, 60, 0)
        for at in (23, 24, 25):
            wallet, positions, nav = _grid(result, at)
            assert wallet[(0, 1)][0] + wallet[(0, 1)][5] == 100
            assert sum(wallet[(0, 0)][:2]) == 8_998_500
            assert positions == {(0, 0): -300}
            assert nav == pytest.approx(float(expected_nav), rel=0, abs=1e-9)
        rows = [tuple(map(int, row)) for row in result.native.carry_trace.reshape(-1, 9)]
        assert [row for row in rows if row[0] == 20_007] == [(20_007, 24, available, 0, 1, 0, 40, 0, 0)]
        assert len([row for row in rows if row[0] == 20_003]) == 1
        assert all(row[0] != 20_008 for row in rows)
        posted = [(meta[3], meta[5], meta[6], after - before)
                  for meta, (before, after) in _event_postings(result, 20_007, 26).items()]
        assert sorted(posted) == [(available, 1, 0, 40), (available, 1, 5, -40)]
        assert result.nav == pytest.approx(float(expected_nav), rel=0, abs=1e-9)


def _retained_week():
    """Read the pilot's exact Jan1..Jan11 decimals without NumPy preparation."""
    from examples._q121_carry_inputs import CarryFacts
    from tools.q121_runtime.wfo163_data import ZIP_LIMIT, verify_archive

    def read(path, limit):
        if any(p.is_symlink() for p in (path, *path.parents)):
            raise ValueError(f"source custody traverses symlink: {path}")
        with path.open("rb") as stream:
            body = stream.read(limit + 1)
        if len(body) > limit:
            raise ValueError(f"source exceeds bounded read: {path}")
        return body

    review_path = ROOT / ".maturin/q121-16-3/attempt-001/market-facts-review-v3.json"
    review_bytes = read(review_path, 4 * 1024**2)
    if hashlib.sha256(review_bytes).hexdigest() != "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78":
        raise ValueError("original pilot fact-review revision changed")
    review = json.loads(review_bytes)
    facts, raw = {}, {}
    for kind, (name, archive_sha, csv_sha) in _SOURCE_PINS.items():
        path = ROOT / _SOURCE_FOLDER / kind / name
        digest, body = verify_archive(read(path, ZIP_LIMIT), read(path.with_suffix(".zip.CHECKSUM"), 512), name)
        if (digest, hashlib.sha256(body).hexdigest()) != (archive_sha, csv_sha):
            raise ValueError(f"{kind} archive/CSV revision changed")
        reviewed = [row for row in review["per_object"] if (row["kind"], row["month"]) == (kind, "2022-01")]
        if len(reviewed) != 1 or (reviewed[0]["archive_sha256"], reviewed[0]["csv_sha256"]) != (archive_sha, csv_sha):
            raise ValueError(f"{kind} does not join original pilot review")
        rows = list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
        header = _FUNDING_HEADER if kind == "funding" else _PRICE_HEADER
        if tuple(rows[0]) == header:
            rows = rows[1:]
        elif kind == "funding" or not rows[0][0].isdigit():
            raise ValueError(f"unexpected {kind} header")
        selected, source_rows, previous = [], [], -1
        for ordinal, row in enumerate(rows):
            if len(row) != len(header) or int(row[0]) <= previous:
                raise ValueError(f"invalid {kind} source row/order")
            previous = int(row[0])
            if not 1640995200000 <= previous < 1641859200000:
                continue
            at = previous * 1_000_000
            if kind == "funding":
                if int(row[1]) != 8:
                    raise ValueError("pilot funding interval changed")
                selected.append((at, row[2]))
            else:
                if previous % 3_600_000 or int(row[6]) != previous + 3_600_000 - 1:
                    raise ValueError(f"{kind} candle has no exact completed-hour clock")
                selected.append((at, row[1], row[4]))
            source_rows.append((ordinal, tuple(row)))
        facts[kind], raw[kind] = tuple(selected), tuple(source_rows)
    # Custody digest for these unchanged decimals, not historical request/RNG parity.
    identity = hashlib.sha256(json.dumps(
        ["U02_RETAINED_SHORT_PILOT_DECIMALS", _SOURCE_PINS, facts], sort_keys=True).encode()).hexdigest()
    return CarryFacts(facts["spot"], facts["perpetual"], facts["funding"], identity), raw


def _count(amount):
    return int((amount / _MONEY).to_integral_value(rounding=ROUND_HALF_EVEN))


def _funding_cases(facts, raw):
    assert DECISION == START + 1 == 1641168000000000001
    assert ENTRY == 1641171600000000000 and END == EXIT + 2
    value = make_request(facts, "funding", retention="audit")
    boundary, rate = next((at, rate) for at, rate in facts.funding if at > ENTRY)
    ordinal, record = next((ordinal, row) for ordinal, row in raw["funding"]
                           if int(row[0]) * 1_000_000 == boundary)
    assert (ordinal, record) == (7, ("1641196800013", "8", "0.00005084"))
    assert boundary == 1641196800013000000  # Keep the source's +13ms.
    reference_at = boundary // HOUR * HOUR - HOUR
    reference_record = next(row for _ordinal, row in raw["perpetual"]
                            if int(row[0]) * 1_000_000 == reference_at)
    assert reference_at == 1641193200000000000
    assert (reference_record[4], int(reference_record[6])) == ("3806.97", 1641196799999)
    entitlement = next(e for e in value.carry_bundle.events
                       if e.kind == "funding_entitlement" and e.economic_at == boundary)
    payment = next(e for e in value.carry_bundle.events
                   if e.kind == "funding_payment" and e.payload == (entitlement.event_id,))
    assert entitlement.reference == reference_record[4]
    assert entitlement.payload == (0, 0, 0) and entitlement.revision == payment.revision == 0
    assert entitlement.economic_at == entitlement.available_at == entitlement.received_at == boundary
    assert payment.economic_at == payment.available_at == payment.received_at == boundary
    assert payment.rate == rate and value.currencies[0].rounding == "half_even"
    assert Decimal(value.currencies[0].quantum) == _MONEY
    assert Decimal(value.instruments[0].quantity_quantum) == LOT
    assert value.instruments[0].multiplier == "1"
    entry_price = Decimal(next(o for at, o, _c in facts.perpetual if at == ENTRY))
    lots = int((Decimal(BUDGET) * _MONEY / (entry_price * LOT)).to_integral_value(rounding=ROUND_FLOOR))
    assert (entry_price, lots) == (Decimal("3804.58"), 5256)
    assert sum(Decimal(r) for _at, r in decision_view(facts)["rates"]) > 0
    new_rate, corrected_rate = str(Decimal(rate) + Decimal("0.0001")), str(Decimal(rate) + Decimal("0.0002"))
    changed = replace(value, carry_bundle=replace(value.carry_bundle, events=tuple(
        replace(e, rate=new_rate) if e.event_id == payment.event_id else e for e in value.carry_bundle.events)))
    correction = CarryEvent(event_id=900_164, kind="funding_correction", payload=(payment.event_id,),
        economic_at=boundary + 1, available_at=boundary + 1, received_at=boundary + 1,
        source_id=12116402, source_sequence=1, revision=1, causes=(payment.event_id,), rate=corrected_rate)
    assert correction.event_id not in {e.event_id for e in value.carry_bundle.events}
    corrected = replace(changed, carry_bundle=replace(changed.carry_bundle,
                        events=changed.carry_bundle.events + (correction,)))
    grids = tuple(sorted(set(value.observation_plan.grid_times) | {ENTRY, boundary - 1, boundary, boundary + 1}))
    requests = tuple(successor_request(replace(r, observation_plan=replace(r.observation_plan, grid_times=grids)),facts)
                     for r in (value, changed, corrected))
    # Seal eligible physical quantity and EACH rounded payment before execution.
    quantity, reference = -Decimal(lots) * LOT, Decimal(entitlement.reference)
    amounts = tuple(_count(-quantity * reference * Decimal(r)) for r in (rate, new_rate, corrected_rate))
    assert amounts[1] > amounts[0] and amounts[2] > amounts[1]
    binding = dict(raw_record=(ordinal, record), archive_revision=_SOURCE_PINS["funding"],
        reference_record=reference_record, reference_at=reference_at, boundary=boundary,
        entitlement=entitlement, payment=payment, correction=correction, lots=-lots,
        rates=(rate, new_rate, corrected_rate), amounts=amounts)
    return requests, binding


def _weekly_expected(request, facts, lots):
    """Finite literal ledger: one actual entry, one exit, per-payment rounding."""
    prices = {at: Decimal(o) for at, o, _c in facts.perpetual}
    quantity = Decimal(lots) * LOT
    fees = tuple(_count(abs(quantity) * prices[at] * Decimal("0.0004")) for at in (ENTRY, EXIT))
    realized = _count(quantity * (prices[EXIT] - prices[ENTRY]))
    entitlements = {e.event_id: e for e in request.carry_bundle.events if e.kind == "funding_entitlement"}
    payments, amounts = {}, {}
    for event in request.carry_bundle.events:
        if event.kind == "funding_payment":
            entitlement = entitlements[event.payload[0]]
            eligible = lots if ENTRY < entitlement.economic_at < EXIT else 0
            amount = _count(-Decimal(eligible) * LOT * Decimal(entitlement.reference) * Decimal(event.rate))
            payments[event.event_id] = (entitlement, amount)
            amounts[event.event_id] = (eligible, amount)
        elif event.kind == "funding_correction":
            entitlement, previous = payments[event.payload[0]]
            eligible = lots if ENTRY < entitlement.economic_at < EXIT else 0
            amount = _count(-Decimal(eligible) * LOT * Decimal(entitlement.reference) * Decimal(event.rate))
            amounts[event.event_id] = (eligible, amount - previous)
            payments[event.payload[0]] = (entitlement, amount)
    cash = 20_000 * 100_000_000 - sum(fees) + realized + sum(amount for _eligible, amount in amounts.values())
    return dict(cash=cash, fees=fees, realized=realized, funding=amounts,
                entry_price=prices[ENTRY],
                fills=[(ENTRY, 1, lots, int(prices[ENTRY] * 100)),
                       (EXIT, 1, -lots, int(prices[EXIT] * 100))])


def _run_week(request, facts):
    sealed = canonical_json(request)
    policy = FixedLotsWeeklyPolicy(facts, "funding")
    actor = _ActorTrace(policy)
    endpoint = QuantBTEndpoint.arbitrage("funding", weekly_family_spec(request, "funding"),
        input_mode="strategy", backend="rust", accounting_backend="native_currency_v1", report_level="audit")
    try:
        result = endpoint.simulate(financial_request=request, strategy=actor)
    finally:
        assert canonical_json(request) == sealed
    return result, actor


def test_u02_fixed_lots_successor_real_payment_and_correction_preserve_prefix():
    try:
        facts, raw = _retained_week()
    except (OSError, ValueError, KeyError) as error:
        pytest.fail(f"U02_SOURCE_JOIN_BLOCKED before simulate: {error}", pytrace=False)
    requests, binding = _funding_cases(facts, raw)
    expected = tuple(_weekly_expected(r, facts, binding["lots"]) for r in requests)
    sealed = tuple(canonical_json(r) for r in requests)
    source_identity, source_rows = facts.source_identity, canonical_json(facts)
    boundary = binding["boundary"]
    old, new, corrected_amount = binding["amounts"]
    checkpoints = []
    for index, oracle in enumerate(expected):
        cash_before = 20_000 * 100_000_000 - oracle["fees"][0]
        upl = Decimal(binding["lots"]) * LOT * (
            Decimal(binding["entitlement"].reference) - oracle["entry_price"])
        cash_paid = cash_before + (old if index == 0 else new)
        cash_corrected = cash_paid + (corrected_amount - new if index == 2 else 0)
        checkpoints.append({at: (cash, Decimal(cash) * _MONEY + upl) for at, cash in (
            (boundary - 1, cash_before), (boundary, cash_paid), (boundary + 1, cash_corrected))})
    runs = tuple(_run_week(r, facts) for r in requests)  # Exactly three native calls.
    baseline, mutated, corrected = runs
    for other in runs[1:]:
        _assert_prefix(*baseline, *other, boundary)
        assert baseline[1].policy.view == other[1].policy.view == decision_view(facts)
        assert [r for r in baseline[1].policy.decisions if r[0] < boundary] == [
            r for r in other[1].policy.decisions if r[0] < boundary]
        assert baseline[1].policy.commands == other[1].policy.commands
    _assert_prefix(*mutated, *corrected, boundary + 1)
    _assert_funding_accounting(runs,expected,requests,checkpoints,binding)
    assert tuple(canonical_json(r) for r in requests) == sealed
    assert facts.source_identity == source_identity and canonical_json(facts) == source_rows


def _assert_funding_accounting(runs,expected,requests,checkpoints,binding):
    old,new,corrected_amount=binding["amounts"]
    baseline,mutated,corrected=runs
    for (result, _actor), oracle, request, checkpoint in zip(runs, expected, requests, checkpoints, strict=True):
        assert _fills(result) == oracle["fills"]
        assert result.native.order_execution.original_fill_count == 2
        assert result.native.order_execution.rejected_count == 0
        orders = result.native.order_execution
        assert all(int(c) == 0 for c in orders.report_fee_currencies)
        fees = {int(identifier): int(count) for identifier, count in zip(
            orders.report_fee_report_ids, orders.report_fee_counts, strict=True)}
        assert len(fees) == len(orders.report_fee_counts) == 2
        actual_fees = sorted((int(time[0]), fees[int(ids[0])]) for time, ids, delta in zip(
            orders.report_times.reshape(-1, 3), orders.report_ids.reshape(-1, 6),
            orders.report_fill_delta_lots, strict=True) if int(delta) > 0)
        assert actual_fees == list(zip((ENTRY, EXIT), oracle["fees"], strict=True))
        assert balances(result).get((0, 0)) == (oracle["cash"], 0, 0, 0, 0, 0, 0)
        assert balances(result).get((0, 1), _ZERO) == _ZERO
        assert result.native.position_lots.tolist() == [0]
        assert result.native.position_realized_counts.tolist() == [oracle["realized"]]
        assert result.nav == pytest.approx(float(Decimal(oracle["cash"]) * _MONEY), rel=0, abs=1e-8)
        assert result.native.carry_rejected == result.native.carry_shortfalls == 0
        assert result.native.carry_pending_events == 0 and not result.native.carry_outstanding
        trace = {int(row[0]): tuple(map(int, row)) for row in result.native.carry_trace.reshape(-1, 9)}
        assert len(trace) == len(result.native.carry_trace.reshape(-1, 9))
        for identifier, (eligible, amount) in oracle["funding"].items():
            event = next(e for e in request.carry_bundle.events if e.event_id == identifier)
            assert trace[identifier] == (identifier, event.economic_at, event.available_at,
                                         0, 0, eligible, amount, 0, 0)
        entitlement = binding["entitlement"]
        assert trace[entitlement.event_id][5:8] == (binding["lots"], 0, 0)
        for at, (cash, nav) in checkpoint.items():
            wallet, positions, actual_nav = _grid(result, at)
            assert wallet[(0, 0)] == (cash, 0, 0, 0, 0, 0, 0)
            assert wallet.get((0, 1), _ZERO) == _ZERO
            assert positions == {(0, 0): binding["lots"]}
            assert actual_nav == pytest.approx(float(nav), rel=0, abs=1e-8)
        for meta, _counts in _postings(result.native, END + 1).items():
            assert meta[6] not in (3, 4, 5, 6)  # No invented debt/claims/payables.
    payment_id, correction_id = binding["payment"].event_id, binding["correction"].event_id
    for run_a, run_b, delta in ((baseline, mutated, new - old),
                               (mutated, corrected, corrected_amount - new)):
        assert balances(run_b[0])[(0, 0)][0] - balances(run_a[0])[(0, 0)][0] == delta > 0
        assert run_b[0].nav - run_a[0].nav == pytest.approx(float(Decimal(delta) * _MONEY), rel=0, abs=1e-8)
    assert expected[0]["funding"][payment_id][1] == old
    assert expected[1]["funding"][payment_id][1] == expected[2]["funding"][payment_id][1] == new
    assert expected[2]["funding"][correction_id][1] == corrected_amount - new
    for index, (result, _actor) in enumerate(runs):
        for identifier, amount in ((payment_id, (old, new, new)[index]),
                                   (correction_id, corrected_amount - new if index == 2 else 0)):
            postings = [(meta, after - before) for meta, (before, after) in
                        _event_postings(result, identifier, END + 1).items()]
            assert len(postings) == (1 if amount else 0)
            if postings:
                assert postings[0][0][4:] == (0, 0, 0, 0) and postings[0][1] == amount


def test_u02_literal_signed_and_separately_quantized_payment_controls():
    q, p = Decimal(-3), Decimal(100)
    old, new = (_count(-q * p * Decimal(r)) for r in ("0.001", "0.002"))
    assert (old, new, new - old) == (30_000_000, 60_000_000, 30_000_000)
    quantum = Decimal("0.01")
    rounded_old, rounded_new = (int((Decimal(r) / quantum).to_integral_value(rounding=ROUND_HALF_EVEN))
                                for r in ("0.005", "0.015"))
    assert rounded_new - rounded_old == 2
    assert int((Decimal("0.010") / quantum).to_integral_value(rounding=ROUND_HALF_EVEN)) == 1
