"""BAR1M policy boundary on a minute that can both arm and reverse."""
from dataclasses import replace

import pytest
from quantbt.contracts import ContractError

from quantbt.core.order_algorithms import AlgorithmTrailing, TrailingDistance
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_public_close import endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_market, protection_request


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_bar1m_rejects_trailing_instead_of_substituting_a_fixed_stop(path, feedback):
    request = protection_request()
    orders = request.financial.order_bundle
    bundle = orders.algorithm_bundle
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=3))
    task = replace(bundle.tasks[0], policy=policy)
    orders = replace(orders, algorithm_bundle=replace(bundle, tasks=(task,)))
    request = replace(request, financial=replace(request.financial, order_bundle=orders))
    with pytest.raises(ContractError, match="UNSUPPORTED_MODELED_BAR_PATH_PROTECTION.*ActualFillBracket"):
        endpoint().simulate(
            financial_request=request, market_inputs=protection_market(path, low="90"),
            strategy=TimedActor(), feedback_policy=feedback,
        )
