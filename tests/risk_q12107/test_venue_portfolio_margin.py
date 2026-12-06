"""Official PM formulas on literal component packets and the retained owner."""
from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.contracts._shared import ContractError, content_digest
from quantbt.core.venue_portfolio_margin import (
    BINANCE_POLICY, OKX_POLICY, BinancePortfolioAssetV1, BinancePortfolioMarginEvidenceV1,
    BinancePortfolioMarginItemV1, BinancePortfolioOpenLossV1, OkxPortfolioMarginEvidenceV1,
    OkxRiskUnitComponentsV1, VenueMarginAuthorityV1, venue_portfolio_ledger_sha256,
)
from tests.accounting_q12104.test_oma_fixed_valuation import audited

from .support import AT, balance, public, request


@pytest.fixture
def retained():
    result, _ = public(audited(request()))
    return result


def authority(result, formula):
    cutoff = result.metadata["valuation_asof_ns"]
    return VenueMarginAuthorityV1(
        account=0, observed_at=cutoff - 1, received_at=cutoff, effective_from=0, effective_until=cutoff + 1,
        maximum_age_ns=1, formula_revision=formula, source_sha256=content_digest(("test", formula)),
        venue_policy_sha256=content_digest(("dated input policy", formula)),
        ledger_sha256=venue_portfolio_ledger_sha256(result, account=0),
    )


def assess(result, packet):
    return result.portfolio_risk_snapshot(account=0, required_profile="venue_pm", venue_evidence=packet)


def okx_evidence(result):
    def bitcoin(mr1, mr7):
        return OkxRiskUnitComponentsV1(unit="BTC", risks=(str(mr1), "12", "3", "4", "5", "80", str(mr7), "2"))

    ether = OkxRiskUnitComponentsV1(unit="ETH", risks=("30", "0", "0", "0", "0", "30", "50", "0"))
    return OkxPortfolioMarginEvidenceV1(
        authority=authority(result, OKX_POLICY), adjusted_equity_usd="372",
        borrowing_initial_usd="11", borrowing_maintenance_usd="7",
        derivatives=((bitcoin(100, 130), ether), (bitcoin(160, 130), ether), (bitcoin(80, 130), ether)),
        derivatives_and_spot=((bitcoin(40, 90), ether), (bitcoin(115, 90), ether), (bitcoin(60, 90), ether)),
    )


def test_okx_risk_unit_merge_includes_mr9_mr7_both_order_branches_and_borrowing(retained):
    result = assess(retained, okx_evidence(retained))
    assert result.maintenance_margin_usd == Decimal("186")
    assert result.initial_margin_usd == Decimal("243.7")
    assert result.maintenance_ratio == 2
    components = dict(result.components)
    assert components["derivatives_only_max_usd"] == 224
    assert components["with_spot_max_usd"] == 179
    assert components["borrowing_maintenance_usd"] == 7


def test_binance_public_unimmr_example(retained):
    def asset(name, net, index, multiplier):
        return BinancePortfolioAssetV1(asset=name, net_native=net, index_price_usd=index,
                                       tiers=((None, multiplier),))

    def item(identity, name, exposure, im, mm):
        return BinancePortfolioMarginItemV1(item_id=identity, asset=name, exposure_native=exposure,
                                            initial_rate=im, maintenance_rate=mm)

    packet = BinancePortfolioMarginEvidenceV1(
        authority=authority(retained, BINANCE_POLICY),
        assets=(asset("USDT", "6186", "1.001", ".99"), asset("BTC", ".11", "40000", ".95"),
                asset("ETH", "5", "2100", ".95")),
        futures_and_loans=(item("USDT1", "USDT", "2000", ".1", ".005"),
                           item("USDT2", "USDT", "1680", ".1", ".005"),
                           item("BTC-loan", "BTC", ".04", ".5", ".1"),
                           item("BTC-future", "BTC", ".25", ".1", ".005"),
                           item("ETH-loan", "ETH", "15", ".5", ".1")),
        cross_margin_orders=(
            BinancePortfolioOpenLossV1(order_id="1", adjusted_pay_usd="3964.46", adjusted_receive_usd="3800"),
            BinancePortfolioOpenLossV1(order_id="2", adjusted_pay_usd="399.00", adjusted_receive_usd="416.61"),
        ),
    )
    result = assess(retained, packet)
    assert result.adjusted_equity_usd == Decimal("20120.80414")
    assert result.initial_margin_usd == Decimal("17918.368")
    assert result.maintenance_margin_usd == Decimal("3378.4184")
    assert result.maintenance_ratio.quantize(Decimal(".0001")) == Decimal("5.9557")
    assert dict(result.components)["open_loss_usd"] == Decimal("164.46")


def test_binance_rates_integrate_tiers_and_negative_net_is_unhaircut(retained):
    packet = BinancePortfolioMarginEvidenceV1(
        authority=authority(retained, BINANCE_POLICY),
        assets=(BinancePortfolioAssetV1(asset="BTC", net_native="3", index_price_usd="10000",
                                       tiers=(("10000", "1"), (None, ".9"))),
                BinancePortfolioAssetV1(asset="ETH", net_native="-1", index_price_usd="1000",
                                       tiers=((None, ".2"),))),
        futures_and_loans=(), cross_margin_orders=(),
    )
    result = assess(retained, packet)
    assert result.adjusted_equity_usd == 27000
    assert result.maintenance_margin_usd == 0 and result.maintenance_ratio is None
    futures = BinancePortfolioMarginItemV1(item_id="BTCUSDT", asset="BTC", exposure_native=".02",
                                           initial_rate=".1", maintenance_rate=".05", deduction_native=".0004")
    with_position = assess(retained, replace(packet, futures_and_loans=(futures,)))
    assert with_position.initial_margin_usd == 20
    assert with_position.maintenance_margin_usd == 6


@pytest.mark.parametrize("fault", ("late", "stale", "foreign-ledger", "policy-deadline", "formula"))
def test_venue_formula_requires_the_causal_native_snapshot_and_revision(retained, fault):
    packet = okx_evidence(retained)
    if fault == "foreign-ledger":
        other, _ = public(audited(request(opening_balances=(balance(available=101),))))
        with pytest.raises(ContractError, match="do not bind the retained"):
            assess(other, packet)
        return
    changes = {
        "late": {"received_at": AT + 1}, "stale": {"maximum_age_ns": 0},
        "policy-deadline": {"effective_until": AT}, "formula": {"formula_revision": BINANCE_POLICY},
    }
    with pytest.raises(ContractError, match="PORTFOLIO_VENUE_EVIDENCE_INVALID"):
        assess(retained, replace(packet, authority=replace(packet.authority, **changes[fault])))


def test_venue_binding_changes_with_working_order_terms():
    from tests.q12116.test_modeled_immediate_match_frontier import _command
    from tests.q12116.test_native_maintenance_price_grid import _simulate
    from tests.q12116.test_oma_ordinary_margin import gross

    first = _simulate(gross((_command(40, 1, 0, 1, 3, 100),)))
    edited = _simulate(gross((_command(40, 1, 0, 1, 3, 101),)))
    assert first.nav == edited.nav
    packet = okx_evidence(first)
    assert assess(first, packet).maintenance_margin_usd == 186
    with pytest.raises(ContractError, match="do not bind the retained"):
        assess(edited, packet)
