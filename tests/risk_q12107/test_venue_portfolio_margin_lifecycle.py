"""Causal venue-model oracles using retained public examples and native orders."""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError, content_digest
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.venue_portfolio_margin import (
    BINANCE_POLICY,
    OKX_POLICY,
    BinancePortfolioAssetV1,
    BinancePortfolioMarginEvidenceV1,
    BinancePortfolioMarginItemV1,
    BinancePortfolioOpenLossV1,
    OkxPortfolioMarginEvidenceV1,
    OkxRiskUnitComponentsV1,
    venue_portfolio_ledger_sha256,
)
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.liquidity_q12109.test_public_depth import book_event, place, request, run
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_venue_portfolio_margin import assess, authority


CUTOFF = 60
ORDER = 40
FEE = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
OKX_BUILDER = "https://www.okx.com/docs-v5/en/#trading-account-rest-api-position-builder-new"
OKX_FORMULA = "https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge"
BINANCE_FORMULA = "https://www.binance.com/en/support/faq/detail/4868b2f1aa6c4d08af973328462bb0bd"
PUBLIC_POLICY = (Path(__file__).resolve().parents[2]
                 / "docs/upgrades/oma/venue_profile_specs/okx-binance-public-2026-12-01.json")
PUBLIC_POLICY_SHA256 = "04d1d2851cc2b160be6ef39d26072037ce3f0306b218e641ce0d129f6fc201c3"


def stage(kind, *, cutoff=CUTOFF, quote_at=10):
    orders = () if kind == "held" else (_command(ORDER, 1, 0, 1, 3, 100),)
    quotes = (_quote(1, quote_at, 1, 3, 100),) if kind == "fill" else ()
    return gross(orders, quotes, opening_lots=2, horizon=cutoff, fees=(FEE,))


def position_and_cash(result):
    position, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    cash, = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    return position["lots"], cash["available"], cash["reserved"], tuple(row["count"] for row in fees)


def okx_unit(lots):
    # Same modeled linear swap in all branches. The stress, basis buffer and
    # reduction cost are declared fixture parameters in USD per lot.
    return OkxRiskUnitComponentsV1(unit="BTC", risks=(
        str(lots * 12), "0", "0", str(lots), "0", str(lots * 12), str(lots * 2), "0",
    ))


def okx_packet(result, cash, lots, pending):
    states = tuple((okx_unit(size),) for size in (lots, lots + pending, lots))
    return OkxPortfolioMarginEvidenceV1(
        authority=replace(authority(result, OKX_POLICY), source_sha256=content_digest(
            (OKX_BUILDER, "modeled linear lots", cash, lots, pending)),
            venue_policy_sha256=content_digest((OKX_FORMULA, "fixture USD per lot", 12, 1, 2))),
        adjusted_equity_usd=str(cash), borrowing_initial_usd="0", borrowing_maintenance_usd="0",
        derivatives=states, derivatives_and_spot=states,
    )


def binance_packet(result, cash, lots):
    policy_bytes = PUBLIC_POLICY.read_bytes()
    assert sha256(policy_bytes).hexdigest() == PUBLIC_POLICY_SHA256
    table = json.loads(policy_bytes)["profiles"]["binance"]["maintenance"]
    assert table["instrument"] == "BTCUSDT"
    tier, floor, cap, rate, deduction = table["tiers"][0]
    assert (tier, floor, cap, rate, deduction) == ("1", "0", "300000", "0.004", "0")
    assert Decimal(floor) < lots * 100 <= Decimal(cap)
    # USD-M tier used as explicit fixture override, with the illustrative
    # USDT index and collateral rates from the public uniMMR example.
    return BinancePortfolioMarginEvidenceV1(
        authority=replace(authority(result, BINANCE_POLICY),
            venue_policy_sha256=PUBLIC_POLICY_SHA256,
            source_sha256=content_digest((BINANCE_FORMULA, "fixture override USD-M tier", cash, lots))),
        assets=(BinancePortfolioAssetV1(asset="USDT", net_native=str(cash), index_price_usd="1.001",
                                        tiers=((None, ".99"),)),),
        futures_and_loans=(BinancePortfolioMarginItemV1(
            item_id="BTCUSDT", asset="USDT", exposure_native=str(lots * 100), initial_rate=".1",
            maintenance_rate=rate, deduction_native=deduction),),
        cross_margin_orders=(),
    )


def test_linear_held_working_and_fill_scenarios_share_cutoff_but_keep_separate_economics():
    results = {kind: _simulate(stage(kind)) for kind in ("held", "working", "fill")}
    expected = {
        "held": (2, 20000, 0, 0, (), "33.8", "26", "19819.80000", "20.0200", ".800800"),
        "working": (2, 19994, 6, 3, (), "84.5", "65", "19819.80000", "20.0200", ".800800"),
        "fill": (5, 19998, 0, 0, (2,), "84.5", "65", "19817.81802", "50.0500", "2.002000"),
    }
    packets = {}
    for kind, result in results.items():
        lots, free, reserved, working, fees, okx_im, okx_mm, bin_eq, bin_im, bin_mm = expected[kind]
        assert result.metadata["valuation_asof_ns"] == CUTOFF
        actual_lots, actual_free, actual_reserved, actual_fees = position_and_cash(result)
        assert (actual_lots, actual_free, actual_reserved, actual_fees) == (lots, free, reserved, fees)
        cash = actual_free + actual_reserved
        assert _fills(result) == ([(ORDER, 0, 10, 3, "100")] if kind == "fill" else [])
        if kind != "held":
            assert _order_state(result, ORDER)[:3] == (3 - working, working, "Working" if working else "Terminal")
        okx, binance = packets[kind] = (
            okx_packet(result, cash, actual_lots, working), binance_packet(result, cash, actual_lots),
        )
        snap = assess(result, okx)
        assert (snap.adjusted_equity_usd, snap.initial_margin_usd, snap.maintenance_margin_usd) == (
            cash, Decimal(okx_im), Decimal(okx_mm))
        snap = assess(result, binance)
        assert (snap.adjusted_equity_usd, snap.initial_margin_usd, snap.maintenance_margin_usd) == (
            Decimal(bin_eq), Decimal(bin_im), Decimal(bin_mm))
        assert dict(snap.components)["open_loss_usd"] == 0

    for source, packet_pair in packets.items():
        for target, other in results.items():
            if source != target:
                for packet in packet_pair:
                    with pytest.raises(ContractError, match="do not bind the retained"):
                        assess(other, packet)


def test_working_cutoff_survives_cold_restore_before_a_later_fill():
    initial = stage("working")
    later_quote = CUTOFF + 1
    continuation = stage("fill", cutoff=CUTOFF + 6, quote_at=later_quote)
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        before = owner.result()
        assert position_and_cash(before) == (2, 19994, 6, ())
        assert _order_state(before, ORDER)[:3] == (0, 3, "Working")
        packet = okx_packet(before, 20000, 2, 3)
        checkpoint = owner.checkpoint(caller_schema="pm-fixture", caller_state=b"working")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        initial, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="pm-fixture",
    )
    with restored:
        assert caller == b"working"
        same = restored.result()
        assert assess(same, packet) == assess(before, packet)
        assert _fills(same) == []
        restored.append(continuation, expected_generation=0)
        _advance(restored)
        after = restored.result(finalize=True)
        assert _fills(after) == [(ORDER, 0, later_quote, 3, "100")]
        assert position_and_cash(after) == (5, 19998, 0, (2,))
        assert venue_portfolio_ledger_sha256(after, account=0) != packet.authority.ledger_sha256
        with pytest.raises(ContractError, match="causal cutoff"):
            assess(after, packet)


def test_valuation_inputs_change_the_binding_at_the_same_ledger_cutoff():
    held = _simulate(stage("held"))
    revalued = _simulate(gross((), opening_lots=2, horizon=CUTOFF, mark=110, fees=(FEE,)))
    assert position_and_cash(held) == position_and_cash(revalued)
    assert (held.nav, revalued.nav) == (20000, 20020)
    for packet in (okx_packet(held, 20000, 2, 0), binance_packet(held, 20000, 2)):
        with pytest.raises(ContractError, match="do not bind the retained"):
            assess(revalued, packet)


def test_okx_position_builder_public_ltc_virtual_risk_unit():
    # Position Builder documentation response, LTC-USDT-SWAP virtual risk
    # unit at the example mark. This comparison is per unit; account totals
    # in that response have a wider scope.
    root = stage("held")
    result = _simulate(root)
    risks = ("183.50672805719995", "0", "0", "8.1562464", "0", "183.5067280572", "7.1367156", "0")
    branch = (OkxRiskUnitComponentsV1(unit="LTC", risks=risks),)
    binding = replace(authority(result, OKX_POLICY), source_sha256=content_digest((
        OKX_BUILDER, 1736936801642, "LTC-USDT-SWAP", "10", "102", risks)),
        venue_policy_sha256=content_digest((OKX_FORMULA, OKX_POLICY)))
    snapshot = assess(result, OkxPortfolioMarginEvidenceV1(
        authority=binding, adjusted_equity_usd="0", borrowing_initial_usd="0", borrowing_maintenance_usd="0",
        derivatives=(branch,) * 3, derivatives_and_spot=(branch,) * 3,
    ))
    assert snapshot.maintenance_margin_usd == Decimal("191.6629744572")
    assert snapshot.initial_margin_usd == Decimal("249.16186679436")


def test_binance_open_loss_replaces_spot_reserve_with_posted_assets_at_fill():
    # Reuse the public USDT/BTC haircut and a normalized spot book, which
    # trades and settles integers. Only the pending buy has Open Loss.
    order = place(10, 2, price=100, lots=3)
    held = run(audited(request((), (), balances=1000)))
    working = run(audited(request((), (order,), balances=1000)))
    filled = run(audited(request(
        (book_event(1, 1, levels=((-1, 100, 3),)),), (order,), balances=1000,
    )))
    for result, cash, reserved, bitcoin, loss, equity in (
        (held, 1000, 0, 0, "0", "990.990"),
        (working, 700, 300, 0, "12.297", "978.693"),
        (filled, 700, 0, 3, "0", "978.693"),
    ):
        rows = result.financial_audit_page("account.terminal_balances", 0)["rows"]
        assert {row["currency"]: (row["available"], row["reserved"]) for row in rows} == (
            {0: (cash, reserved), 1: (bitcoin, 0)} if bitcoin else {0: (cash, reserved)})
        open_orders = ()
        if reserved:
            assert _order_state(result, 10)[:3] == (0, 3, "Working")
            open_orders = (BinancePortfolioOpenLossV1(order_id="10", adjusted_pay_usd="297.297", adjusted_receive_usd="285"),)
        packet = BinancePortfolioMarginEvidenceV1(
            authority=replace(authority(result, BINANCE_POLICY), source_sha256=content_digest(
                (BINANCE_FORMULA, "normalized spot order", cash, reserved, bitcoin))),
            assets=(BinancePortfolioAssetV1(asset="USDT", net_native=str(cash + reserved),
                                            index_price_usd="1.001", tiers=((None, ".99"),)),
                    BinancePortfolioAssetV1(asset="BTC", net_native=str(bitcoin),
                                            index_price_usd="100", tiers=((None, ".95"),))),
            futures_and_loans=(), cross_margin_orders=open_orders,
        )
        snapshot = assess(result, packet)
        assert snapshot.adjusted_equity_usd == Decimal(equity)
        assert dict(snapshot.components)["open_loss_usd"] == Decimal(loss)
        assert snapshot.maintenance_margin_usd == 0
