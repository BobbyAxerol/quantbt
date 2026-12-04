"""A197E: failed callback work getters must respect pending BAR publication."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_modeled_suffix import PRE_RECEIPT
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request


def read_or_denial(read_count):
    try:
        return ("exposed fill count", read_count())
    except RuntimeError as error:
        assert getattr(error, "quantbt_financial_partial", None) is None
        return ("denied", str(error))


def probe(prepared, feedback):
    prefix = []
    with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
        while (view := owner.advance_orders()) is not None:
            holdings = tuple(
                sum(view.known_balance_count(0, currency, bucket) for bucket in range(3))
                for currency in (0, 1)
            )
            ids = tuple(map(int, view.received_report_ids))
            prefix.append((view.received_at, holdings, ids))
            if view.received_at != PRE_RECEIPT:
                assert view.received_at < PRE_RECEIPT
                owner.submit_orders(())
                continue
            assert holdings == (20_000, 0)
            sell = place(30, 0, side=-1, price=105, lots=6).command
            with pytest.raises(ValueError, match="MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY") as denied:
                owner.submit_orders((sell,))
            assert getattr(denied.value, "quantbt_financial_partial", None) is None

            with pytest.raises(RuntimeError, match="modeled BAR publication"):
                owner.result()
            continuation = read_or_denial(
                lambda: owner.continuation_work()["physical_suffix"].original_nonzero_fills,
            )
            native = read_or_denial(
                lambda: owner._open().financial_actual_work_snapshot().original_nonzero_fills,
            )
            return prefix, str(denied.value), {"continuation": continuation, "native": native}
    pytest.fail("The registered pre-publication decision was not delivered")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_failed_callback_cannot_read_private_modeled_bar_work(feedback):
    request = cor12_request()
    financial = request.financial
    orders = financial.order_bundle
    request = replace(request, financial=replace(
        financial, order_bundle=replace(orders, profile=replace(orders.profile, maximum_orders=3)),
    ))

    results = {
        low: probe(prepare_bar1m_close(request, cor12_market(low=low), feedback_policy=feedback), feedback)
        for low in ("90", "94")
    }
    assert results["90"][:2] == results["94"][:2]  # Same client prefix and submit rejection.
    work = {low: result[2] for low, result in results.items()}
    assert work["90"] == work["94"], work
    assert all(
        kind == "denied" and "modeled BAR publication" in reason
        for kind, reason in work["90"].values()
    ), work
