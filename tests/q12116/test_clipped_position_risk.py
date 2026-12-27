"""An oversized reduce request cannot take away the other side's rights."""
import pytest

from tests.algorithms_q12110.test_q12110_public import orders
from tests.q12116.test_hedge_order_lifecycle import _cash, hedge_case, hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_order_funding_collisions import restart


@pytest.mark.parametrize("requested", [10, 11])
@pytest.mark.parametrize("first", [1, 3])
def test_clipped_long_does_not_block_independent_short_close(requested, first):
    def book(end):
        return hedge_case(horizon=end, commands=(
            _command(104, 12, 0, 1, 4, 108, reduce_only=True),
            _command(103, 15, 0, -1, requested, 130, reduce_only=True)),
            quotes=(_quote(20, 13, 1, first, 108), _quote(21, 18, 1, 4 - first, 108)),
            sides=((103, "long"), (104, "short")))

    for out in (run_hedge(book(40)), restart(book(16), book(40))):
        pos = hedge_positions(out)
        assert (pos["long"][0], pos["short"][0], pos["short"][2]) == (10, -2, 800)
        assert sum(_cash(out)) == 100000 - 4 * 100 + 800
        assert {r["order_id"]: r["working"] for r in orders(out)}[103] == requested


@pytest.mark.parametrize("tp", [0, 6, 7, 12])
def test_maintenance_ioc_survives_unrelated_oversized_cover(tp):
    from dataclasses import replace

    from quantbt.core.carry import CarryBundle
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_maintenance import maintenance_check
    from tests.q12116.test_modeled_immediate_match_frontier import _event
    from tests.q12116.test_oma_joint_funding_risk import _rows

    def second(command):
        return replace(command, command=replace(command.command, symbol=1))

    def scene(end):
        fin = hedge_case(horizon=end).financial
        book = fin.order_bundle
        symbol, = book.instruments
        mark, = book.initial_risk.frame.marks
        marks = (replace(mark, value=100.), replace(mark, value=60.))
        commands = [_command(101, 1, 0, 1, 10, 100), second(_command(102, 7, 0, -1, 6, 110))]
        if tp:
            commands.append(second(_command(103, 11, 0, 1, tp, 50, reduce_only=True)))
        quotes = (_quote(1, 5, 1, 10, 100), replace(_quote(2, 10, -1, 6, 110), symbol=1),
                  _quote(61, 14, -1, 2, 65))
        events = (_event(501, 12, "mark", (0, 1000), reference="60"),
                  maintenance_check(event_id=502, source_id=1000502, source_sequence=0, at=14,
                                    account=0, symbol=0, order_id=301, task_id=301, command_id=301,
                                    maximum_lots=4, limit_ticks=65, causes=(501,)))

        def risk(profile):
            return replace(profile, frame=replace(profile.frame, marks=marks))

        bundle = replace(book, initial_risk=risk(book.initial_risk), scheduled_commands=tuple(commands),
                         instruments=(symbol, replace(symbol, symbol=1, instrument=1)),
                         opportunities=tuple(q for q in quotes if q.available_at <= end))
        return FinancialExecutionRequestV1(financial=replace(
            fin, order_bundle=bundle, marks=marks, instruments=(fin.instruments[0],) * 2,
            carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= end)),
            opening_balances=((0, 0, (11000, 0, 0, 0, 0, 0, 0)),), risk_request=risk(fin.risk_request)))

    # At breach: 10800 - 40000 + 30000 = 800 cents against 960 maintenance.
    for out in (run_hedge(scene(40)), restart(scene(13), scene(40))):
        assert {r["instrument"]: r["lots"] for r in _rows(out, "account.terminal_positions")} == {0: 8, 1: -6}
        assert sum(_cash(out)) == 11000 - 300 - 2 * (100 - 65) * 100
        assert {r["order_id"]: r["working"] for r in orders(out)}.get(103, 0) == tp
