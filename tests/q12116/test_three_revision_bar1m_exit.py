"""A resting sell crosses three BAR1M revisions without spending its lots twice."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import (
    Bar1MCloseCheckpointV1,
    Bar1MCloseStreamV1,
)
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    LATENCY,
    LifecycleActor,
    amend,
    execute,
    fill_rows,
    lifecycle_market,
    lifecycle_request,
    schedule,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import LATE, ZERO
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3

C5 = C4 + MINUTE
END = C5 + 100


def three_prices(last):
    third = replace(amend(total=3, price=110), command_id=41, revision_id=3)
    timed = (
        *schedule(amend(total=3, price=109), LATE, lots=3),
        (LATE + MINUTE - LATENCY["amend"], third),
    )
    seed = lifecycle_request(timed, base=3)
    component = seed.financial
    orders = component.order_bundle
    request = replace(
        seed,
        financial=replace(
            component,
            as_of=END,
            order_bundle=replace(
                orders, decision_times=(*orders.decision_times, C5 + 19)
            ),
            fx=tuple(replace(p, maximum_age_ns=END) for p in component.fx),
        ),
    )
    market = lifecycle_market(volume="1", next_open="109")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[-1]["effective_to_ns"] = START + C5
    bars.append(
        row(
            "trade",
            START + C4,
            START + C5,
            START + C5 + 1,
            index=2,
            price=last,
            volume="1",
        )
    )
    return (
        timed,
        request,
        replace(
            market,
            execution_interval=DataIntervalV1(START + C2, START + C5),
            execution_minutes=bundle("three-prices", (bars,), assets=ASSETS),
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C4 - 1, C4 + 19))
@pytest.mark.parametrize("last", ("109", "110", "111"))
def test_one_lot_per_revision_across_second_amend(feedback, cutoff, last):
    timed, request, market = three_prices(last)
    whole, actor = execute(request, market, timed, feedback)
    expected = [(1, 108, 1, C3, C3, C3 + 20), (2, 109, 1, C4, C4, C4 + 20)]
    taken = int(last) >= 110
    if taken:
        expected.append((3, int(last), 1, C5, C5, C5 + 20))
    assert fill_rows(whole) == expected
    assert balances(whole)[0, 0] == (20217 + (int(last) if taken else 0), *ZERO[1:])
    assert balances(whole)[0, 1] == (0, int(not taken), *ZERO[2:])
    changes = [r for r in reports(whole) if r["report_kind"] == AMENDED]
    assert [
        (r["revision_id"], r["filled_count"], r["working_count"], r["received_at"])
        for r in changes
    ] == [(2, 1, 2, C3 + 20), (3, 2, 1, C4 + 20)]
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    before = LifecycleActor(timed)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(before)
        count = 1 if cutoff < C4 else 2
        assert len(fills(warm.result())) == count
        assert before.first_receipt == {
            i: at for i, at in actor.first_receipt.items() if at <= cutoff
        }
        checkpoint = warm.checkpoint(
            caller_schema=CALLER, caller_state=before.caller_bytes()
        )
    packet = Bar1MCloseCheckpointV1.from_manifest(
        checkpoint.manifest(), checkpoint.packet
    )
    cold, saved = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER
    )
    with cold:
        restored = LifecycleActor.restore(timed, saved)
        cold.append(END, expected_generation=0)
        cold.drain(restored)
        result = cold.result(finalize=True)
        assert (
            cold.continuation_work()["physical_suffix"].original_nonzero_fills
            == len(expected) - count
        )
        assert facts(result) == facts(whole)
        assert fill_rows(result) == expected
        assert restored.caller_bytes() == actor.caller_bytes()
