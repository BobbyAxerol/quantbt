"""A base fee must be covered before the sale, even after a fee revision."""

from dataclasses import fields, replace

import pytest

from quantbt.core.financial_replay import FinancialOperation, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_recorded_spot_reduce_integrity import _inputs, balances, simulate
from tests.q12116.test_retry_recorded_lineage import resume


def scenario(when=13, fee=1, correct=False, cut=35):
    f = _inputs(late_fee_currency=1)
    b = f.order_bundle
    x, y = b.recorded_reports
    purchase = FinancialOperation(
        40, 40, "spot_fill", (0, 1, 0, 1), when, when, price="99", definition_revision=1
    )
    y = replace(
        y, operation=replace(y.operation, fees=((1, 0 if correct else fee, 701),))
    )
    rows = [x, y]
    if correct:
        op = y.operation
        repl = replace(op, revision=1, available_at=19, fees=((1, fee, 701),))
        corr = FinancialOperation(
            70,
            op.source_event_id,
            "correction",
            (op.operation_id,),
            op.economic_at,
            19,
            revision=1,
            replacement=repl,
            definition_revision=1,
        )
        rows.append(
            replace(
                y,
                operation=corr,
                report_revision=1,
                report_id=103,
                previous_report_id=102,
                event_id=303,
                source_id=303,
                available_at=19,
                received_at=28,
            )
        )

    def prefix(items):
        return tuple(x for x in items if x.available_at <= cut)

    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            as_of=cut,
            operations=prefix([purchase]),
            order_bundle=replace(b, recorded_reports=prefix(rows)),
        )
    )


@pytest.mark.parametrize("correct", [False, True])
@pytest.mark.parametrize("when", [6, 9, 11, 13])
@pytest.mark.parametrize("fee", [0, 1])
def test_sale_debit_includes_original_or_updated_base_fee(correct, when, fee):
    full = scenario(when, fee, correct)
    if when < 10 or not fee:
        out = simulate(full)
        assert balances(out.native) == (211, 0, 1 - fee)
        assert out.native.order_execution.correction_count == int(correct)
        return
    with pytest.raises(ValueError, match="economic inventory") as exc:
        simulate(full)
    partial = exc.value.quantbt_financial_partial
    assert balances(partial) == ((211, 0, 1) if correct else (105, 0, 2))
    assert partial.order_execution.correction_count == 0
    assert partial.order_execution.original_fill_count == 1 + int(correct)


@pytest.mark.parametrize("when", [9, 11])
@pytest.mark.parametrize("cut", [11, 12, 14, 15, 18, 19])
def test_restored_fee_revision_preserves_sale_boundary(when, cut):
    def req(at=35):
        return scenario(when, 1, True, at)

    if when > 10:
        with pytest.raises(ValueError, match="economic inventory"):
            resume(req(cut), req())
    else:
        out = resume(req(cut), req())
        assert balances(out.native) == (211, 0, 0)


@pytest.mark.parametrize("retention", ["compact", "score"])
@pytest.mark.parametrize("when", [9, 11])
@pytest.mark.parametrize("correct", [False, True])
def test_retention_cannot_change_base_fee_authority(retention, when, correct):
    from tests.orders_q12108.test_public_recorded_reports import endpoint

    req = scenario(when, 1, correct)
    args = {
        f.name: getattr(req.financial, f.name)
        for f in fields(FinancialReplayRequest)
        if f.init
    }
    args["retention"] = retention
    full = FinancialExecutionRequestV1(financial=FinancialReplayRequest(**args))
    if when > 10:
        with pytest.raises(ValueError, match="economic inventory"):
            endpoint(retention).simulate(financial_request=full)
    else:
        assert endpoint(retention).simulate(financial_request=full).nav == 211
