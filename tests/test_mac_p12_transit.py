"""V03 transfer oracle on the separately supported public FillReplay owner."""

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from tests.accounting_q12104.test_native_transfers_exposure import transfer_request


def test_v03_transit_fee_counts_once_and_destination_cannot_spend_before_credit():
    funding = ((0, 0, (50_000, 0, 0, 0, 0, 0, 0)), (1, 0, (20_000, 0, 0, 0, 0, 0, 0)))
    pending = FinancialOperation(1, 1, "transfer_pending", (7, 0, 1, 0, 10_000), 1, 1,
                                 fees=((0, 100, 80),))
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")

    def native(*rows):
        return endpoint.simulate(financial_request=transfer_request(
            rows, opening_balances=funding, admission="model_proposal",
        )).native

    transit = native(pending)
    assert transit.nav == 699
    assert transit.balance_counts.reshape(-1, 7)[:, 0].tolist() == [39_900, 20_000]
    assert transit.transfer_claims.tolist() == [7, 0, 1, 0, 10_000]
    with pytest.raises(ValueError) as failure:
        native(pending, FinancialOperation(2, 2, "fee", (1,), 2, 2, fees=((0, 20_001, 81),)))
    failed = failure.value.quantbt_financial_partial
    assert failed.last_committed_operation == 1
    assert failed.balance_counts.tolist() == transit.balance_counts.tolist()
    for action, expected in (("settle_transfer", [39_900, 30_000]), ("return_transfer", [49_900, 20_000])):
        settled = native(pending, FinancialOperation(2, 2, action, (7, 10_000), 2, 2))
        assert settled.nav == 699
        assert settled.transfer_claims.size == 0
        assert settled.balance_counts.reshape(-1, 7)[:, 0].tolist() == expected
