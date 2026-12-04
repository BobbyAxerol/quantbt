"""Literal RI-04 Quick accounting, chronology, and rights controls."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.diagnostics import DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.errors import EvidenceConflict
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import mark
from tests.apf_q12113.test_sources import _directory
from tests.diagnostics.test_quick_preflight import HOUR, account, inputs, state


def analyze(values, labels):
    evidence = account(values=values, end=len(values) - 1)
    states = tuple(state(i - 1, i, label=label, revision=f"s{i}", expires=i + 1)
                   for i, label in enumerate(labels) if label is not None)
    view = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    return view.analyze_quick(**inputs(evidence, states)).data


def by_label(result):
    return {row["label"]: row for row in result["states"]}


def test_quick_pnl_and_return_moments_use_actual_nonadjacent_state_periods():
    result = analyze([100., 110., 88., 132.], ["A", "B", "A"])
    money = result["state_net_pnl"]
    grouped = by_label(money)
    assert money["currency"] == "USD"
    assert money["account"]["net_pnl"] == pytest.approx(32)
    assert grouped["A"]["net_pnl"] == pytest.approx(54)
    assert grouped["B"]["net_pnl"] == pytest.approx(-22)
    assert money["reconciliation"]["status"] == "RECONCILED"
    assert money["reconciliation"]["residual"] == pytest.approx(0)
    returns = by_label(result["state_period_returns"])
    assert result["state_period_returns"]["variance_ddof"] == 0
    assert returns["A"]["periods"] == returns["A"]["eligible_periods"] == 2
    assert returns["A"]["mean"] == pytest.approx(Fraction(3, 10))
    assert returns["A"]["volatility"] == pytest.approx(Fraction(1, 5))
    assert returns["B"]["mean"] == pytest.approx(Fraction(-1, 5))
    assert returns["B"]["volatility"] == 0


def test_quick_episode_anchors_preserve_inherited_drawdown_and_contiguous_runs():
    report = analyze([100., 110., 88., 96.8, 92.], ["A", "B", "A", "A"])
    episodes = report["episodes"]["episodes"]
    assert [(ep["label"], ep["start_ns"], ep["end_ns"]) for ep in episodes] == [
        ("A", 0, HOUR), ("B", HOUR, 2 * HOUR), ("A", 2 * HOUR, 4 * HOUR)]
    a, b, later = episodes
    assert a["left_censored"] and not a["right_censored"]
    assert not b["left_censored"] and not b["right_censored"]
    assert b["local_max_drawdown"] == pytest.approx(.2)
    assert later["left_boundary"] == "STATE_CHANGE" and later["right_boundary"] == "HORIZON_END"
    assert later["periods"] == 2 and later["right_censored"]
    assert later["opening_unit_nav"] == pytest.approx(.88)
    assert later["opening_global_drawdown"] == pytest.approx(.2)
    assert later["worst_global_drawdown"] == pytest.approx(.2)
    assert later["local_max_drawdown"] == pytest.approx(Fraction(6, 121))
    assert later["simple_return"] == pytest.approx(Fraction(1, 22))
    assert report["canonical"]["investment_max_drawdown"]["value"] == pytest.approx(.2)


def test_quick_unknown_preserves_money_but_breaks_same_label_episode():
    report = analyze([100., 110., 88., 96.8], ["A", None, "A"])
    money = by_label(report["state_net_pnl"])
    assert money["A"]["net_pnl"] == pytest.approx(18.8)
    assert money["UNKNOWN"]["net_pnl"] == pytest.approx(-22)
    assert report["state_net_pnl"]["account"]["net_pnl"] == pytest.approx(-3.2)
    assert by_label(report["state_period_returns"])["UNKNOWN"]["mean"] == pytest.approx(-.2)
    episodes = report["episodes"]
    assert episodes["status"] == "OBSERVED_ONLY" and episodes["unknown_periods"] == 1
    before, after = episodes["episodes"]
    assert before["right_boundary"] == after["left_boundary"] == "UNKNOWN_STATE"
    assert before["right_censored"] and after["left_censored"]
    assert after["opening_global_drawdown"] == pytest.approx(.2)
    assert after["local_max_drawdown"] == 0


@pytest.mark.parametrize("terminal", [0., -50.])
def test_quick_terminal_loss_survives_missing_log_and_later_denominators(terminal):
    report = analyze([100., terminal, terminal], ["A", "B"])
    money = report["state_net_pnl"]
    assert money["account"]["net_pnl"] == terminal - 100
    assert money["account"]["status"] == "OBSERVED_ONLY"
    assert by_label(money)["B"]["net_pnl"] is None
    assert money["reconciliation"]["status"] == "RECONCILED"
    returns = by_label(report["state_period_returns"])
    assert returns["A"]["mean"] == terminal / 100 - 1
    assert returns["A"]["log_eligible_periods"] == 0
    assert returns["B"]["mean"] is None and returns["B"]["missing_periods"] == 1
    assert report["canonical"]["closing_physical_equity"] == terminal
    bad = report["canonical"]["invalidity"]
    assert bad[0]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert "NONPOSITIVE_CAPITAL_CONTINUATION" in bad[1]["reasons"]
    (episode,) = report["episodes"]["episodes"]
    assert episode["right_boundary"] == "ACCOUNT_TERMINATED" and episode["right_censored"]
    assert episode["local_max_drawdown"] == 1 - terminal / 100


def test_quick_all_unknown_only_blocks_episode_view():
    report = analyze([100., 90., 90.], [None, None])
    assert report["episodes"]["status"] == "UNAVAILABLE"
    assert report["episodes"]["episodes"] == []
    assert by_label(report["state_net_pnl"])["UNKNOWN"]["net_pnl"] == -10
    assert by_label(report["state_period_returns"])["UNKNOWN"]["eligible_periods"] == 2


def test_quick_blocked_account_and_unrequested_views_do_not_compute():
    bad = account(points=[mark(0, 100.), mark(2 * HOUR, 105.)], end=2)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((bad,)))
    blocked = service.analyze_quick(**inputs(bad)).data
    assert blocked["qualification"]["account_reason"] == "OBSERVED_VALUATION_GRID_INCOMPLETE"
    assert blocked["canonical"] is blocked["state_net_pnl"] is None
    assert service.work["normalizations"] == 0

    valid = account(values=[100., 110.], end=1)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((valid,)))
    qualified = service.analyze_quick(**inputs(valid, outputs=("QUALIFICATION",))).data
    assert qualified["canonical"] is None and service.work["normalizations"] == 0
    chosen = service.analyze_quick(**inputs(valid, outputs=("STATE_NET_PNL", "CLOSED_ACTION_RECOVERY"))).data
    assert chosen["state_net_pnl"]["account"]["net_pnl"] == 10
    assert chosen["state_period_returns"] is chosen["episodes"] is None
    assert chosen["qualification"]["outputs"][1]["reason"] == "CLOSED_ACTION_ROSTER_REQUIRED"
    assert service.work["normalizations"] == 1 and service.work["financial_replays"] == 0


def test_quick_analysis_uses_same_authorization_before_warm_cache_and_matches_folder(tmp_path):
    evidence = account(values=[100., 110., 88.], end=2)
    state_a = state(-1, 0, expires=2)
    args = inputs(evidence, (state_a,))
    _directory(tmp_path / "account", evidence)
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(tmp_path))
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    first = memory.analyze_quick(**args)
    assert folder.analyze_quick(**args) == first
    assert memory.analyze_quick(**args) == first
    assert memory.work["normalizations"] == memory.work["cache_hits"] == 1
    ref = args["context"].witness(state_a).manifest_id
    restricted = replace(args["access"], manifests=tuple(x for x in args["access"].manifests if x != ref))
    with pytest.raises(PermissionError, match="authorized"):
        memory.analyze_quick(**(args | {"access": restricted}))
    assert memory.work["cache_hits"] == 1


def test_quick_rejects_canonical_panel_with_changed_period_even_at_same_id(monkeypatch):
    evidence = account(values=[100., 110., 88.], end=2)
    args = inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    panel = service._panel(evidence, args["plan"]).data
    panel["rows"][1]["period_start_ns"] += 1
    monkeypatch.setattr(service, "_panel", lambda *unused: Record.of(panel))
    with pytest.raises(EvidenceConflict, match="authorized Quick account and periods"):
        service.analyze_quick(**args)
