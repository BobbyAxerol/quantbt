"""One nanosecond across a low, then partial protection in a later minute."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import PRE_RECEIPT, RECEIPT, SECOND
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_request, fill_prices, protection_market


def _case(path, offset):
    # The first bar only touches 95 at its low. The second opens at 95.
    low = C2 + (40 if path == "OHLC" else 20) * SECOND
    request = cor12_request()
    orders = request.financial.order_bundle
    algorithms = orders.algorithm_bundle
    entry, = algorithms.tasks
    submit = low + offset - orders.profile.submit_latency_ns
    algorithms = replace(algorithms, tasks=(replace(entry, starts_at=submit, submit_at=submit),))
    request = replace(request, financial=replace(
        request.financial, order_bundle=replace(orders, algorithm_bundle=algorithms)))
    market = protection_market(path, low="95", volume="4")
    bars = [s.to_dict() for s in market.execution_minutes.rows]
    bars[1]["payload"].update(open="95", close="100", high="110", low="90", volume="13")
    return request, replace(market, execution_minutes=bundle("two", (bars,), assets=ASSETS))


class _Reader:
    def __init__(self):
        self.seen = set()
        self.views = []

    def on_order_event(self, context):
        obs = context.observations
        new = {int(row[0]) for row, code in zip(obs.received_report_ids.reshape(-1, 6),
                                               obs.received_report_codes.reshape(-1, 2), strict=True)
               if int(code[0]) == 3} - self.seen
        if new:
            self.seen.update(new)
            base = sum(context.known_balance_count(0, 1, b) for b in range(3))
            cash = sum(context.known_balance_count(0, 0, b) for b in range(3))
            self.views.append((context.received_at, len(new), base, cash))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("offset", (-1, 0, 1))
def test_partial_entry_before_seal_survives_restore_and_shares_next_cap(feedback, path, offset):
    request, market = _case(path, offset)
    reader = _Reader()
    whole = endpoint().simulate(financial_request=request, market_inputs=market,
                                strategy=reader, feedback_policy=feedback)
    first = 4 if offset <= 0 else 0
    # Protective children require all ten entry lots. The second minute's
    # thirteen lots must first finish entry, then cover TP (at most 4) and SL.
    remaining_entry = 10 - first
    exit_cap = 13 - remaining_entry
    tp = min(exit_cap, 4) if path == "OHLC" else 0
    sl = exit_cap - tp
    expected = [(C3, 1, 95, first)] if first else []
    expected.append((C4, 1, 95, remaining_entry))
    expected.extend((C4, -1, ticks, n) for ticks, n in ((106, tp), (91, sl)) if n)
    assert fill_prices(whole) == [item[1:] for item in expected]
    assert [(f["economic_at"], f["received_at"]) for f in fills(whole)] == [
        (clock, clock + 20) for clock, *_ in expected]
    base, cash, views = 0, 20_000, []
    for clock, side, price, lots in expected:
        base += side * lots
        cash -= side * lots * price
        count = 1
        if feedback == "SEALED_BATCH_FEEDBACK" and views and views[-1][0] == clock + 20:
            count += views.pop()[1]
        views.append((clock + 20, count, base, cash))
    assert reader.views == views
    assert balances(whole)[(0, 1)][:3] == (0, base, 0)
    assert balances(whole)[(0, 0)][:3] == (cash, 0, 0)

    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    before = _Reader()
    with Bar1MCloseStreamV1(prepared, horizon=PRE_RECEIPT) as warm:
        warm.drain(before)
        assert not before.seen and PRE_RECEIPT == RECEIPT - 1
        assert fill_prices(warm.result()) == ([(1, 95, 4)] if first else [])
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(before.views).encode())
        warm.append(END, expected_generation=0)
        warm.drain(before)
        assert facts(warm.result(finalize=True)) == facts(whole)
        assert before.views == views
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=checkpoint.fingerprint,
                                              caller_schema=CALLER)
    with cold:
        assert json.loads(caller) == []
        restored = _Reader()
        cold.append(END, expected_generation=0)
        cold.drain(restored)
        assert facts(cold.result(finalize=True)) == facts(whole)
        assert restored.views == views
        assert cold.continuation_work()["inherited_nonzero_fills"] == int(bool(first))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_same_known_prefix_cannot_authorize_restore_under_the_other_path(feedback):
    # Both commands arrive one second before the earlier of the two lows.
    # By the second seal the private ledger differs, while only four entry
    # lots are public. Neither checkpoint can be read under the other path.
    cases = {}
    for path, offset in (("OHLC", -21 * SECOND), ("OLHC", -SECOND)):
        request, market = _case(path, offset)
        prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
        reader = _Reader()
        with Bar1MCloseStreamV1(prepared, horizon=C4 + 19) as warm:
            warm.drain(reader)
            assert reader.views == [(RECEIPT, 1, 4, 19_620)]
            private = warm.result()
            assert sum(balances(private)[(0, 0)][:3]) == (19_747 if path == "OHLC" else 19_687)
            caller = json.dumps([reader.views, sorted(reader.seen)]).encode()
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        cases[path] = prepared, checkpoint, request, market
    for path, (prepared, checkpoint, request, market) in cases.items():
        other = cases["OLHC" if path == "OHLC" else "OHLC"][0]
        with pytest.raises(ValueError, match="checkpoint seal, plan or caller codec mismatch"):
            Bar1MCloseStreamV1.restore(other, checkpoint, expected_sha256=checkpoint.fingerprint,
                                       caller_schema=CALLER)
        whole_reader = _Reader()
        whole = endpoint().simulate(financial_request=request, market_inputs=market,
                                    strategy=whole_reader, feedback_policy=feedback)
        cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=checkpoint.fingerprint,
                                                 caller_schema=CALLER)
        with cold:
            views, seen = json.loads(caller)
            restored = _Reader()
            restored.views = list(map(tuple, views))
            restored.seen = set(seen)
            cold.append(END, expected_generation=0)
            cold.drain(restored)
            assert facts(cold.result(finalize=True)) == facts(whole)
            assert restored.views == whole_reader.views
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
