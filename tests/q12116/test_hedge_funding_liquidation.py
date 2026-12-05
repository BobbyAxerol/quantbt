"""Physical-side funding and maintenance on the public hedge owner."""

import base64
import json
import subprocess
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import funding_entitlement_by_side, maintenance_by_side
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.order_maintenance import maintenance_check
from tests.algorithms_q12110.test_q12110_public import fills, joined, reports

from .test_hedge_order_lifecycle import hedge_case, hedge_positions, run_hedge
from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_oma_joint_funding_risk import _rows
from .test_oma_risk_recovery import cancel
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


LIQUIDATION_CALLER = "test.hedge.maintenance.v1"
LIQUIDATION_BOOK = (
    (2700, 0, 0, 0), {"long": (8, 100., -7000), "short": (-6, 110., 0)},
)


def _ledger(result):
    cash, = _rows(result, "account.terminal_balances")
    return (cash["available"], cash["reserved"], cash["principal"], cash["payable"]), hedge_positions(result)


def _risk(result):
    unit, = result.native.risk_summary()["actual"]["units"]
    return tuple(unit[name] for name in (
        "nav", "gross_exposure", "initial_margin", "maintenance_margin", "maintenance_shortfall"))


def _maintenance_case(position_side, trade_side, price, mark, *, commands=(), sides=(), at=14,
                      horizon=40, feedback=0):
    observed = _event(501, 12, "mark", (0, 1000), reference=str(mark))
    mandate = maintenance_by_side(maintenance_check(
        event_id=502, source_id=1000502, source_sequence=0, at=at,
        account=0, symbol=0, order_id=301, task_id=301, command_id=301,
        maximum_lots=4, limit_ticks=price, causes=(501,),
    ), position_side)
    request = hedge_case(
        horizon=horizon, feedback=feedback, cash=10_000, mark=100.,
        terminal_mark=FinancialPrice(float(mark), 12, 12, maximum_age_ns=1_000),
        carry_events=(observed, mandate), commands=commands, sides=(*sides, (301, position_side)),
        quotes=(_quote(61, at, trade_side, 2, price),),
    )
    # Entries use the opening mark. The new mark is admitted at t12 and
    # separately bound to the terminal risk report.
    financial = request.financial
    return replace(request, financial=replace(financial, marks=financial.order_bundle.initial_risk.frame.marks))


def _funded_case(horizon=40):
    fixings = tuple(funding_entitlement_by_side(
        _event(event_id, 12, "funding_entitlement", (0, 0, 97), reference="100"), side)
        for event_id, side in ((501, "long"), (502, "short")))
    payments = tuple(replace(_event(
        payment, 15, "funding_payment", (source,), rate="0.01", received=19, causes=(source,)),
        source_id=1_000_503, source_sequence=sequence)
        for sequence, (payment, source) in enumerate(((503, 501), (504, 502))))
    return hedge_case(
        horizon=horizon, carry_events=fixings + payments, feedback=3,
        commands=(_command(103, 21, 0, -1, 4, 104, tif="ioc", reduce_only=True),
                  _command(104, 24, 0, 1, 2, 106, tif="ioc", reduce_only=True)),
        quotes=(_quote(61, 21, -1, 4, 104), _quote(62, 24, 1, 2, 106)),
        sides=((103, "long"), (104, "short")),
    )


def _assert_funded_book(result):
    assert _ledger(result) == ((101_600, 0, 0, 0), {
        "long": (6, 100., 1600), "short": (-4, 110., 800),
    })
    assert _risk(result) == pytest.approx((1066, 1050, 52.5, 10.5, 0))
    assert [(row["position_side"], row["lots"], row["requested_lots"])
            for row in _rows(result, "carry.entitlements")] == [
        ("long", 10, 97), ("short", -6, 97),
    ]
    assert [(row["entitlement"], row["amount"])
            for row in _rows(result, "carry.funding_payments")] == [(501, -1000), (502, 600)]
    assert [(row["order_id"], row["side"], row["fill_delta_lots"], row["fill_price_ticks"])
            for row in fills(result)] == [
        (101, 1, 10, 100), (102, -1, 6, 110), (103, -1, 4, 104), (104, 1, 2, 106),
    ]
    assert [row["count"] for row in _rows(result, "account.fees")] == [100] * 4


def test_side_funding_and_actual_reductions_preserve_shared_cash_and_gross_risk():
    _assert_funded_book(run_hedge(_funded_case()))


@pytest.mark.parametrize("cutoff", (12, 17), ids=("before-payment", "committed-before-receipt"))
def test_side_funding_packet_keeps_both_entitlements_and_posts_each_once(cutoff):
    root = _funded_case(cutoff)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        prefix = owner.result()
        assert _ledger(prefix)[0] == ((99_800 if cutoff == 12 else 99_400), 0, 0, 0)
        assert len(_rows(prefix, "carry.funding_payments")) == (0 if cutoff == 12 else 2)
        packet = owner.checkpoint(caller_schema="test.hedge.funding.v1", caller_state=b"both sides")
        owner.append(_funded_case(), expected_generation=0)
        _advance(owner)
        _assert_funded_book(owner.result(finalize=True))
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="test.hedge.funding.v1",
    )
    with restored:
        assert caller == b"both sides"
        restored.append(_funded_case(), expected_generation=0)
        _advance(restored)
        _assert_funded_book(restored.result(finalize=True))


@pytest.mark.parametrize(
    "position_side,trade_side,price,mark,expected_cash,expected_positions,expected_risk",
    (
        pytest.param("long", -1, 65, 60, 2700, {"long": (8, 100., -7000), "short": (-6, 110., 0)},
                     (7, 840, 42, 8.4, 1.4), id="long-sells-bid"),
        pytest.param("short", 1, 55, 60, 20_700, {"long": (10, 100., 0), "short": (-4, 110., 11_000)},
                     (7, 840, 42, 8.4, 1.4), id="short-buys-ask"),
        pytest.param("long", 1, 65, 60, 9800, {"long": (10, 100., 0), "short": (-6, 110., 0)},
                     (-2, 960, 48, 9.6, 11.6), id="wrong-side-quote"),
        pytest.param("long", -1, 25, 60, 9800, {"long": (10, 100., 0), "short": (-6, 110., 0)},
                     (-2, 960, 48, 9.6, 11.6), id="insufficient-cash"),
        pytest.param("long", -1, 65, 105, 9800, {"long": (10, 100., 0), "short": (-6, 110., 0)},
                     (178, 1680, 84, 16.8, 0), id="healthy-no-maintenance"),
    ),
)
def test_maintenance_reduces_only_the_authorized_side_against_executable_depth(
        position_side, trade_side, price, mark, expected_cash, expected_positions, expected_risk):
    result = run_hedge(_maintenance_case(position_side, trade_side, price, mark))
    assert _ledger(result) == ((expected_cash, 0, 0, 0), expected_positions)
    assert _risk(result) == pytest.approx(expected_risk)
    reduction = [row for row in fills(result) if row["order_id"] == 301]
    if expected_cash != 9800:
        row, = reduction
        assert (row["side"], row["fill_delta_lots"], row["fill_price_ticks"]) == (trade_side, 2, price)
        assert _order_state(result, 301) == (2, 0, "Terminal", "None")
    else:
        assert reduction == []


def _liquidation_fingerprint(result):
    book = _ledger(result)
    risk = _risk(result)
    trades = fills(result)
    fees = _rows(result, "account.fees")
    assert book == LIQUIDATION_BOOK
    assert risk == pytest.approx((7, 840, 42, 8.4, 1.4))
    assert [row["count"] for row in fees] == [100, 100, 100]
    assert [row["order_id"] for row in trades] == [101, 102, 301]
    liquidation = trades[-1]
    assert (liquidation["side"], liquidation["fill_delta_lots"], liquidation["fill_price_ticks"]) == (-1, 2, 65)
    assert tuple(liquidation[key] for key in ("economic_at", "available_at", "received_at")) == (14, 14, 17)
    return sha256(json.dumps((book, risk, trades, fees), sort_keys=True).encode()).hexdigest()


def _finish_liquidation(owner):
    owner.append(_maintenance_case("long", -1, 65, 60, feedback=3), expected_generation=0)
    decisions = []
    delivered = {}
    fields = ("report_id", "order_id", "report_kind", "fill_delta_lots")
    for _ in range(2):
        view = owner.advance_orders()
        assert view is not None
        decisions.append((view.decision_id, view.received_at))
        snapshot = joined(view, (
            ("received_report_ids", "received_report_ids_valid"),
            ("received_report_codes", "received_report_codes_valid"),
            ("received_report_fill_delta_lots", None),
        ))
        assert len({row["report_id"] for row in snapshot}) == len(snapshot)
        for row in snapshot:
            report = tuple(row[field] for field in fields)
            assert delivered.setdefault(row["report_id"], report) == report
        owner.submit_orders(())
    assert decisions[0][0] != decisions[1][0]
    assert [received_at for _, received_at in decisions] == [17, 17]
    assert owner.advance_orders() is None
    result = owner.result(finalize=True)
    audit = {row["report_id"]: tuple(row[field] for field in fields) for row in reports(result)}
    assert delivered == audit
    assert [report[2:] for report in delivered.values() if report[1] == 301] == [(1, 0), (3, 2)]
    return _liquidation_fingerprint(result)


def _liquidation_import_origins():
    import quantbt
    from _quantbt_native import _quantbt_native as native

    return [str(Path(module.__file__).resolve()) for module in (quantbt, native)]


def _detached_liquidation_reader():
    record = json.load(sys.stdin)
    assert _liquidation_import_origins() == record["origins"]
    prefix = _maintenance_case("long", -1, 65, 60, horizon=16, feedback=3)
    packet = base64.b64decode(record["packet"], validate=True)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=record["packet_sha256"], caller_schema=LIQUIDATION_CALLER,
    )
    with restored:
        assert caller == b"long maintenance receipt pending"
        assert _ledger(restored.result()) == LIQUIDATION_BOOK
        assert _finish_liquidation(restored) == record["fingerprint"]


def test_side_maintenance_warm_and_detached_restore_preserves_pending_client_receipt():
    prefix = _maintenance_case("long", -1, 65, 60, horizon=16, feedback=3)
    fingerprint = _liquidation_fingerprint(run_hedge(_maintenance_case("long", -1, 65, 60, feedback=3)))
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert all(receipt < 17 for receipt in _advance(owner))
        assert _ledger(owner.result()) == LIQUIDATION_BOOK
        packet = owner.checkpoint(caller_schema=LIQUIDATION_CALLER, caller_state=b"long maintenance receipt pending")
        assert packet.startswith(b"QBTFC003")
        assert _finish_liquidation(owner) == fingerprint

    origins = _liquidation_import_origins()
    record = dict(origins=origins, packet=base64.b64encode(packet).decode("ascii"),
                  packet_sha256=sha256(packet).hexdigest(), fingerprint=fingerprint)
    child_path = list(dict.fromkeys([*(str(Path(origin).parents[1]) for origin in origins), *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import _detached_liquidation_reader; _detached_liquidation_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
                            text=True, capture_output=True, timeout=20, check=False)
    assert worker.returncode == 0, worker.stderr


@pytest.mark.parametrize("cancel_at,expected_cash", ((12, 2700), (14, 9800)),
                         ids=("cancel-effective-before-mandate", "cancel-effective-after-mandate"))
def test_maintenance_waits_for_same_side_cancel_to_be_effective(cancel_at, expected_cash):
    working_id = 302
    working = _command(working_id, 11, 0, -1, 1, 100, reduce_only=True)
    result = run_hedge(_maintenance_case(
        "long", -1, 65, 60, at=15,
        commands=(working, cancel(303, working_id, cancel_at)), sides=((working_id, "long"),),
    ))
    assert _ledger(result)[0] == (expected_cash, 0, 0, 0)
    assert [row["order_id"] for row in fills(result)] == (
        [101, 102, 301] if cancel_at == 12 else [101, 102])
    assert _order_state(result, working_id)[:3] == (0, 0, "Terminal")
