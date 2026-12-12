"""A terminal flat receipt can unlock another cohort at the same cutoff."""
from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.alpha_portfolio.netted_intents import NettedAlphaIntentsV1, NettedTargetBatchV1
from tests.q12116.test_netted_alpha_intents import PX, market, fill_rows
from tests.q12116.test_netted_risk_attribution import _run
from tests.test_mac_p11_joint import _qualified_request


@pytest.mark.parametrize("cut", [None, 17])
def test_flat_ack_at_next_decision_does_not_swallow_new_delta(cut):
    base = market().financial
    orders = replace(base.order_bundle, decision_times=(3, 17, 22, 28, 35))
    request = _qualified_request(replace(base, order_bundle=orders))
    batches = tuple(NettedTargetBatchV1(
        decision_at=at, expires_at=at + 12, reference_ticks=PX, reference_received_at=at - 1,
        limit_ticks=PX, targets=(("fast", lots), ("slow", 0)),
    ) for at, lots in ((3, 80), (17, 0), (22, -40)))

    def actor():
        return NettedAlphaIntentsV1(financial_request=request, account=0, symbol=0,
            opening={"fast": 0, "slow": 0}, opening_mark_ticks=PX, gross_lot_cap=80, batches=batches)

    strategy, result = _run(request, actor, cut=cut)
    assert fill_rows(result) == [
        (200_000, 5, 80, Fraction(100)), (200_001, 19, -80, Fraction(101)),
        (200_002, 24, -40, Fraction(102)),
    ]
    assert strategy.accounts["fast"].lots == -40
    assert not strategy.outstanding_target_times


def test_cannot_execute_cohort_under_another_fee_schedule():
    from quantbt import QuantBTEndpoint
    from quantbt.contracts._shared import ContractError
    from tests.q12116.test_netted_alpha_intents import cohort

    actor = cohort(market(rate="0"), transition=False)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
                                           accounting_backend="native_currency_v1")
    with pytest.raises(ContractError, match="NETTING_REQUEST_MISMATCH"):
        endpoint.simulate(financial_request=market(rate="-1"), strategy=actor,
                          feedback_policy="SEQUENTIAL_FEEDBACK")
    assert sum(row.quote_fee_counts for row in actor.accounts.values()) == 0


def test_cannot_move_actor_checkpoint_to_different_cash_or_fee_profile():
    from quantbt.contracts._shared import ContractError
    from tests.q12116.test_netted_alpha_intents import cohort

    prior = cohort(market(rate="0"))
    with pytest.raises(ContractError, match="NETTING_CHECKPOINT_MISMATCH"):
        cohort(market(rate="-1")).restore_state(prior.snapshot_state())


def test_checkpoint_binds_initial_funds_even_when_units_and_fee_schedule_match():
    from quantbt.contracts._shared import ContractError
    from tests.q12116.test_netted_alpha_intents import cohort

    original = market()
    changed = _qualified_request(replace(original.financial,
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),)))
    with pytest.raises(ContractError, match="NETTING_CHECKPOINT_MISMATCH"):
        cohort(changed).restore_state(cohort(original).snapshot_state())


def test_flat_portfolio_does_not_allow_silent_reuse_of_completed_actor():
    from quantbt import QuantBTEndpoint
    from quantbt.contracts._shared import ContractError
    from tests.q12116.test_netted_alpha_intents import cohort

    request = market()
    actor = cohort(request, targets=(("1h", 80), ("4h", -80), ("6h", 0)), transition=False)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
                                           accounting_backend="native_currency_v1")
    endpoint.simulate(financial_request=request, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
    assert len(actor.internal_transfers) == 1
    with pytest.raises(ContractError, match="NETTING_ACTOR_REUSE"):
        endpoint.simulate(financial_request=request, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
