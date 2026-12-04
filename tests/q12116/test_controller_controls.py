"""Synthetic contract/oracle witnesses, never native financial evidence."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.core import order_bar_controller as bar
from tools.q121_runtime.controller_controls import (
    NAMES, HOUR, MS, build_request, mutation_pair, prefix_request, request_sha256, pilot_roster,
)
from tools.q121_runtime.controller_controls_oracle import GOLDENS, audit_money


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_fixed_typed_ingress(name, retention):
    envelope = build_request(name, retention=retention)
    envelope.validate_components()
    assert bar.validate_request(envelope.financial)
    assert "financial_ohlc_controller_v1" in envelope.handshake.required_capabilities
    assert envelope.financial.opening_balances == ((0, 0, (2_000_000_000_000, 0, 0, 0, 0, 0, 0)),)
    assert len(request_sha256(envelope)) == 64
    assert envelope.financial.retention == retention


def test_requests_do_not_share_mutable_state_or_confuse_carry_ownership():
    one, two = build_request("paid_open"), build_request("paid_open")
    assert one is not two and one.financial.order_bundle is not two.financial.order_bundle
    bindings = one.financial.order_bundle.instruments
    assert [(v.symbol, v.kind, v.instrument) for v in bindings] == [
        (0, "spot", None), (1, "position", 0), (2, "position", 1)]
    assert not one.financial.order_bundle.scheduled_commands
    assert not one.financial.operations  # No supplied fill or shadow account.


def test_payment_not_receivable_is_declared_spendable():
    paid, unpaid, short = (build_request(n).financial for n in NAMES[:3])
    kinds = lambda r: [e.kind for e in r.carry_bundle.events]
    assert "redeem_payment" in kinds(paid)
    assert "redeem_payment" not in kinds(unpaid)
    assert next(e.payload[1] for e in short.carry_bundle.events if e.kind == "redeem_payment") == 10_000
    assert all(r.currencies[2].principal_limit == 0 for r in (paid, unpaid, short))


def test_future_mutation_preserves_exact_prior_request_and_changes_suffix():
    one, two, cutoff = mutation_pair()
    assert request_sha256(one) != request_sha256(two)
    assert request_sha256(prefix_request(one, cutoff)) == request_sha256(prefix_request(two, cutoff))
    assert cutoff == 2 * HOUR + MS


def test_fixed_future_roster_is_eleven_no_retry_accounts():
    rows = pilot_roster()
    assert tuple(rows) == tuple(f"B{i:02d}" for i in range(1, 12))
    assert rows["B07"].financial.retention == "compact"
    assert rows["B08"].financial.retention == "score"
    assert request_sha256(rows["B10"]) == request_sha256(rows["B11"])
    assert request_sha256(rows["B05"]) != request_sha256(rows["B09"])
    for row in rows.values():
        row.validate_components()
        assert bar.validate_request(row.financial)


def synthetic_money(name):
    """Literal miniature output for exercising the cold oracle only."""
    g = GOLDENS[name]
    rows = [(0, 0, 0, 0, 0, 0, 0), (1, 1, 1, 1, 0, 2, 0), (2, 2, 2, 2, 0, 2, 5)]
    changes = [(2_000_000_000_000, 1_900_000_000_000), (0, g.usd_available), (0, g.usd_receivable)]
    audit = [dict(committed_at=at, reason=reason, actual_fill_lots=fill, actual_position_lots=position,
        status="IOC_COMMITTED", stop_ticks=9000 if reason == "ENTRY" else None,
        take_ticks=12000 if reason == "ENTRY" else None, average_entry=100.,
        ambiguous=name == "dual_touch" and reason == "STOP")
        for at, reason, fill, position in g.fills]
    if not g.fills:
        audit.append(dict(status="IOC_NO_FILL", reason="ENTRY", committed_at=HOUR + 2 * MS))
    return SimpleNamespace(balance_keys=np.array([0, 0, 0, 2], dtype="uint32"),
        balance_counts=np.array([1_900_000_000_000, 0, 0, 0, 0, 0, 0,
            g.usd_available, 0, 0, 0, 0, g.usd_receivable, 0], dtype="int64"),
        posting_metadata=np.array(rows, dtype="int64").ravel(),
        posting_counts=np.array(changes, dtype="int64").ravel(), audit_posting_rows=3,
        position_keys=np.array([0, 1], dtype="uint32"),
        position_lots=np.array([g.position_lots], dtype="int64"),
        position_realized_counts=np.array([g.realized_count], dtype="int64"),
        nav=19019. + (g.usd_available + g.usd_receivable) / 100_000_000,
        bar_controller=dict(actual_position_lots=g.position_lots, audit_dropped=0,
            audit_detail_status="AVAILABLE", residual_exit_latched=g.residual, audit=audit))


@pytest.mark.parametrize("name", NAMES)
def test_literal_goldens_and_full_balance_chain(name):
    assert audit_money(name, synthetic_money(name))["scope"] == "supplied_packet_not_native_execution"


@pytest.mark.parametrize("field", ("balance_counts", "posting_counts", "position_lots", "nav", "controller"))
def test_money_mutation_rejected(field):
    output = synthetic_money("paid_open")
    if field == "nav":
        output.nav += .01
    elif field == "controller":
        output.bar_controller["audit"][0]["stop_ticks"] += 1
    else:
        getattr(output, field)[0] += 1
    with pytest.raises(ValueError):
        audit_money("paid_open", output)


def test_clock_and_audit_omission_rejected():
    one = synthetic_money("dual_touch")
    one.bar_controller["audit"][-1]["committed_at"] -= MS
    with pytest.raises(ValueError, match="clocks"):
        audit_money("dual_touch", one)
    two = synthetic_money("paid_open")
    two.bar_controller["audit_dropped"] = 1
    with pytest.raises(ValueError, match="audit"):
        audit_money("paid_open", two)


def test_bad_name_and_controller_symbol_collision_rejected():
    with pytest.raises(ValueError):
        build_request("automatic_best_strategy")
    request = build_request("paid_open").financial
    binding = replace(request.order_bundle.instruments[1], instrument=1)
    changed = replace(request, order_bundle=replace(request.order_bundle,
        instruments=(request.order_bundle.instruments[0], binding, request.order_bundle.instruments[2])))
    with pytest.raises(ValueError, match="exclusive"):
        bar.validate_request(changed)


def test_prefix_cannot_backdate_grid_or_controller_action():
    request = build_request("paid_open")
    early = prefix_request(request, HOUR + MS)
    early.validate_components()
    assert all(e.kind != bar.OPEN for e in early.financial.carry_bundle.events)
    assert bar.validate_request(early.financial)


def test_resource_inventory_tolerates_only_vanished_entries(tmp_path, monkeypatch):
    from pathlib import Path
    from tools.q121_runtime.controller_controls_source import allocated
    vanishing = tmp_path / "temporary.lock"
    vanishing.write_bytes(b"x")
    real = Path.stat
    def stat(path, *args, **kwargs):
        if path == vanishing:
            raise FileNotFoundError(path)
        return real(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", stat)
    assert allocated(tmp_path) == real(tmp_path).st_blocks * 512
