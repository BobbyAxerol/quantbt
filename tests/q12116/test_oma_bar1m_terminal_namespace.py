"""A197D private BAR terminal and callback namespace regression."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import bundle
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_multi_close import C4, fill_facts
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C3
from tests.q12116.test_oma_bar1m_suffix_protection import ENTRY, protection_market, protection_request


CALLBACK_AT = C4 + 19
NAMESPACE_DENIAL = "external command overlaps algorithm namespace"


def terminal_plan(feedback, second_low):
    request = protection_request(activation="full_fill", lots=2)
    financial = request.financial
    orders = financial.order_bundle
    task, = orders.algorithm_bundle.tasks
    request = replace(
        request,
        financial=replace(
            financial,
            order_bundle=replace(
                orders,
                profile=replace(orders.profile, maximum_orders=16, maximum_reports_per_order=2),
            ),
        ),
    )

    # First BAR: parent ACK + a one-lot partial consume its report budget.
    # Second BAR: only low 94 lets the still-working 95 limit touch again.
    market = protection_market("OHLC", low="94", open_price="95", volume="1")
    bars = [row.to_dict() for row in market.execution_minutes.rows]
    bars[1]["payload"].update(high="100", low=second_low, volume="1")
    market = replace(market, execution_minutes=bundle("a197d-terminal-namespace", (bars,), assets=ASSETS))
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)

    # Reserved upper bound is inclusive. Native can never generate this ID:
    # actual generated command ordinals are 0 through maximum_actions - 1.
    command = replace(
        place(30, 0, price=95, lots=1).command,
        command_id=task.command_id_base + task.maximum_actions,
    )
    return prepared, command


def view_fact(view):
    holdings = tuple(
        sum(view.known_balance_count(0, currency, bucket) for bucket in range(3))
        for currency in (0, 1)
    )
    reports = tuple(tuple(map(int, row)) for row in view.received_report_ids.reshape(-1, 6))
    return view.received_at, holdings, reports


def check_terminal_control(prepared, feedback, second_low):
    """Prove which private branch actually failed, apart from the probe."""
    expected_first_fill = [(ENTRY, C3, C3, C3 + 20, 95, 1)]
    prefix = []
    with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
        try:
            while (view := owner.advance_orders()) is not None:
                if view.received_at <= CALLBACK_AT:
                    prefix.append(view_fact(view))
                owner.submit_orders(())
        except ValueError as error:
            assert second_low == "94", str(error)
            assert "MODELED_BAR_PATH_EXECUTION_TERMINAL" in str(error)
            partial = error.quantbt_financial_partial
            touch, = partial.modeled_bar_path_fills_v1()["rows"]
            assert (touch["bar_close_at"], touch["price_ticks"]) == (C3, 95)
            work = owner.continuation_work()["physical_suffix"]
            assert work.original_nonzero_fills == 1
            assert owner._open().financial_actual_work_snapshot().original_nonzero_fills == 1
        else:
            assert second_low == "96", "Low94 did not enter the private terminal branch"
            assert fill_facts(owner.result(finalize=True)) == expected_first_fill

    assert prefix[-1][:2] == (CALLBACK_AT, (19_905, 1))
    assert len(prefix[-1][2]) == 2  # Parent ACK and first partial fill.
    return prefix


def probe_submit(prepared, command, feedback):
    prefix = []
    with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
        while (view := owner.advance_orders()) is not None:
            assert view.received_at <= CALLBACK_AT
            prefix.append(view_fact(view))
            if view.received_at != CALLBACK_AT:
                owner.submit_orders(())
                continue
            try:
                assert owner.submit_orders((command,)) is None
            except ValueError as error:
                # Actual exchange economics remain private before publication.
                assert getattr(error, "quantbt_financial_partial", None) is None
                return prefix, (type(error), str(error))
            return prefix, (None, "staged")
    pytest.fail("The registered pre-publication decision was not delivered")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_cor12_terminal_keeps_prepublication_namespace_denial_identical(feedback):
    controls = {}
    submissions = {}
    for low in ("94", "96"):
        prepared, command = terminal_plan(feedback, low)
        controls[low] = check_terminal_control(prepared, feedback, low)
        prefix, submissions[low] = probe_submit(prepared, command, feedback)
        assert prefix == controls[low]

    assert controls["94"] == controls["96"]
    assert submissions["94"] == submissions["96"], submissions
    error_type, message = submissions["94"]
    assert error_type is ValueError and NAMESPACE_DENIAL in message, submissions
