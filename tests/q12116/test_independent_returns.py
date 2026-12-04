"""Independent A121-04/06/23/24 and ADJ-01/02/07 hand-calculated challenges."""

from fractions import Fraction
import json
import math

import pytest

from quantbt.diagnostics.apf import EvidenceBundle

from .test_independent_support import (
    YEAR, event, evidence, flow_metadata, manifest, metric, panel_of, result_for,
)


@pytest.mark.parametrize(
    "flow_contract,include_table,reason",
    [
        ("ATTESTED_NONE", False, None),
        ("EXPLICIT_EVENTS", True, None),
        ("EXPLICIT_EVENTS", False, "FLOW_TABLE_MISSING"),
        ("UNKNOWN", True, "FLOW_HISTORY_UNKNOWN"),
        ("UNKNOWN", False, "FLOW_HISTORY_UNKNOWN"),
    ],
)
def test_empty_flow_tape_is_not_itself_a_no_flow_attestation(
    flow_contract, include_table, reason,
):
    tables = {"cashflows": []} if include_table else {}
    bundle = evidence((80., 100.), flow_contract=flow_contract, **tables)
    result = result_for(bundle)
    panel = panel_of(result)
    assert metric(panel, "physical_funds_growth") == .25
    if reason is None:
        assert panel["status"] == "SUPPORTED_RETURN"
        assert metric(panel, "total_return") == .25
        assert panel["rows"][-1]["external_flow"] == 0
    else:
        assert panel["status"] == "BLOCKED"
        assert reason in panel["reasons"]
        assert metric(panel, "total_return") is None
        assert all(row["simple_net_return"] is None for row in panel["rows"])
        assert panel["rows"][-1]["external_flow"] is None
        assert result.to_dict(public=True)["panels"][0]["status"] == "BLOCKED"


@pytest.mark.parametrize(
    "time,sequence,quantity,pre,post,terminal,gross",
    [
        (0, 3, 100., 100., 200., 240., Fraction(6, 5)),
        (YEAR // 2, 1, 100., 120., 220., 240., Fraction(72, 55)),
        (YEAR, 1, 100., 140., 240., 240., Fraction(7, 5)),
        (0, 3, -40., 100., 60., 90., Fraction(3, 2)),
        (YEAR // 2, 1, -40., 120., 80., 90., Fraction(27, 20)),
        (YEAR, 1, -40., 130., 90., 90., Fraction(13, 10)),
    ],
    ids=["deposit-begin", "deposit-mid", "deposit-end",
         "withdraw-begin", "withdraw-mid", "withdraw-end"],
)
def test_same_endpoints_do_not_erase_external_flow_timing(
    time, sequence, quantity, pre, post, terminal, gross,
):
    direction = {} if quantity > 0 else dict(
        source="account", target="investor", kind="WITHDRAWAL"
    )
    boundary = event(time, abs(quantity), pre, post, sequence=sequence, **direction)
    panel = panel_of(result_for(evidence(
        (100., terminal), meta=flow_metadata(), cashflows=[boundary],
    )))
    assert panel["status"] == "SUPPORTED_RETURN"
    assert metric(panel, "total_return") == pytest.approx(float(gross - 1), abs=2e-14, rel=0)
    assert metric(panel, "cagr") == pytest.approx(float(gross - 1), abs=2e-14, rel=0)
    assert panel["rows"][-1]["log_net_return"] == pytest.approx(math.log(float(gross)))
    assert panel["rows"][-1]["net_pnl"] == terminal - 100 - quantity
    assert metric(panel, "physical_funds_growth") == pytest.approx(terminal / 100 - 1)
    boundary_navs = [row["unit_nav"] for row in panel["unit_path"]
                     if row["origin"] in {"PRE_FLOW", "POST_FLOW"}]
    assert boundary_navs == pytest.approx([pre / 100, pre / 100])


def test_offsetting_same_timestamp_flows_cannot_be_netted_before_unitization():
    # Issue 20 units at NAV 1, then redeem 10 units at NAV 2. Net cashflow is 0.
    flows = [
        event(YEAR // 2, 20., 100., 120., event_id="deposit", sequence=1),
        event(YEAR // 2, 20., 240., 220., event_id="withdrawal", sequence=2,
              source="account", target="investor", kind="WITHDRAWAL"),
    ]
    panel = panel_of(result_for(evidence(
        (100., 220.), meta=flow_metadata(), cashflows=flows,
    )))
    assert panel["status"] == "SUPPORTED_RETURN"
    assert panel["rows"][-1]["units"] == 110
    assert panel["rows"][-1]["external_flow"] == 0
    assert metric(panel, "total_return") == 1
    assert metric(panel, "physical_funds_growth") == pytest.approx(1.2)
    assert [row["unit_nav"] for row in panel["unit_path"]] == [1., 1., 1., 2., 2., 2.]


@pytest.mark.parametrize("missing_side", ("pre_equity", "post_equity"))
def test_flow_timing_without_both_boundary_valuations_never_falls_back_to_dietz(missing_side):
    boundary = event(YEAR // 2, 100., 120., 220.)
    boundary[missing_side] = None
    panel = panel_of(result_for(evidence(
        (100., 240.), meta=flow_metadata(), cashflows=[boundary],
    )))
    assert panel["status"] == "BLOCKED"
    assert metric(panel, "total_return") is None
    assert metric(panel, "cagr") is None
    assert panel["rows"][-1]["simple_net_return"] is None
    assert panel["reasons"]


def test_no_fill_nav_includes_mtm_and_carry_but_not_second_payment_expenses():
    # Opening: cash 800 + 2 held units at 100 - debt 100 = 900.
    # Mark 110 adds 20; funding +12, interest -5, reward +3 => 930.
    # Paying accrued interest/reward and repaying principal only move balances.
    steps = [
        ("funding", "FUNDING", 12., 920., 932.),
        ("accrue-interest", "INTEREST", 5., 932., 927.),
        ("accrue-reward", "REWARD", 3., 927., 930.),
        ("pay-interest", "INTEREST", 5., 930., 930.),
        ("pay-reward", "REWARD", 3., 930., 930.),
        ("repay-principal", "BORROW_PRINCIPAL", 100., 930., 930.),
    ]
    flows = [event((i + 1) * YEAR // 8, amount, pre, post, event_id=name, kind=kind)
             for i, (name, kind, amount, pre, post) in enumerate(steps)]
    result = result_for(evidence((900., 930.), meta=flow_metadata(), cashflows=flows))
    panel = panel_of(result)
    assert panel["status"] == "SUPPORTED_RETURN"
    assert panel["rows"][-1]["net_pnl"] == 30
    assert panel["rows"][-1]["external_flow"] == 0
    assert metric(panel, "total_return") == pytest.approx(float(Fraction(1, 30)))
    assert metric(panel, "investment_max_drawdown") == pytest.approx(float(Fraction(5, 932)))
    assert metric(panel, "closed_trade_profit_factor") is None
    assert metric(panel, "closed_action_win_rate") is None
    inventory = result.to_dict()["input_inventory"][0]
    assert inventory["retained_tables"] == ["cashflows", "economic_path"]


@pytest.mark.parametrize("recapitalized", (False, True))
def test_negative_equity_and_recapitalization_keep_the_original_loss_in_reports(recapitalized):
    times, values = (0, YEAR // 2, YEAR), (100., 160., -40.)
    metadata = manifest(run="negative", end=YEAR)
    if recapitalized:
        times, values = (0, YEAR // 4, YEAR // 2, 3 * YEAR // 4, YEAR), (100., 160., -40., 100., 110.)
    bundle = evidence(values, times=times, meta=metadata)
    if recapitalized:
        data = bundle.record.data
        for row in data["tables"]["economic_path"][-2:]:
            row["segment_id"] = "recapitalized"
        data["manifest"].pop("table_digest")
        bundle = EvidenceBundle.from_frames(data["manifest"], **data["tables"])
    result = result_for(bundle)
    panel = panel_of(result)
    crossing = next(row for row in panel["rows"] if row["native_equity"] == -40.)
    assert crossing["simple_net_return"] == -1.25
    assert crossing["log_net_return"] is None
    assert crossing["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert metric(panel, "investment_max_drawdown") == 1.25
    assert metric(panel, "cagr") is None
    assert metric(panel, "total_return") == (None if recapitalized else -1.4)
    if recapitalized:
        assert "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING" in panel["reasons"]
        assert panel["rows"][-2]["unit_nav"] == 1
        assert panel["rows"][-2]["simple_net_return"] is None
        assert panel["metrics"]["investment_max_drawdown"]["status"] == "OBSERVED_PREFIX_ONLY"
    for public in (False, True):
        encoded = result.to_json(public=public)
        decoded = json.loads(encoded, parse_constant=lambda value: pytest.fail(value))
        summary = decoded["panels"][0] if public else decoded["series"][0]["panel"]
        assert metric(summary, "investment_max_drawdown") == 1.25
        assert metric(summary, "cagr") is None
    page = result.page(bundle.manifest.record.data["key"], limit=100).data
    assert page["rows"] == panel["rows"]
    assert "1.25" in result.markdown()


def test_strictly_positive_nav_ratio_underflow_does_not_invent_bankruptcy():
    # Every NAV and its logarithm is finite; only the intermediate quotient underflows.
    result = result_for(evidence((1., 1e200, 1e-200), times=(0, YEAR // 2, YEAR)))
    panel = panel_of(result)
    closing = panel["rows"][-1]
    expected_log = math.log(1e-200) - math.log(1e200)
    assert closing["unit_nav"] > 0
    assert closing["simple_net_return"] == -1  # Representable rounded simple loss.
    assert panel["unit_path"][-1]["log_net_return"] == pytest.approx(expected_log)
    assert closing["log_reason"] is None
    assert closing["log_net_return"] == pytest.approx(expected_log)
