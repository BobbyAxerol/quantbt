"""Cold source-report shape guards; no financial normalization in Python."""
from dataclasses import replace

import pytest

from quantbt.core.order_recorded import OrderExecutionRecordedReport


def report(**changes):
    values=dict(event_id=1,source_id=1,source_sequence=0,economic_at=1,
        available_at=2,received_at=3,order_id=1,report_id=1,order_revision_id=1,
        mode="incremental",quantity_lots=1,fill_id=1,price_ticks=1)
    return OrderExecutionRecordedReport(**(values|changes))


@pytest.mark.parametrize("changes",[
    {"event_id":1<<56},{"source_id":0},{"source_sequence":True},
    {"received_at":1},{"economic_at":2.0},{"quantity_lots":-1},
    {"quantity_lots":0},{"fill_id":None},{"price_ticks":0},
    {"mode":"unknown"},{"cumulative_sequence":1},{"previous_report_id":1},
    {"report_revision":1},{"report_revision":1<<32},{"operation":object()},
])
def test_invalid_report_shape_rejects(changes):
    with pytest.raises((TypeError,ValueError)): report(**changes)


def test_cumulative_shapes_require_explicit_correction_and_refuse_incremental_fields():
    row=report(mode="cumulative",fill_id=None,price_ticks=None,cumulative_sequence=1)
    for changes in ({"fill_id":1},{"price_ticks":1},{"report_revision":1},
                    {"previous_report_id":1},{"cumulative_sequence":None}):
        with pytest.raises((ValueError,TypeError)): replace(row,**changes)
