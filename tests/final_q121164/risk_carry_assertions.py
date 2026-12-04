"""Cold assertions for the bounded U05/U06/U07 branches; no execution helpers."""

from fractions import Fraction
import math


RISK_FIELDS = (
    "nav", "eligible_collateral", "gross_exposure", "initial_margin",
    "maintenance_margin", "initial_shortfall", "maintenance_shortfall",
    "currency_shortfall_risk_value",
)


def near(actual, expected):
    assert isinstance(actual, (float, int)) and not isinstance(actual, bool)
    assert math.isfinite(actual)
    target = float(expected)
    # Frozen request164/component tolerance, not a new global epsilon.
    assert abs(actual - target) <= 1e-8 + 1e-12 * max(abs(actual), abs(target))


def account(native, wallet, lots, basis):
    assert native.balance_keys.reshape(-1, 2).tolist() == [[0, 0]]
    assert native.balance_counts.reshape(-1, 7).tolist() == [list(wallet)]
    assert native.position_keys.reshape(-1, 2).tolist() == ([[0, 0]] if lots else [])
    assert native.position_lots.tolist() == ([lots] if lots else [])
    assert native.position_realized_counts.tolist() == ([0] if lots else [])
    assert native.position_basis.tolist() == ([float(basis)] if lots else [])
    assert native.capital_flows.size == native.transfer_claims.size == 0
    assert not native.risk_discrepancies


def reservation(native, expected):
    output = native.order_execution
    ids = output.reserve_ids.reshape(-1, 2).tolist()
    assert output.reserve_ids_valid.all()
    assert output.reserve_currencies.tolist() == [0] * len(expected)
    assert [(row[0], count) for row, count in zip(
        ids, output.reserve_counts.tolist(), strict=True)] == expected
    tokens = [(row[1], row[0], count) for row, (_, count) in zip(ids, expected, strict=True)]
    assert native.reservation_resources.reshape(-1, 3).tolist() == [
        [token, 0, count] for token, _, count in tokens
    ]
    metadata = native.reservation_metadata_u64.reshape(-1, 4).tolist()
    assert [row[:3] for row in metadata] == [[token, 0, oid] for token, oid, _ in tokens]
    order_ids = output.order_ids.reshape(-1, 6).tolist()
    valid = output.order_ids_valid.reshape(-1, 6).tolist()
    assert [(row[0], row[3]) for row, mask in zip(order_ids, valid, strict=True) if mask[3]] == [
        (oid, token) for token, oid, _ in tokens
    ]


def order(output, oid, *, revision, total, quantities, lifecycle, terminal=None, price=100):
    ids = output.order_ids.reshape(-1, 6).tolist()
    index, = [i for i, row in enumerate(ids) if row[0] == oid]
    assert ids[index][:3] == [oid, oid, revision]
    assert output.order_ids_valid.reshape(-1, 6)[index, :3].all()
    assert output.order_quantities_valid.reshape(-1, 8)[index].all()
    assert output.order_quantities.reshape(-1, 8)[index].tolist() == list(quantities)
    assert output.order_terms_valid.reshape(-1, 2)[index].all()
    assert output.order_terms.reshape(-1, 2)[index].tolist() == [total, price]
    assert output.order_keys.reshape(-1, 2)[index].tolist() == [0, 0]
    assert output.order_sides[index] == 1
    codes = output.order_codes.reshape(-1, 6)[index].tolist()
    valid = output.order_codes_valid.reshape(-1, 6)[index].tolist()
    assert codes[:5] == [0, 1, 0, lifecycle, 0]
    assert valid[:5] == [True] * 5
    assert valid[5] is (terminal is not None)
    if terminal is not None:
        assert codes[5] == terminal


def reports(output, expected, fee_counts):
    """Rows: order, command, revision, kind, clock, quantities, reason."""
    ids = output.report_ids.reshape(-1, 6).tolist()
    codes = output.report_codes.reshape(-1, 2).tolist()
    times = output.report_times.reshape(-1, 3).tolist()
    quantities = output.report_quantities.reshape(-1, 5).tolist()
    assert output.report_ids_valid.reshape(-1, 6)[:, :5].all()
    assert output.report_keys_valid.all() and output.report_quantities_valid.all()
    assert output.report_codes_valid.reshape(-1, 2)[:, 0].all()
    assert output.report_sides_valid.all()
    assert output.report_sides.tolist() == [1] * len(expected)
    assert output.report_keys.reshape(-1, 2).tolist() == [[0, 0]] * len(expected)
    observed = [(row[1], row[3], row[4], code[0], tuple(clock), tuple(counts), reason)
                for row, code, clock, counts, reason in zip(
                    ids, codes, times, quantities, output.report_reasons, strict=True)]
    assert observed == expected
    fills = [i for i, code in enumerate(codes) if code[0] == 3]
    assert output.original_fill_count == len(fills)
    assert output.report_count == len(expected) and output.correction_count == 0
    assert output.rejected_count == sum(row[3] == 2 for row in expected)
    assert output.report_fill_delta_lots.tolist() == [int(i in fills) for i in range(len(ids))]
    assert output.report_fill_price_valid.tolist() == [i in fills for i in range(len(ids))]
    assert output.report_fee_report_ids.tolist() == [ids[i][0] for i in fills]
    assert output.report_fee_currencies.tolist() == [0] * len(fills)
    assert output.report_fee_counts.tolist() == fee_counts
    for i in fills:
        assert codes[i][1] == 1 and output.report_codes_valid.reshape(-1, 2)[i, 1]
        assert output.report_fill_price_ticks[i] == (10 if ids[i][1] == 100000 else 100)
        assert times[i] == [expected[i][4][0]] * 3


def journal(native, opening, terminal, *, fills=(), interest=0):
    """Reconcile every posting and real position change, including error prefixes."""
    meta = native.posting_metadata.reshape(-1, 7).tolist()
    counts = native.posting_counts.reshape(-1, 2).tolist()
    assert len(meta) == len(counts) == native.posting_count == native.audit_posting_rows
    position_meta = native.position_posting_keys.reshape(-1, 6).tolist()
    position_lots = native.position_posting_lots.reshape(-1, 2).tolist()
    bases = native.position_posting_basis.reshape(-1, 2).tolist()
    assert len(position_meta) == len(position_lots) == len(bases) == len(fills)
    by_operation = {}
    for row, change, entry, (at, before, after, fee, price) in zip(
            position_meta, position_lots, bases, fills, strict=True):
        operation, source, economic, available, owner, instrument = row
        assert source == operation and (economic, available, owner, instrument) == (at, at, 0, 0)
        assert change == [before, after] and after - before == 1
        assert entry == [float(price if before else 0), float(price)]
        assert operation not in by_operation
        by_operation[operation] = (at, -fee)
    wallet = list(opening)
    expenses, accrued = [], 0
    groups = []
    for row, pair in zip(meta, counts, strict=True):
        operation, source, economic, available, owner, currency, bucket = row
        assert source == operation and owner == currency == 0
        assert economic == available and bucket in (0, 1, 4)
        if not groups or groups[-1][0] != operation:
            assert operation not in [group[0] for group in groups]
            groups.append((operation, economic, []))
        assert groups[-1][1] == economic
        groups[-1][2].append((bucket, pair))
    for operation, at, postings in groups:
        owned = sum(wallet[:3])
        old_interest = wallet[4]
        assert len({bucket for bucket, _ in postings}) == len(postings)
        for bucket, (before, after) in postings:
            assert wallet[bucket] == before
            wallet[bucket] = after
        assert wallet[2:4] == list(opening[2:4]) and wallet[5:] == list(opening[5:])
        delta = sum(wallet[:3]) - owned
        if operation in by_operation:
            assert (at, delta) == by_operation.pop(operation)
            expenses.append((at, delta))
        else:
            assert delta == 0, "cash changed without an actual fill"
        accrued += wallet[4] - old_interest
    assert not by_operation
    assert expenses == [(at, -fee) for at, _, _, fee, _ in fills]
    assert accrued == interest and wallet == list(terminal)
    assert native.last_committed_operation == (groups[-1][0] if groups else None)


def risk(native, at, status, expected, *, revision):
    report = native.risk_summary()
    assert report is not None and report["schema_version"] == 1
    assert report["as_of"] == at and report["risk_currency"] == 0
    actual = report["actual"]
    unit, = actual["units"]
    assert actual["status"] == unit["status"] == status
    assert unit["account"] == 0 and unit["profile_revision"] == revision
    assert actual["flags"]["unavailable"] is (status == "Unavailable")
    assert unit["flags"]["unavailable"] is (status == "Unavailable")
    assert bool(unit["issues"]) is (status == "Unavailable")
    assert native.risk_unit_keys.tolist() == [0]
    values, = native.risk_unit_values.reshape(-1, 8).tolist()
    masks, = native.risk_unit_valid.reshape(-1, 8).tolist()
    for name, target, value, valid in zip(RISK_FIELDS, expected, values, masks, strict=True):
        assert valid is (target is not None)
        if target is None:
            assert unit[name] is None and value == 0.0
        else:
            near(unit[name], target)
            near(value, target)
    return unit


def snapshots(native, request, *, complete):
    """Inspect source IDs/clocks and native valuation masks without replaying."""
    history = native.observation_history
    assert history is not None and history.schema_version == 1
    assert history.complete is complete
    clocks = history.clocks.reshape(-1, 4).tolist()
    identities = history.identities.reshape(-1, 3).tolist()
    kinds = history.kinds.tolist()
    external = {}
    bundle = request.order_bundle
    events = (*bundle.scheduled_commands, *bundle.opportunities,
              *(() if bundle.package_bundle is None else bundle.package_bundle.risk_updates),
              *(request.carry_bundle.events if request.carry_bundle else ()))
    for event in events:
        if event.available_at <= request.as_of:
            assert event.event_id not in external
            external[event.event_id] = event
    seen, rows = set(), []
    assert len(clocks) == len(identities) == len(kinds) == len(history.issues)
    assert kinds[0] == 0 and clocks[0] == [0] * 4
    if complete:
        assert kinds[-1] == 5 and clocks[-1] == [request.as_of] * 4
    assert [clock[0] for clock, kind in zip(clocks, kinds, strict=True) if kind == 4] == list(
        request.observation_plan.grid_times)
    for i, (clock, identity, kind) in enumerate(zip(clocks, identities, kinds, strict=True)):
        sampled, economic, available, received = clock
        assert economic <= available <= received and available <= sampled <= request.as_of
        assert i == 0 or sampled >= clocks[i - 1][0]
        if kind in (0, 4, 5):
            assert identity == [0, 0, 0] and clock == [sampled] * 4
        else:
            assert kind == 1 and identity[0] not in seen
            seen.add(identity[0])
            if identity[0] in external:
                event = external[identity[0]]
                assert identity == [event.event_id, event.source_id, event.source_sequence]
                assert clock[1:] == [event.economic_at, event.available_at, event.received_at]
            else:
                assert identity[1:] == [(1 << 63) | identity[0], 0]
        w0, w1 = history.wallet_offsets[i:i + 2].tolist()
        p0, p1 = history.position_offsets[i:i + 2].tolist()
        a0, a1 = history.account_offsets[i:i + 2].tolist()
        t0, t1 = history.price_offsets[i:i + 2].tolist()
        assert history.wallet_keys.reshape(-1, 2)[w0:w1].tolist() == [[0, 0]]
        wallet, = history.wallet_counts.reshape(-1, 7)[w0:w1].tolist()
        assert history.position_keys.reshape(-1, 2)[p0:p1].tolist() in ([], [[0, 0]])
        lots = int(history.position_lots[p0]) if p1 > p0 else 0
        assert history.account_ids[a0:a1].tolist() == [0]
        valid = bool(history.valid[i])
        assert history.account_valid[a0:a1].tolist() == [valid]
        if valid:
            assert not history.issues[i]
            near(float(history.account_nav[a0]), float(history.nav[i]))
        else:
            assert history.issues[i] and math.isnan(float(history.nav[i]))
            assert math.isnan(float(history.account_nav[a0]))
        prices = {tuple(key): (value, tuple(times)) for key, value, times in zip(
            history.price_keys.reshape(-1, 2)[t0:t1].tolist(),
            history.price_values[t0:t1].tolist(),
            history.price_clocks.reshape(-1, 3)[t0:t1].tolist(), strict=True)}
        assert set(prices) == {(0, 0), (1, 0)} and prices[(0, 0)] == (1.0, (0, 0, 100))
        assert history.flow_counts[i] == 0
        rows.append(dict(clock=tuple(clock), kind=kind, event=identity[0], wallet=tuple(wallet),
                         lots=lots, nav=float(history.nav[i]), valid=valid, mark=prices[(1, 0)]))
    assert set(external) <= seen
    return rows


def checkpoint(rows, at, wallet, lots, nav):
    row, = [row for row in rows if row["clock"][0] == at and row["kind"] in (4, 5)]
    assert row["wallet"] == wallet and row["lots"] == lots and row["valid"]
    near(row["nav"], Fraction(nav))
