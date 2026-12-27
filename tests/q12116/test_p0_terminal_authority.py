"""An otherwise balanced replay cannot return owner lots on an unrelated ACK."""

from types import SimpleNamespace

import pytest

from quantbt.alpha_portfolio import _owned_readback
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_p0_expiry_cancel_race import race
from tests.q12116.test_p0_received_release import replay


@pytest.mark.parametrize("kind", ["cancel", "expiry", "both"])
@pytest.mark.parametrize("fault", ["peer_command", "foreign_revision", "masked_command", "masked_revision"])
def test_terminal_refund_requires_order_and_revision_provenance(monkeypatch, kind, fault):
    plan = race() if kind == "both" else replay(-1, expiry=kind == "expiry")
    result = plan.simulate()
    decode = _owned_readback._reports
    receipt, = [
        row.report for row in result.receipts
        if row.report.kind == ("Canceled" if kind == "cancel" else "Expired")
    ]

    def corrupted(output, roots, component):
        columns = ("report_ids", "report_ids_valid", "report_codes", "report_times", "report_keys",
                   "report_keys_valid", "report_sides", "report_sides_valid", "report_quantities",
                   "report_quantities_valid", "report_fill_delta_lots", "report_fill_price_ticks",
                   "report_fill_price_valid", "report_reasons", "enum_schema")
        copy = SimpleNamespace(**{key: getattr(output, key) for key in columns})
        copy.report_ids = output.report_ids.copy()
        copy.report_ids_valid = output.report_ids_valid.copy()
        ids = copy.report_ids.reshape(-1, 6)
        index, = (i for i, row in enumerate(ids) if row[0] == receipt.report_id)
        if fault.startswith("masked"):
            copy.report_ids_valid.reshape(-1, 6)[index, 3 if fault == "masked_command" else 4] = False
        elif fault == "peer_command":
            ids[index, 3] = 30  # follow-up order, even though its owner is also A
        else:
            ids[index, 4] = 99
        return decode(copy, roots, component)

    with monkeypatch.context() as patch:
        patch.setattr(_owned_readback, "_reports", corrupted)
        with pytest.raises(OutcomeInvalid, match="terminal|authority"):
            plan.reconcile(result.physical, expected_plan_identity=plan.identity)
    assert plan.reconcile(result.physical, expected_plan_identity=plan.identity).receipts == result.receipts
