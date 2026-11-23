"""Independent fixed-case money, journal, horizon and received-view assertions."""
from tests.q12116.public_clause_fixtures import algorithms


def journal(native, balances, opening):
    state = {(currency, 0): count for currency, count in opening.items()}
    metadata = native.posting_metadata.reshape(-1, 7)
    values = native.posting_counts.reshape(-1, 2)
    for key, value in zip(metadata, values, strict=True):
        _, _, economic, available, account, currency, bucket = map(int, key)
        before, after = map(int, value)
        assert account == 0 and 0 <= bucket < 7 and 0 <= economic <= available <= 100
        identity = (currency, bucket)
        assert before == state.get(identity, 0)
        state[identity] = after
    for (account, currency), row in balances.items():
        assert account == 0
        assert tuple(state.get((currency, bucket), 0) for bucket in range(7)) == row
    return len(metadata)


def check(result, case, callback_rows=()):
    native = result.native
    assert native.status == 'COMPLETE'
    assert native.valuation_issues == [] and native.risk_discrepancies == []
    balances = algorithms.balances(result)
    fills = algorithms.fills(result)
    if case in ('C01Q', 'C01E'):
        lot0, fees, cash = {'C01Q': (5, [30, 60, 36, 72], 99202),
                           'C01E': (10, [60, 60, 72, 72], 99736)}[case]
        assert balances == {(0, 0): (cash, 0, 0, 0, 0, 0, 0)}
        assert [(r['economic_at'], r['side'], r['fill_delta_lots'], r['fill_price_ticks']) for r in fills] == [
            (5, 1, lot0, 100), (6, -1, 3, 100), (20, -1, lot0, 120), (21, 1, 3, 120)]
        orders = native.order_execution
        assert orders.report_fee_counts.ravel().tolist() == fees
        assert orders.report_fee_currencies.ravel().tolist() == [0] * 4
        assert orders.report_fee_report_ids.ravel().tolist() == [r['report_id'] for r in fills]
        assert native.position_keys.reshape(-1, 2).tolist() == [[0, 0], [0, 1]]
        assert native.position_lots.ravel().tolist() == [0, 0]
        assert abs(result.nav - cash / 100) <= 1e-10
        positions = {}
        transitions = []
        for key, value in zip(native.position_posting_keys.reshape(-1, 6),
                              native.position_posting_lots.reshape(-1, 2), strict=True):
            _, _, economic, available, account, instrument = map(int, key)
            before, after = map(int, value)
            assert account == 0 and economic == available and economic in (5, 6, 20, 21)
            assert before == positions.get(instrument, 0)
            positions[instrument] = after
            transitions.append((instrument, before, after))
        assert transitions == [(0, 0, lot0), (1, 0, -3), (0, lot0, 0), (1, -3, 0)]
        monetary_rows = journal(native, balances, {0: 100000})
        return dict(case=case, cash_counts=cash, fee_counts=fees, fills=4, positions=[0, 0],
            monetary_postings=monetary_rows, position_transitions=transitions)
    if case == 'C02':
        assert [(r['economic_at'], r['fill_delta_lots']) for r in fills] == [(3, 1)]
        algorithms.assert_finances(result, quote=19900, base=1)
        summary = result.summary()
        task, = summary['algorithms']['tasks']
        assert task['actor_known_status'] == 'Incomplete'
        assert task['reason'] == 'DEADLINE_INCOMPLETE'
        assert task['counts']['original_target_count'] == 5
        assert task['counts']['actual_filled_count'] == 1
        assert task['actual_original_completion'] == .2
        placed = [r for r in algorithms.commands(result) if r['command_kind'] == 0]
        assert placed and all(r['style'] == 1 and r['price_ticks'] == 100 and r['requested_at'] < 17 for r in placed)
        return dict(case=case, fills=1, target=5, completion=.2, task_status=task['actor_known_status'],
            reason=task['reason'], quote=19900, base=1,
            monetary_postings=journal(native, balances, {0: 20000}))
    if case in ('C03', 'C04'):
        quote = 19500 if case == 'C03' else 19495
        assert (11, 0) in callback_rows
        assert all(known == 0 for at, known in callback_rows if at < 12)
        assert any(at >= 12 and known == 5 for at, known in callback_rows)
        assert len(fills) == 1 and (fills[0]['economic_at'], fills[0]['received_at']) == (10, 12)
        assert fills[0]['fill_price_ticks'] == (100 if case == 'C03' else 101)
        algorithms.assert_finances(result, quote=quote, base=5)
        return dict(case=case, quote=quote, base=5, fill_economic_at=10, fill_received_at=12,
            callback_rows=list(callback_rows), prefix_before12=[r for r in callback_rows if r[0] < 12],
            monetary_postings=journal(native, balances, {0: 20000}))
    raise ValueError('unknown fixed public-clause oracle')
