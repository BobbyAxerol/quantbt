"""Expiry at a revision opening, including a cold producer tape."""
from dataclasses import replace

import pytest

from quantbt import OrderAction
from .test_venue_revision_grid import VENUES, edit, execute, execution_index, market, placement


def cold(cfg, commands):
    idx = execution_index()
    tape = cfg.execution_contract.prepare_order_tape(
        market(), symbols=("ETH",), schedule=((idx[1], idx[0]), (idx[2], idx[1])),
        lookback_bars=1, producer_sha256="b" * 64,
        producer=lambda window: tuple(c for c in commands if c.timestamp.value == window.effective_close_ns),
    )
    return type(tape).from_json(tape.payload, expected_sha256=tape.identity)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "cold", "callback"])
@pytest.mark.parametrize("record", ["profile", "definition"])
@pytest.mark.parametrize("action", [OrderAction.AMEND, OrderAction.REPLACE, OrderAction.CANCEL])
@pytest.mark.parametrize("offset", [0, 1])
def test_opening_edge_retains_cancel_right_but_never_reuses_expired_grid(backend, route, record, action, offset):
    until = execution_index()[1].value + offset
    cfg, first = placement(*VENUES[0], backend, until=until, record=record)
    commands = [first, edit(action, first, 4., 99.9)]
    if route == "cold":
        commands = cold(cfg, commands)
    if offset == 0 and action != OrderAction.CANCEL:
        with pytest.raises(ValueError, match="venue"):
            execute(cfg, commands, route)
    else:
        result = execute(cfg, commands, route)
        assert [(f.qty, f.price) for f in result.fills] == (
            [] if action == OrderAction.CANCEL else [(4., 99.9)])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["direct", "cold", "prepared", "callback"])
def test_ordinary_command_is_not_a_venue_edit_just_because_it_shares_the_symbol(backend, route):
    cfg, first = placement(*VENUES[0], backend)
    ordinary = replace(first, venue_digest=None, metadata={}, order_id="other")
    commands = [first, ordinary, edit(OrderAction.AMEND, first, 3., 99.95, "other")]
    if route == "cold":
        commands = cold(cfg, commands)
    if route == "callback":
        commands[1] = replace(ordinary, timestamp=execution_index()[2])
    result = execute(cfg, commands, route)
    assert [(f.qty, f.price) for f in result.fills] == [(3., 99.95)]
