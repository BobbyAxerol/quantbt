"""Prove the signed depth-replenishment lifecycle through the public endpoint."""
from dataclasses import replace
import json

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionFee

from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_depth_definition_epoch import _audited


def test_duplicate_snapshot_signed_replenishment_and_gap_reconcile(record_property):
    opening = book_event(1, 1, levels=((-1, 100, 3),))
    events = (
        opening,
        opening,
        book_event(2, 3, levels=((-1, 100, 3),), previous=1),
        book_event(3, 5, kind="absolute", levels=((-1, 100, 5),), previous=2),
        book_event(4, 7, kind="delta", levels=((-1, 100, 3),), previous=3),
        book_event(5, 9, kind="delta", levels=((-1, 100, -1),), previous=4),
        book_event(7, 11, kind="delta", levels=((-1, 100, 100),), previous=6),
        book_event(8, 13, epoch=2, reset=True, levels=((-1, 105, 2),)),
    )
    commands = (
        place(10, 2, lots=3, price=100, tif="ioc"),
        place(11, 4, lots=3, price=100, tif="ioc"),
        place(12, 6, lots=5, price=100, tif="ioc"),
        place(13, 8, lots=1, price=100, tif="ioc"),
        place(14, 10, lots=5, price=100, tif="ioc"),
        place(15, 12, lots=5, price=100, tif="ioc"),
        place(16, 14, lots=5, price=105, tif="ioc"),
    )
    raw = request(events, commands)
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1),)
    bundle = raw.order_bundle
    instrument = replace(bundle.instruments[0], taker_fees=fees)
    raw = replace(raw, order_bundle=replace(bundle, instruments=(instrument,)))
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    result = endpoint.simulate(financial_request=_audited(raw, 14))

    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    charges = result.financial_audit_page("account.fees", 0)["rows"]
    liquidity = result.native.order_execution.liquidity
    counters = dict(zip(liquidity.counter_names, liquidity.counters, strict=True))
    ledger = {
        "fills": fills(result),
        "balances": [(row["available"], row["reserved"]) for row in balances],
        "fees": [row["count"] for row in charges],
        "lots_consumed": int(counters["lots_consumed"]),
        "gaps": int(counters["gaps"]),
        "resets": int(counters["resets"]),
    }
    record_property("depth_ledger", json.dumps(ledger, sort_keys=True))
    assert ledger == {
        "fills": [(10, 100, 3), (12, 100, 2), (13, 100, 1), (14, 100, 1), (16, 105, 2)],
        "balances": [(19_085, 0), (9, 0)],
        "fees": [1, 1, 1, 1, 1],
        "lots_consumed": 9,
        "gaps": 1,
        "resets": 1,
    }
