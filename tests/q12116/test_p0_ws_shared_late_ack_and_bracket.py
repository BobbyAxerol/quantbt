"""W-S: SharedNettingV1 two owners, same symbol, late ACK after partial, bracket, cutoffs, restore, last-lot contention."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from quantbt.core.outcome_source import OutcomeInvalid
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_shared_owned_orders import BRACKETS, fills, twins, wallets


def _replay(
    side=1,
    *,
    at=13,
    size=3,
    owner="a",
    mode="incremental",
    horizon=60,
    extra_commands=(),
    extra_owners=(),
    extra_quotes=(),
    policy="received_release_v1",
):
    first = _command(10, 1, 0, -side, 5, 100, reduce_only=True)
    cmds = (first, cancel(20, 10, 7), _command(30, at, 0, -side, size, 100, reduce_only=True), *extra_commands)
    quotes = (_quote(1, 6, -side, 2, 100), _quote(2, 20, -side, 5, 100), *extra_quotes)
    request = gross(cmds, quotes, opening_lots=8 * side, horizon=horizon)
    book = request.financial.order_bundle
    book = replace(book, profile=replace(book.profile, report_mode=mode))
    owners = ((10, "a"), (20, "a"), (30, owner), *extra_owners)
    return SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=book)),
        command_owners=owners,
        opening_splits=((0, 0, "a", 5 * side), (0, 0, "b", 3 * side)),
        reduction_policy=policy,
    )


def _prefix_request(side=1, *, horizon=11, mode="incremental"):
    """Prefix matching _replay up to horizon (only commands/quotes available <= horizon)."""
    cmds = [_command(10, 1, 0, -side, 5, 100, reduce_only=True)]
    if horizon >= 7:
        cmds.append(cancel(20, 10, 7))
    quotes = [_quote(1, 6, -side, 2, 100)]
    if horizon >= 20:
        quotes.append(_quote(2, 20, -side, 5, 100))
    request = gross(tuple(cmds), tuple(quotes), opening_lots=8 * side, horizon=horizon)
    book = request.financial.order_bundle
    book = replace(book, profile=replace(book.profile, report_mode=mode))
    return FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=book))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ws_late_ack_cutoffs_separate_known_rights_from_physical_inventory(side, mode):
    """Before (11) and at (12) receipt, follow-up reduction is rejected; after (13) it fills."""
    # Before receipt & exact receipt tick -> refused
    for cutoff in (11, 12):
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            _replay(side, at=cutoff, size=3, owner="a", mode=mode).simulate()

    # Over-right reduction by owner 'a' at 13 -> refused
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _replay(side, at=13, size=4, owner="a", mode=mode).simulate()

    # Peer 'b' trying to steal 'a's remaining lot -> refused
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _replay(side, at=13, size=4, owner="b", mode=mode).simulate()

    # Valid follow-up at 13 -> fills remaining 3 lots of 'a'
    plan = _replay(side, at=13, size=3, owner="a", mode=mode)
    out = plan.simulate()
    ack, = [r.report for r in out.receipts if r.report.kind == "Canceled"]
    assert (ack.economic_at, ack.received_at, ack.filled) == (9, 12, 2)

    # Known rights lag physical fill (economic_at=20, received_at=23)
    assert out.received_lots(11) == {(0, 0, "net", "a"): 3 * side, (0, 0, "net", "b"): 3 * side}
    assert out.received_lots(22) == {(0, 0, "net", "a"): 3 * side, (0, 0, "net", "b"): 3 * side}
    assert out.received_lots(23) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 3 * side}

    # Independent integer ledger reconstruction
    filled_rows = fills(out)
    assert [r.owner for r in filled_rows] == ["a", "a"]
    assert [r.signed_lots for r in filled_rows] == [-2 * side, -3 * side]
    assert sum(r.signed_lots for r in filled_rows) == -5 * side
    assert wallets(out) == {(0, 1): (20000, 0)}
    assert out.physical.nav == 20000

    # Negative control: received_fills_v1 must NOT release remainder after cancel ACK
    old_policy = replace(plan, reduction_policy="received_fills_v1")
    assert old_policy.identity != plan.identity
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        old_policy.simulate()
    with pytest.raises(ValueError, match="identity"):
        old_policy.reconcile(out.physical, expected_plan_identity=plan.identity)


@pytest.mark.parametrize("side", [1, -1])
def test_ws_contention_on_final_one_lot(side):
    """Owner 'a' drains to final 1 lot; peer theft or double-spend of that 1 lot is rejected."""
    # 'a' reduces 2 lots at 13 (fills at 20, received at 23), leaving 'a' with 1 lot and 'b' with 3 lots.
    # Valid: 'a' reduces the final 1 lot at 24 (fills at 30).
    ok_plan = _replay(
        side,
        at=13,
        size=2,
        owner="a",
        extra_commands=(_command(40, 24, 0, -side, 1, 100, reduce_only=True),),
        extra_owners=((40, "a"),),
        extra_quotes=(_quote(3, 30, -side, 5, 100),),
    )
    ok_out = ok_plan.simulate()
    assert [r.signed_lots for r in fills(ok_out)] == [-2 * side, -2 * side, -1 * side]
    assert ok_out.received_lots(22)[(0, 0, "net", "a")] == 3 * side
    assert ok_out.received_lots(23)[(0, 0, "net", "a")] == 1 * side
    assert ok_out.received_lots(60) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 3 * side}
    assert wallets(ok_out) == {(0, 1): (20000, 0)}

    # Contention A: peer 'b' tries to consume 4 lots (stealing 'a's final 1 lot)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _replay(
            side,
            at=13,
            size=2,
            owner="a",
            extra_commands=(_command(40, 24, 0, -side, 4, 100, reduce_only=True),),
            extra_owners=((40, "b"),),
            extra_quotes=(_quote(3, 30, -side, 5, 100),),
        ).simulate()

    # Contention B: 'a' tries to spend its final 1 lot twice before receipt (40=1, 41=1)
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _replay(
            side,
            at=13,
            size=2,
            owner="a",
            extra_commands=(
                _command(40, 24, 0, -side, 1, 100, reduce_only=True),
                _command(41, 25, 0, -side, 1, 100, reduce_only=True),
            ),
            extra_owners=((40, "a"), (41, "a")),
            extra_quotes=(_quote(3, 30, -side, 5, 100),),
        ).simulate()

    # Contention C: 'a' requests 2 lots when only 1 remains after partial+cancel+2
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _replay(
            side,
            at=13,
            size=2,
            owner="a",
            extra_commands=(_command(40, 24, 0, -side, 2, 100, reduce_only=True),),
            extra_owners=((40, "a"),),
            extra_quotes=(_quote(3, 30, -side, 5, 100),),
        ).simulate()


@pytest.mark.parametrize("cutoff", [11, 12, 13])
def test_ws_checkpoint_restore_before_at_and_after_receipt_and_refusal_immutability(cutoff):
    """Restore at cutoffs 11 (<12), 12 (==12), and 13 (>12) matches fresh simulation bit-for-bit."""
    full_plan = _replay(1, at=14, size=3, owner="a")
    baseline = full_plan.simulate()
    prefix = _prefix_request(1, horizon=cutoff)
    schema = "ag.ws.shared.late_ack.v1"

    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        packet = session.checkpoint(caller_schema=schema, caller_state=full_plan.identity.encode())

    restored, saved = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with restored:
        # Refusal immutability: mutating prior prefix on append must raise & leave session.state() untouched
        state_before = restored.state()
        bad_req = FinancialExecutionRequestV1(
            financial=replace(
                full_plan.financial_request.financial,
                order_bundle=replace(full_plan.financial_request.financial.order_bundle, scheduled_commands=()),
            )
        )
        with pytest.raises(ValueError, match="removed or changed a prior external event"):
            restored.append(bad_req, expected_generation=0)
        assert restored.state() == state_before

        # Negative control at cutoff=13: retroactive order at at=13 <= sealed_horizon=13 must be refused
        if cutoff == 13:
            retro_plan = _replay(1, at=13, size=3, owner="a")
            with pytest.raises(ValueError, match="causal admission"):
                restored.append(retro_plan.financial_request, expected_generation=0)
            assert restored.state() == state_before

        # Valid continuation matches fresh simulate()
        restored.append(full_plan.financial_request, expected_generation=0)
        _advance(restored)
        physical = restored.result(finalize=True)

        # Refusal immutability: wrong identity on reconcile must raise without changing physical state
        with pytest.raises(ValueError, match="identity"):
            full_plan.reconcile(physical, expected_plan_identity="0" * 64)
        actual = full_plan.reconcile(physical, expected_plan_identity=saved.decode())

    assert actual.receipts == baseline.receipts
    assert actual.funding == baseline.funding
    assert wallets(actual) == wallets(baseline)
    assert actual.received_lots(11) == baseline.received_lots(11)
    assert actual.received_lots(22) == baseline.received_lots(22)
    assert actual.received_lots(23) == baseline.received_lots(23)


def test_ws_bracket_protected_inventory_cross_owner_and_late_manual_refusals():
    """Two owners with incremental brackets on same symbol: manual reduce-only and cross-owner cancel refused."""
    req = twins(oco="fill", last=85)
    # 1. Manual reduce-only after bracket exit/sibling cancel does NOT grant manual rights
    cmd = _command(55, 35, 0, -1, 1, 120, reduce_only=True)
    book = replace(req.financial.order_bundle, scheduled_commands=(cmd,))
    bad_manual = SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(req.financial, order_bundle=book)),
        command_owners=BRACKETS + ((55, "a"),),
        reduction_policy="received_release_v1",
    )
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        bad_manual.simulate()

    # 2. Cross-owner cancel of peer's bracket parent (200 owned by 'b') refused before native execution
    cross_cancel = cancel(99, 200, 10)
    book2 = replace(req.financial.order_bundle, scheduled_commands=(cross_cancel,))
    with pytest.raises(ValueError, match="amend/cancel"):
        SharedNettingV1.from_orders(
            financial_request=FinancialExecutionRequestV1(financial=replace(req.financial, order_bundle=book2)),
            command_owners=BRACKETS + ((99, "a"),),
        )

    # 3. Valid baseline bracket run preserves exact ownership, cash, NAV, and last-lot protection
    ok = SharedNettingV1.from_orders(financial_request=req, command_owners=BRACKETS).simulate()
    assert ok.received_lots(28) == {(0, 0, "net", "a"): 3, (0, 0, "net", "b"): 3}
    assert ok.received_lots(29) == {(0, 0, "net", "a"): 3, (0, 0, "net", "b"): 0}
    assert wallets(ok) == {(0, 1): (19975, 0)}
    assert ok.physical.nav == 19975


def test_ws_contract_probe_mixing_opening_splits_and_bracket_same_symbol():
    """Probe whether SharedNettingV1 accepts or rejects mixing opening_splits + AlgorithmBracket on same symbol."""
    parent = template(order_id=100, task_id=77, command_id=100, demand_count=2)
    policy = AlgorithmBracket(
        activation="incremental",
        oco="fill",
        source="last",
        stop_ticks=90,
        take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),),
    )
    alg = ExecutionAlgorithmBundle(
        tasks=(task(policy, place=parent, policy_id=1, command_id_base=1000),),
        observations=(observation(1, 12, 110),),
    )
    quotes = (
        opportunity(1, 6, 2),
        opportunity(2, 16, 2, side=-1, price=110),
    )
    base = gross((), quotes, opening_lots=5, horizon=60).financial
    req = FinancialExecutionRequestV1(
        financial=replace(base, order_bundle=replace(base.order_bundle, algorithm_bundle=alg))
    )
    plan = SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=((1000, "a"),),
        opening_splits=((0, 0, "a", 2), (0, 0, "b", 3)),
        reduction_policy="received_release_v1",
    )
    out = plan.simulate()
    # Locked contract oracle (no catch-all): a started with 2, bracket filled +2 and TP exited -2 -> a=2, b=3 untouched, PnL=+20
    assert out.received_lots(60) == {(0, 0, "net", "a"): 2, (0, 0, "net", "b"): 3}
    assert wallets(out) == {(0, 1): (20020, 0)}
    assert [r.signed_lots for r in fills(out)] == [2, -2]
