"""Compiled score retains the same working order grid as the audit run."""
from dataclasses import replace

import pytest

from quantbt import OrderAction
from .test_venue_compiled_score import score
from .test_venue_revision_grid import VENUES, placement, edit


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("action", [OrderAction.AMEND, OrderAction.REPLACE])
@pytest.mark.parametrize("field,value", [("price", 99.95), ("qty", 4.7), ("trigger_price", 99.95), ("price", 99.9)])
def test_compiled_score_checks_every_provided_grid_field(backend, action, field, value):
    cfg, cmd = placement(*VENUES[0], backend)
    update = edit(action, cmd, 4., 99.9)
    if field == "trigger_price" and action == OrderAction.REPLACE:
        update = replace(update, order_type=type(cmd.order_type).STOP_LIMIT, trigger_price=value)
    update = replace(update, **{field: value})
    if value == 99.9:
        result = score(cfg, cmd, update)
        assert result.fill_count == 1
        assert result.final_equity == pytest.approx(1000.44)
    else:
        with pytest.raises(ValueError, match="venue"):
            score(cfg, cmd, update)
