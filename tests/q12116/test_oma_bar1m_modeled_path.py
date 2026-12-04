"""Public path oracle for native matching of pre-open cash-spot limits."""

import base64
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionFee
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.contracts.test_oma_minute_resolution import START, bundle, row
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_multi_close import C4, END, fill_facts, financial_request
from tests.q12116.test_oma_bar1m_public_close import ASSETS, Actor, C2, C3, endpoint, market_inputs


def range_inputs(path, *, high="110", low="90", volume="1"):
    rows = [row("trade", START+C2, START+C3, START+C4, price="100", volume=volume),
            row("trade", START+C3, START+C4, START+C4+1, index=1, price="100", volume=volume)]
    for source in rows:
        source["payload"].update(high=high, low=low)
    return replace(market_inputs(), modeled_path=path,
                   execution_minutes=bundle("modeled-path", (rows,), assets=ASSETS),
                   execution_interval=DataIntervalV1(START+C2, START+C4))


def cash_spot_request(*, feedback_latency=1):
    component = financial_request().financial
    return FinancialExecutionRequestV1(financial=replace(
        component,
        opening_balances=(*component.opening_balances, (0, 1, (1, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(component.order_bundle, profile=replace(
            component.order_bundle.profile, feedback_latency_ns=feedback_latency)),
    ))


class PathActor(Actor):
    def on_order_event(self, context):
        assert context.observations.known_liquidity_values.size == 0
        signal = context.parent_bar_close("ETH")
        self.trace.append((context.received_at, None if signal is None else signal.selected.value,
                           context.known_balance_count(0, 1)))
        if signal is not None and not self.submitted:
            context.submit(place(30, 0, price=95, lots=1).command)
            context.submit(place(31, 0, side=-1, price=105, lots=1).command)
            self.submitted = True


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,order_id,ticks,cash,base", (
    ("OHLC", 31, 105, (20_010, 95), (0, 0)),
    ("OLHC", 30, 95, (19_905, 0), (1, 1)),
))
def test_completed_minute_path_selects_first_touch_from_one_shared_cap(feedback, path, order_id, ticks, cash, base):
    actor = PathActor()
    result = endpoint().simulate(financial_request=cash_spot_request(), market_inputs=range_inputs(path),
                                 strategy=actor, feedback_policy=feedback)
    # Both orders reach C2+1 after the first minute opens, so neither may
    # consume its range even though the first and second bars have equal OHLC.
    assert fill_facts(result) == [(order_id, C4, C4, C4+20, ticks, 1)]
    counts = balances(result)
    assert counts[(0, 0)] == (*cash, 0, 0, 0, 0, 0)
    assert counts[(0, 1)] == (*base, 0, 0, 0, 0, 0)
    assert result.nav == 20_105
    assert next(base for at, _, base in actor.trace if at == C4+19) == 0
    assert actor.trace[-1] == (C4+20, None, base[0])
    assert result.metadata["bar1m_close_v1"]["intraminute_path"] == path
    assert result.metadata["bar1m_close_v1"]["clock_model"] == "MODELED_PATH_AT_CLOSE"
    provenance = result.native.modeled_bar_path_fills_v1()
    assert provenance["evidence_class"] == "modeled_path"
    touch, = provenance["rows"]
    recorded_fill, = [report for report in reports(result) if report["report_kind"] == 3]
    assert (touch["report_id"], touch["source_id"], touch["source_event_id"], touch["source_sequence"]) == (
        recorded_fill["report_id"], 1, 3, 3)
    assert (touch["bar_open_at"], touch["bar_close_at"], touch["path"], touch["segment"],
            touch["distance_ticks"], touch["price_ticks"]) == (C3, C4, path, 0, 5, ticks)
    operation, = [row for row in result.financial_audit_page("account.operations", 0)["rows"]
                  if row["operation_id"] == touch["operation_id"]]
    assert operation["correlation_id"] == order_id
    touch["path"] = "untrusted_consumer_mutation"
    assert result.native.modeled_bar_path_fills_v1()["rows"][0]["path"] == path
    assert {(r["economic_at"], r["received_at"]) for r in reports(result) if r["report_kind"] == 1} == {
        (C2+1, C2+2)
    }


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_modeled_path_checkpoint_and_mutation_keep_client_receipt_frontier(feedback):
    request = cash_spot_request(feedback_latency=30)
    prepared = prepare_bar1m_close(request, range_inputs("OLHC"), feedback_policy=feedback)
    whole_actor = PathActor()
    whole = endpoint().simulate(financial_request=request, market_inputs=range_inputs("OLHC"),
                                strategy=whole_actor, feedback_policy=feedback)
    narrow_actor = PathActor()
    narrow = endpoint().simulate(financial_request=request, market_inputs=range_inputs("OLHC", high="104", low="96"),
                                 strategy=narrow_actor, feedback_policy=feedback)
    assert fill_facts(whole) == [(30, C4, C4, C4+30, 95, 1)]
    assert fill_facts(narrow) == []
    assert narrow.native.modeled_bar_path_fills_v1()["rows"] == []
    assert [line for line in whole_actor.trace if line[0] < C4+30] == narrow_actor.trace
    assert whole.metadata["information_snapshot_fingerprint"] == narrow.metadata["information_snapshot_fingerprint"]
    assert whole.metadata["execution_plan"]["plan_fingerprint"] != narrow.metadata["execution_plan"]["plan_fingerprint"]

    checkpoints = []
    actor = PathActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3+30) as warm:
        for generation, cutoff in enumerate((C3+30, C4+19)):
            if generation:
                warm.append(cutoff, expected_generation=generation-1)
            warm.drain(actor)
            if generation:
                with pytest.raises(ValueError, match="finalization requires the modeled BAR path publication"):
                    warm.result(finalize=True)
                assert not warm.state()["finalized"]
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
            assert fill_facts(warm.result()) == fill_facts(whole)[:generation]
            checkpoints.append((checkpoint, warm.state()))
        warm.append(END, expected_generation=1)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)
    assert actor.trace == whole_actor.trace

    for checkpoint, state in checkpoints:
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=checkpoint.fingerprint,
                                                 caller_schema=CALLER)
        with cold:
            assert cold.state() == state
            generation = checkpoint.progress.generation
            assert cold.continuation_work()["inherited_nonzero_fills"] == generation
            saved = resume_actor(caller)
            actor = PathActor()
            actor.trace, actor.submitted = saved.trace, saved.submitted
            cold.append(END, expected_generation=generation)
            cold.drain(actor)
            result = cold.result(finalize=True)
            assert facts(result) == facts(whole)
            assert result.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()
            assert actor.trace == whole_actor.trace
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 1 - generation


def detached_path_plan(feedback, *, terminal):
    request = cash_spot_request()
    if terminal:
        component = request.financial
        orders = component.order_bundle
        request = replace(request, financial=replace(component, order_bundle=replace(
            orders, profile=replace(orders.profile, maximum_reports_per_order=1))))
    return prepare_bar1m_close(request, range_inputs("OLHC"), feedback_policy=feedback)


def detached_path_reader():
    from _quantbt_native import _quantbt_native as native
    import quantbt

    payload = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == payload["core"]
    assert str(Path(native.__file__).resolve()) == payload["native"]
    terminal = payload["terminal"]
    prepared = detached_path_plan(payload["feedback"], terminal=terminal)
    assert prepared.plan.plan_fingerprint == payload["plan"]
    assert prepared.plan.projection_fingerprint == payload["projection"]
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(
        payload["manifest"], base64.b64decode(payload["packet"], validate=True))
    cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=payload["seal"], caller_schema=CALLER)
    expected_fills = [] if terminal else [(30, C4, C4, C4+20, 95, 1)]
    expected_balances = {
        (0, 0): (19_905, 95 if terminal else 0, 0, 0, 0, 0, 0),
        (0, 1): (0 if terminal else 1, 1, 0, 0, 0, 0, 0),
    }
    with cold:
        assert cold.state() == payload["state"]
        assert (checkpoint.progress.generation, checkpoint.progress.horizon, checkpoint.progress.finalized) == (1, C4+19, False)
        assert caller == base64.b64decode(payload["caller"], validate=True)
        work = cold.continuation_work()
        assert work["restored"] and work["inherited_nonzero_fills"] == len(expected_fills)
        assert work["physical_suffix"].original_nonzero_fills == 0
        prefix = cold.result()
        assert fill_facts(prefix) == expected_fills and balances(prefix) == expected_balances
        assert prefix.metadata["execution_plan"] == prepared.plan.to_dict()
        assert prefix.metadata["bar1m_close_v1"] == dict(prepared.provenance)
        assert prefix.metadata["information_snapshot_fingerprint"] == prepared.information.fingerprint
        prefix_touch = prefix.native.modeled_bar_path_fills_v1()

        saved = resume_actor(caller)
        actor = PathActor()
        actor.trace, actor.submitted = saved.trace, saved.submitted
        assert actor.submitted and actor.trace[-1] == (C4+19, None, 0)
        prefix_count = len(actor.trace)
        cold.append(C4+20 if terminal else END, expected_generation=1)
        if terminal:
            with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as fault:
                cold.drain(actor)
            result = SimpleNamespace(native=fault.value.quantbt_financial_partial)
            assert cold.state()["horizon"] == C4+20 and not cold.state()["finalized"]
            assert prefix_touch["rows"] == [] and len(actor.trace) == prefix_count
        else:
            cold.drain(actor)
            result = cold.result(finalize=True)
            assert cold.state()["finalized"] and result.nav == 20_105
            assert actor.trace[prefix_count:] == [(C4+20, None, 1)]
            touch, = prefix_touch["rows"]
            assert prefix_touch["schema"] == "quantbt.modeled_bar_path_fills.v1"
            assert prefix_touch["evidence_class"] == "modeled_path"
            assert (touch["source_id"], touch["source_event_id"], touch["source_sequence"]) == (1, 3, 3)
            assert (touch["bar_open_at"], touch["bar_close_at"], touch["path"], touch["segment"],
                    touch["distance_ticks"], touch["price_ticks"]) == (C3, C4, "OLHC", 0, 5, 95)
            fill, = [row for row in reports(result) if row["report_kind"] == 3]
            assert fill["report_id"] == touch["report_id"]
            operation, = [row for row in result.financial_audit_page("account.operations", 0)["rows"]
                          if row["operation_id"] == touch["operation_id"]]
            assert (operation["kind"], operation["correlation_id"], operation["economic_at"]) == ("SpotFill", 30, C4)

        assert result.native.modeled_bar_path_fills_v1() == prefix_touch
        assert fill_facts(result) == expected_fills and balances(result) == expected_balances
        assert [(row["order_id"], row["requested_at"]) for row in commands(result)] == [(30, C2), (31, C2)]
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
    print(json.dumps({"pid": os.getpid(), "plan": prepared.plan.plan_fingerprint, "seal": checkpoint.fingerprint}))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("terminal", (False, True), ids=("committed-touch", "pending-terminal"))
def test_modeled_path_restores_before_publication_in_a_separate_process(feedback, terminal):
    from _quantbt_native import _quantbt_native as native
    import quantbt

    prepared = detached_path_plan(feedback, terminal=terminal)
    actor = PathActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3+20) as warm:
        warm.drain(actor)
        warm.append(C4+19, expected_generation=0)
        warm.drain(actor)
        caller = actor_bytes(actor)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        state = warm.state()
    record = {
        "manifest": checkpoint.manifest(), "seal": checkpoint.fingerprint, "state": state,
        "caller": base64.b64encode(caller).decode("ascii"),
        "packet": base64.b64encode(checkpoint.packet).decode("ascii"),
        "feedback": feedback, "terminal": terminal, "plan": prepared.plan.plan_fingerprint,
        "projection": prepared.plan.projection_fingerprint,
        "core": str(Path(quantbt.__file__).resolve()), "native": str(Path(native.__file__).resolve()),
    }
    admitted_paths = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted_paths, *sys.path]))
    entry = (
        f"import sys; sys.path[:] = {child_path!r}; "
        f"from {__name__} import detached_path_reader; detached_path_reader()"
    )
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
        text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr
    confirmation = json.loads(worker.stdout)
    assert confirmation["pid"] != os.getpid()
    assert (confirmation["plan"], confirmation["seal"]) == (prepared.plan.plan_fingerprint, checkpoint.fingerprint)


def test_modeled_path_rejects_non_gtc_before_order_admission():
    with pytest.raises((RuntimeError, ValueError), match="UNSUPPORTED_MODELED_BAR_PATH_COMMAND"):
        endpoint().simulate(financial_request=cash_spot_request(), market_inputs=range_inputs("OHLC"),
                            strategy=Actor("ioc"), feedback_policy=FEEDBACK_POLICIES[0])


def test_modeled_path_refuses_out_of_band_vertices_before_any_callback(monkeypatch):
    component = cash_spot_request().financial
    orders = component.order_bundle
    instrument = replace(orders.instruments[0], upper_price_ticks=108)
    request = FinancialExecutionRequestV1(financial=replace(
        component, order_bundle=replace(orders, instruments=(instrument,))))

    def unexpected(*args, **kwargs):
        pytest.fail("out-of-band path reached the native owner")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match="BAR1M_PATH_PRICE_BAND"):
        endpoint().simulate(financial_request=request, market_inputs=range_inputs("OHLC"),
                            strategy=PathActor(), feedback_policy=FEEDBACK_POLICIES[0])


def test_first_touch_posts_native_fee_and_preserves_loser_reserve():
    request = cash_spot_request().financial
    orders = request.order_bundle
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=1)
    instrument = replace(orders.instruments[0], taker_fees=(fee,))
    request = FinancialExecutionRequestV1(financial=replace(
        request, order_bundle=replace(orders, instruments=(instrument,))))
    result = endpoint().simulate(financial_request=request, market_inputs=range_inputs("OLHC"),
                                 strategy=PathActor(), feedback_policy=FEEDBACK_POLICIES[1])
    assert fill_facts(result) == [(30, C4, C4, C4+20, 95, 1)]
    assert balances(result) == {(0, 0): (19_904, 0, 0, 0, 0, 0, 0), (0, 1): (1, 1, 0, 0, 0, 0, 0)}
    assert result.nav == 20_104


def test_retained_alias_cannot_rematch_and_keeps_checkpoint_publication_witness():
    policy = FEEDBACK_POLICIES[0]
    prepared = prepare_bar1m_close(cash_spot_request(), range_inputs("OHLC"), feedback_policy=policy)
    component = prepared.request.financial
    orders = component.order_bundle
    liquidity = orders.liquidity_bundle
    alias = replace(liquidity.events[-1], event_id=4, source_sequence=4, sequence=4, previous_sequence=3)
    request = FinancialExecutionRequestV1(financial=replace(component, order_bundle=replace(
        orders, decision_times=tuple(sorted((*orders.decision_times, C2))),
        liquidity_bundle=replace(liquidity, events=(*liquidity.events, alias)))))
    with NativeFinancialStreamSessionV2(request, feedback_policy=policy) as warm:
        sent = False
        while (view := warm.advance_orders()) is not None:
            commands = ()
            if view.received_at == C2 and not sent:
                commands = (place(30, 0, price=95, lots=1).command,
                            place(31, 0, side=-1, price=105, lots=1).command)
                sent = True
            warm.submit_orders(commands)
        result = warm.result()
        assert fill_facts(result) == [(31, C4, C4, C4+20, 105, 1)]
        packet = warm.checkpoint(caller_schema=CALLER, caller_state=b"alias")
    cold, caller = NativeFinancialStreamSessionV2.restore(
        request, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER, feedback_policy=policy)
    with cold:
        assert caller == b"alias"
        restored = cold.result()
        assert fill_facts(restored) == fill_facts(result)
        assert restored.native.modeled_bar_path_fills_v1() == result.native.modeled_bar_path_fills_v1()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_report_capacity_terminal_is_held_through_the_common_path_publication(feedback):
    component = cash_spot_request().financial
    orders = component.order_bundle
    limited = FinancialExecutionRequestV1(financial=replace(component, order_bundle=replace(
        orders, profile=replace(orders.profile, maximum_reports_per_order=1))))
    market = range_inputs("OLHC")
    narrow = range_inputs("OLHC", high="104", low="96")
    traces = []
    for case in (narrow, market):
        prepared = prepare_bar1m_close(limited, case, feedback_policy=feedback)
        actor = PathActor()
        with Bar1MCloseStreamV1(prepared, horizon=C4+19) as warm:
            warm.drain(actor)
            prefix = warm.result()
            assert fill_facts(prefix) == []
            traces.append(actor.trace[:])
            with pytest.raises(ValueError, match="finalization requires the modeled BAR path publication"):
                warm.result(finalize=True)
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
        cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=checkpoint.fingerprint,
                                                 caller_schema=CALLER)
        with cold:
            restored = resume_actor(caller)
            actor = PathActor()
            actor.trace, actor.submitted = restored.trace, restored.submitted
            cold.append(C4+20 if case is market else END, expected_generation=0)
            if case is market:
                with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as exc:
                    cold.drain(actor)
                assert exc.value.quantbt_financial_partial.modeled_bar_path_fills_v1()["rows"] == []
            else:
                cold.drain(actor)
                assert fill_facts(cold.result(finalize=True)) == []
    assert traces[0] == traces[1]


def crossing_budget_request():
    component = cash_spot_request().financial
    orders = component.order_bundle
    return FinancialExecutionRequestV1(financial=replace(component, order_bundle=replace(
        orders, profile=replace(orders.profile, maximum_reports_per_order=2),
        decision_times=(C2-2, C3+19, C4+19))))


def crossing_budget_market(final_low):
    bars = [row("trade", START+C2, START+C3, START+C4, price="100", volume="1"),
            row("trade", START+C3, START+C4, START+C4+1, index=1, price="100", volume="2")]
    bars[0]["payload"].update(high="110", low="90")
    bars[1]["payload"].update(high="110", low=final_low)
    return replace(range_inputs("OHLC"), execution_minutes=bundle("modeled-path", (bars,), assets=ASSETS))


class CrossingBudgetActor:
    def __init__(self, trace=()):
        self.trace = list(trace)

    def on_order_event(self, context):
        at = context.received_at
        self.trace.append((at, context.known_balance_count(0, 0),
                           context.known_balance_count(0, 1), context.known_balance_count(0, 1, 1)))
        if at == C2-2:
            context.submit(place(30, 0, price=95, lots=2).command)
        if context.parent_bar_close("ETH") is not None:
            context.submit(place(31, 0, side=-1, price=105, lots=1).command)

    def checkpoint(self):
        return json.dumps(self.trace).encode()

    @classmethod
    def resume(cls, wire):
        return cls(tuple(line) for line in json.loads(wire))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_same_minute_committed_fill_survives_later_path_terminal(feedback):
    request = crossing_budget_request()
    healthy_actor = CrossingBudgetActor()
    healthy = endpoint().simulate(financial_request=request, market_inputs=crossing_budget_market("96"),
                                   strategy=healthy_actor, feedback_policy=feedback)
    prepared = prepare_bar1m_close(request, crossing_budget_market("90"), feedback_policy=feedback)
    fills = [(30, C3, C3, C3+20, 95, 1), (31, C4, C4, C4+20, 105, 1)]
    terminal_balances = {(0, 0): (19_915, 95, 0, 0, 0, 0, 0), (0, 1): (1, 0, 0, 0, 0, 0, 0)}
    assert fill_facts(healthy) == fills
    assert balances(healthy) == terminal_balances and healthy.nav == 20_110

    actor = CrossingBudgetActor()
    checkpoints = []
    with Bar1MCloseStreamV1(prepared, horizon=C3+20) as warm:
        warm.drain(actor)
        first = warm.result()
        assert fill_facts(first) == fills[:1] and first.nav == 20_105
        assert balances(first) == {(0, 0): (19_810, 95, 0, 0, 0, 0, 0), (0, 1): (1, 1, 0, 0, 0, 0, 0)}
        checkpoints.append(warm.checkpoint(caller_schema=CALLER, caller_state=actor.checkpoint()))
        warm.append(C4+19, expected_generation=0)
        warm.drain(actor)
        prefix = warm.result()
        assert fill_facts(prefix) == fills
        assert balances(prefix) == terminal_balances and prefix.nav == 20_110
        assert actor.trace[-1] == (C4+19, 19_810, 1, 1)
        assert actor.trace == [line for line in healthy_actor.trace if line[0] < C4+20]
        actual = prefix.native.modeled_bar_path_fills_v1()
        touches = actual["rows"]
        assert [(item["source_event_id"], item["segment"], item["distance_ticks"], item["price_ticks"])
                for item in touches] == [(2, 1, 15, 95), (3, 0, 5, 105)]
        operations = prefix.financial_audit_page("account.operations", 0)["rows"]
        assert len(operations) == 7
        report_operations = {item["operation_id"]: item["correlation_id"] for item in operations}
        assert [report_operations[item["operation_id"]] for item in touches] == [30, 31]
        packet = warm.checkpoint(caller_schema=CALLER, caller_state=actor.checkpoint())
        checkpoints.append(packet)

    first_packet, final_packet = checkpoints
    resumed, caller = Bar1MCloseStreamV1.restore(prepared, first_packet, expected_sha256=first_packet.fingerprint,
                                                caller_schema=CALLER)
    with resumed:
        assert resumed.continuation_work()["inherited_nonzero_fills"] == 1
        resumed.append(C4+19, expected_generation=0)
        resumed.drain(CrossingBudgetActor.resume(caller))
        assert fill_facts(resumed.result()) == fills
        assert resumed.result().native.modeled_bar_path_fills_v1() == actual
        assert resumed.continuation_work()["physical_suffix"].original_nonzero_fills == 1

    cold, caller = Bar1MCloseStreamV1.restore(prepared, final_packet, expected_sha256=final_packet.fingerprint,
                                             caller_schema=CALLER)
    with cold:
        recovered = CrossingBudgetActor.resume(caller)
        assert recovered.trace == actor.trace
        assert cold.continuation_work()["inherited_nonzero_fills"] == 2
        cold.append(C4+20, expected_generation=1)
        with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as exc:
            cold.drain(recovered)
        partial = exc.value.quantbt_financial_partial
        assert partial.modeled_bar_path_fills_v1() == actual
        assert partial.order_execution.original_fill_count == 2
        partial_balances = dict(zip(map(tuple, partial.balance_keys.reshape(-1, 2)),
                                    map(tuple, partial.balance_counts.reshape(-1, 7)), strict=True))
        assert partial_balances == terminal_balances
        assert partial.actual_work.original_nonzero_fills == 2
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        assert recovered.trace == actor.trace
