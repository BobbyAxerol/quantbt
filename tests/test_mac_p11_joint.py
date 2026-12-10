"""Actual two-alpha matching and attribution through the shared MAC facade."""

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import AccountSpec, AlphaPortfolioSpec, AlphaSpec, ComponentRef
from quantbt.alpha_portfolio import ComponentRegistration, ComponentRegistry
from quantbt.alpha_portfolio._allocation import StaticAllocation
from quantbt.alpha_portfolio._binding import ORDER_CONTRACT, PortfolioMarket
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.contracts._shared import ContractError
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionOpportunity
from tests.test_mac_p09_native_reference import COMMITTED_RISK, PAYMENT_ID, _limit, request


HOUR = 3_600_000_000_000
A_OPEN, A_REVIEW = 4 * HOUR, 8 * HOUR
B_OPEN, B_CLOSE = HOUR, 5 * HOUR
HORIZON = A_REVIEW + 10
MARK_AGE = 10 * HOUR
A_ENTRY, B_ENTRY, B_EXIT = (1 << 53) + 1, (1 << 53) + 3, (1 << 53) + 5
DIGEST = sha256(b"MAC P11 two-owner causal matching fixture").hexdigest()
CAPITAL = ComponentRef("fixture.p11.capital", "1", DIGEST, {})
CLOCKS = (("a", (A_OPEN, A_REVIEW)), ("b", (B_OPEN, B_CLOSE)))


def _opportunity(event_id, *, at, symbol, side, price, lots):
    return OrderExecutionOpportunity(
        event_id=event_id,
        source_id=100 + event_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
        liquidity_id=event_id,
        symbol=symbol,
        side=side,
        price_ticks=price,
        lots=lots,
        role="taker",
        maximum_age_ns=0,
    )


def _qualified_request(replay):
    financial = replace(
        replay, observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(), capture_events=True),
    )
    envelope = FinancialExecutionRequestV1(financial=financial)
    caps = tuple(sorted({*envelope.handshake.required_capabilities, COMMITTED_RISK}))
    return replace(envelope, handshake=replace(envelope.handshake, required_capabilities=caps))


def joint_request(exit_price=90):
    base = request()
    replay = base.financial
    marks = (replace(replay.marks[0], maximum_age_ns=MARK_AGE),) * 2
    fx = (replace(replay.fx[0], maximum_age_ns=MARK_AGE),)
    orders = replay.order_bundle
    opening_risk = orders.initial_risk
    risk = replace(
        opening_risk,
        frame=replace(opening_risk.frame, marks=marks, fx=fx),
        profiles=(replace(opening_risk.profiles[0], maximum_age_ns=MARK_AGE),),
    )
    instrument = replace(orders.instruments[0], upper_price_ticks=120, maker_fees=(), taker_fees=())
    orders = replace(
        orders,
        instruments=(instrument, replace(instrument, symbol=1, instrument=1)),
        opportunities=(
            _opportunity(1, at=B_OPEN + 5, symbol=1, side=-1, price=100, lots=1),
            _opportunity(2, at=A_OPEN + 5, symbol=0, side=1, price=100, lots=2),
            # This price expires before the cover can arrive at B_CLOSE + 2.
            _opportunity(3, at=B_CLOSE + 1, symbol=1, side=1, price=80, lots=1),
            _opportunity(4, at=B_CLOSE + 5, symbol=1, side=1, price=exit_price, lots=1),
        ),
        decision_times=(B_OPEN, A_OPEN, B_CLOSE, A_REVIEW),
        initial_risk=risk,
    )
    marked_at = A_OPEN + 10
    carry = CarryBundle((
        CarryEvent(401, "mark", (0, MARK_AGE), marked_at, marked_at, 501, 0, reference="110"),
        CarryEvent(402, "mark", (1, MARK_AGE), marked_at, marked_at, 502, 0, reference="90"),
    ))
    changed = replace(
        replay,
        as_of=HORIZON,
        instruments=replay.instruments * 2,
        marks=marks,
        fx=fx,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=HORIZON)),
        order_bundle=orders,
        carry_bundle=carry,
    )
    return _qualified_request(changed)


class ClockedAlpha:
    def __init__(self, symbol, schedule):
        self.symbol = symbol
        self.schedule = schedule
        self.submitted = []
        self.views = []
        self.latest_observation = None

    def on_order_event(self, context):
        at = context.received_at
        observed = context.observations
        self.latest_observation = observed
        lots = context.known_position_count(0, self.symbol)
        received = tuple(
            (int(ids[1]), int(codes[0]))
            for ids, codes in zip(
                observed.received_report_ids.reshape(-1, 6),
                observed.received_report_codes.reshape(-1, 2),
                strict=True,
            )
        )
        self.views.append((at, lots, received))
        command = self.schedule.get(at)
        if command is not None and at not in [when for when, _ in self.submitted]:
            if command.reduce_only:
                assert lots == -1
            self.submitted.append((at, command.order_id))
            context.submit(command)


def _inputs(native, clocks, create_a, create_b, capital_factory):
    account = AccountSpec(
        "main", "rust", ORDER_CONTRACT, "linear", "shared_cross", "USD", "1", "model_proposal", "gross",
    )
    refs = tuple(ComponentRef(f"fixture.p11.{alpha}", "1", DIGEST, {}) for alpha in ("a", "b"))
    alphas = tuple(
        AlphaSpec(alpha, (symbol,), ref, "order", True, "receipt")
        for alpha, symbol, ref in zip(("a", "b"), ("A", "B"), refs, strict=True)
    )
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1000, alphas=alphas, capital_policy=CAPITAL,
    )
    registry = ComponentRegistry((
        ComponentRegistration("strategy", refs[0].ref, "1", DIGEST, create_a, {}, ("order", True, "receipt")),
        ComponentRegistration("strategy", refs[1].ref, "1", DIGEST, create_b, {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, capital_factory, {}),
    ))
    instruments = (
        InstrumentIdentityV1("modeled", "test", "A-USD"),
        InstrumentIdentityV1("modeled", "test", "B-USD"),
    )
    identities = IdentityRegistryV1(
        (), instruments,
        tuple(InstrumentAliasV1(symbol, item.key) for symbol, item in zip(("A", "B"), instruments, strict=True)),
        (AccountIdentityV1("modeled", "test", "main", "physical"),),
    )
    market = PortfolioMarket(native, identities, ("A", "B"), decision_times_by_alpha=clocks)
    return spec, registry, market


def configuration(exit_price=90):
    actors = {}

    def create_a(params):
        assert not params and "a" not in actors
        actors["a"] = ClockedAlpha(0, {A_OPEN: _limit(A_ENTRY, side=1, lots=2, price=100)})
        return actors["a"]

    def create_b(params):
        assert not params and "b" not in actors
        actors["b"] = ClockedAlpha(1, {
            B_OPEN: replace(_limit(B_ENTRY, side=-1, lots=1, price=100), symbol=1),
            B_CLOSE: replace(_limit(B_EXIT, side=1, lots=1, price=90, reduce_only=True), symbol=1),
        })
        return actors["b"]

    def fixed_allocation(params):
        assert not params
        return StaticAllocation({"a": "0.4", "b": "0.3"})

    spec, registry, market = _inputs(joint_request(exit_price), CLOCKS, create_a, create_b, fixed_allocation)
    return spec, registry, market, actors


def _native_fills(result):
    return [
        (row["correlation_id"], row["account"], row["instrument"], row["economic_at"], row["lots"], row["price"])
        for row in result.native_result.financial_audit_page("account.operations", 0)["rows"]
        if row["kind"] == "PositionFill" and row["parent_row"] is None
    ]


def _run(exit_price=90, *, roundtrip=False):
    spec, registry, market, actors = configuration(exit_price)
    if roundtrip:
        spec = AlphaPortfolioSpec.from_json(spec.to_json())
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    manifest = endpoint.validate()
    assert not actors
    result = endpoint.backtest()
    assert result.manifest == manifest
    return result, actors


def _assert_economics(result, exit_price):
    realized = 100 - exit_price
    assert _native_fills(result) == [
        (B_ENTRY, 0, 1, B_OPEN + 5, -1, "100"),
        (A_ENTRY, 0, 0, A_OPEN + 5, 2, "100"),
        (B_EXIT, 0, 1, B_CLOSE + 5, 1, str(exit_price)),
    ]
    rows = result.native_result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["account"], row["currency"], row["available"], row["reserved"]) for row in rows] == [
        (0, 0, 1000 + realized, 0),
    ]
    a = result.alpha("a")
    b = result.alpha("b")
    assert (a.net_lots.get(0, 0), a.realized_count, a.fee_count, a.funding_count, a.unrealized) == (2, 0, 0, 0, 20)
    assert (b.net_lots.get(1, 0), b.realized_count, b.fee_count, b.funding_count, b.unrealized) == (0, realized, 0, 0, 0)
    assert set(a.net_lots) <= {0}
    assert set(b.net_lots) <= {1}
    assert (a.order_ids, b.order_ids) == ((A_ENTRY,), (B_ENTRY, B_EXIT))
    assert result.signed_attribution_residual == 0
    assert (a.funded_claim_count, b.funded_claim_count, result.capital.treasury) == (400, 300, 300)
    assert result.native_result.nav == a.funded_claim_count + b.funded_claim_count + result.capital.treasury + 20 + realized
    assert result.alpha_returns["a"].status == result.alpha_returns["b"].status == "VALID"
    assert result.alpha_returns["a"].total_return == pytest.approx(20 / 400)
    assert result.alpha_returns["b"].total_return == pytest.approx(realized / 300)


def test_joint_two_alpha_clocks_use_one_wallet_and_attributed_native_fills(tmp_path):
    result, actors = _run()
    _assert_economics(result, 90)
    assert actors["a"].submitted == [(A_OPEN, A_ENTRY)]
    assert actors["b"].submitted == [(B_OPEN, B_ENTRY), (B_CLOSE, B_EXIT)]
    for key, order_ids in (("a", {A_ENTRY}), ("b", {B_ENTRY, B_EXIT})):
        delivered = {order_id for _, _, reports in actors[key].views for order_id, kind in reports if kind == 3}
        all_received = {order_id for _, _, reports in actors[key].views for order_id, _ in reports}
        assert delivered == all_received == order_ids
        observation = actors[key].latest_observation
        with pytest.raises(ContractError, match="POSITION_OWNERSHIP"):
            observation.known_position_count(0, 1 - actors[key].symbol)
        with pytest.raises(ContractError, match="SHARED_BALANCE_UNAVAILABLE"):
            observation.known_balance_count(0, 0)
        with pytest.raises(ValueError):
            observation.received_report_ids.flags.writeable = True
    assert any(at == A_REVIEW and lots == 2 for at, lots, _ in actors["a"].views)
    path = tmp_path / "attribution.json"
    result.export_attribution(path)
    exported = json.loads(path.read_text(encoding="utf-8"))
    assert {row["alpha"]: row["order_ids"] for row in exported["alphas"]} == {
        "a": [str(A_ENTRY)], "b": [str(B_ENTRY), str(B_EXIT)],
    }


def test_joint_later_quote_changes_cover_not_past_observations_or_fills():
    earlier, earlier_actors = _run()
    replay, replay_actors = _run(roundtrip=True)
    assert earlier.manifest == replay.manifest
    assert _native_fills(earlier) == _native_fills(replay)
    assert {key: actor.views for key, actor in earlier_actors.items()} == {
        key: actor.views for key, actor in replay_actors.items()
    }
    shifted, shifted_actors = _run(exit_price=89)
    assert earlier.manifest.run_sha256 != shifted.manifest.run_sha256
    _assert_economics(shifted, 89)
    assert _native_fills(earlier)[:2] == _native_fills(shifted)[:2]
    for key in earlier_actors:
        prefix = [view for view in earlier_actors[key].views if view[0] < B_CLOSE + 5]
        assert prefix == [view for view in shifted_actors[key].views if view[0] < B_CLOSE + 5]
        assert earlier_actors[key].submitted == shifted_actors[key].submitted


A_CANCEL, A_EXIT, B_DENIED = (1 << 53) + 7, (1 << 53) + 9, (1 << 53) + 11
DYNAMIC_CLOCKS = (("a", (2, 25)), ("b", (9, 17)))


def dynamic_request():
    replay = request(horizon=34).financial
    orders = replay.order_bundle
    initial_risk = orders.initial_risk
    marks = replay.marks * 2
    risk = replace(initial_risk, frame=replace(initial_risk.frame, marks=marks))
    instrument = replace(orders.instruments[0], upper_price_ticks=100)
    orders = replace(
        orders,
        instruments=(instrument, replace(instrument, symbol=1, instrument=1)),
        opportunities=(
            _opportunity(10, at=7, symbol=0, side=1, price=100, lots=4),
            _opportunity(11, at=12, symbol=1, side=1, price=90, lots=1),
            _opportunity(12, at=16, symbol=1, side=1, price=95, lots=1),
            _opportunity(13, at=20, symbol=1, side=1, price=100, lots=1),
            _opportunity(14, at=29, symbol=0, side=-1, price=100, lots=4),
        ),
        decision_times=(2, 9, 13, 17, 25),
        initial_risk=risk,
    )
    fixing, payment = replay.carry_bundle.events
    return _qualified_request(replace(
        replay,
        instruments=replay.instruments * 2,
        marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=replay.as_of)),
        order_bundle=orders,
        carry_bundle=CarryBundle((replace(fixing, payload=(0, 0, 4)), payment)),
    ))


class FundingAlpha:
    """Retain submitted intent IDs and the received funding prefix on cold restore."""

    def __init__(self, symbol):
        self.symbol = symbol
        self.submitted = []
        self.funding = set()

    def on_order_event(self, context):
        at = context.received_at
        view = context.observations
        self.funding.update(
            (int(ids[1]), *map(int, times))
            for ids, times in zip(
                view.received_account_report_ids.reshape(-1, 2),
                view.received_account_report_times.reshape(-1, 3),
                strict=True,
            )
        )
        command = None
        if self.symbol == 0:
            lots = context.known_position_count(0, 0)
            if at == 2:
                command = _limit(A_ENTRY, side=1, lots=5, price=100)
            elif at == 10 and lots == 4:
                command = OrderExecutionCommand(command_id=A_CANCEL, order_id=A_ENTRY, action="cancel")
            elif at == 25 and lots == 4:
                command = _limit(A_EXIT, side=-1, lots=lots, price=100, reduce_only=True)
        elif at in (9, 17):
            order_id = B_DENIED if at == 9 else B_ENTRY
            command = replace(_limit(order_id, side=1, lots=1, price=100), symbol=1)
        if command is not None and command.command_id not in self.submitted:
            self.submitted.append(command.command_id)
            context.submit(command)

    def snapshot_state(self):
        return json.dumps((self.submitted, sorted(self.funding)), separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        submitted, funding = json.loads(packet)
        self.submitted = list(submitted)
        self.funding = {tuple(row) for row in funding}


class RecallPolicy:
    def __init__(self):
        self.issued = []
        self.pre_release = None

    def on_capital_frontier(self, context):
        at = context.received_at
        intent = None
        if at == 2:
            intent = CapitalIntent("open-a", "grant", "a", 110)
        elif at == 9:
            intent = CapitalIntent("lock-a", "lock", "a")
        elif at == 13:
            self.pre_release = (
                context.capital.claims["a"], context.capital.claims["b"],
                context.capital.holds[("a", A_ENTRY)], context.resources.pending_owner,
            )
            intent = CapitalIntent("recall-pending", "reallocate", "a", 31, allow_partial=True, target_alpha="b")
        elif at == 15 and ("a", A_ENTRY) not in context.capital.holds:
            intent = CapitalIntent("recall-delivered", "reallocate", "a", 31, allow_partial=True, target_alpha="b")
        if intent is None or intent.action_key in self.issued:
            return None
        self.issued.append(intent.action_key)
        return (intent,)

    def snapshot_state(self):
        return json.dumps((self.issued, self.pre_release), separators=(",", ":")).encode("ascii")

    def restore_state(self, packet):
        self.issued, pre_release = json.loads(packet)
        self.pre_release = None if pre_release is None else (*pre_release[:3], tuple(pre_release[3]))


def _dynamic_endpoint():
    actors = {"a": [], "b": []}
    policies = []

    def create_a(params):
        actor = FundingAlpha(0)
        actors["a"].append(actor)
        return actor

    def create_b(params):
        actor = FundingAlpha(1)
        actors["b"].append(actor)
        return actor

    def create_policy(params):
        policy = RecallPolicy()
        policies.append(policy)
        return policy

    spec, registry, market = _inputs(dynamic_request(), DYNAMIC_CLOCKS, create_a, create_b, create_policy)
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec), actors, policies


def _assert_dynamic(result, actors, policies):
    assert _native_fills(result) == [
        (A_ENTRY, 0, 0, 7, 4, "100"),
        (B_ENTRY, 0, 1, 20, 1, "100"),
        (A_EXIT, 0, 0, 29, -4, "100"),
    ]
    assert policies[-1].pre_release == (110, 0, 22, ("a",))
    decisions = {row.action_key: row for row in result.capital_decisions}
    waiting = decisions["recall-pending"]
    succeeded = decisions["recall-delivered"]
    denied = decisions[f"native-order-{B_DENIED}-{B_DENIED}"]
    assert (waiting.status, waiting.accepted_count, waiting.reason) == ("WAIT", 0, "PENDING_OWNER_RECEIPT")
    assert (succeeded.status, succeeded.accepted_count, succeeded.reason) == ("PARTIAL", 30, "RESOURCE_LIMIT")
    assert denied.status == "REJECTED" and denied.accepted_count == 0
    assert result.capital.claims == {"a": 80, "b": 30}
    assert result.capital.treasury == 890
    assert result.capital.locks == {"a"} and not result.capital.holds
    assert result.native_result.nav == 990 and result.signed_attribution_residual == 0
    assert result.alpha("a").fee_count == 4
    assert result.alpha("a").funding_count == -4
    assert result.alpha("b").fee_count == 2
    assert result.alpha("b").funding_count == 0
    assert result.alpha_returns["a"].status == result.alpha_returns["b"].status == "VALID"
    assert result.alpha_returns["a"].total_return == pytest.approx((104 / 110) * (72 / 74) - 1)
    assert result.alpha_returns["b"].total_return == pytest.approx(-2 / 30)
    assert [row.received_at for row in result.claim_boundaries] == [2, 15]
    assert actors["a"][-1].submitted == [A_ENTRY, A_CANCEL, A_EXIT]
    assert actors["b"][-1].submitted == [B_DENIED, B_ENTRY]
    assert actors["a"][-1].funding == {(PAYMENT_ID, 11, 11, 16)}
    assert not actors["b"][-1].funding
    assert result.native_result.financial_audit_page("carry.funding_payments", 0)["rows"] == [
        {"payment_id": PAYMENT_ID, "entitlement": 401, "amount": -4, "revision": 0},
    ]
    output = result.native_result.native.order_execution
    report_kinds = dict(dict(output.enum_schema)["report_kind"])
    canceled = [
        tuple(map(int, clocks))
        for ids, codes, clocks in zip(
            output.report_ids.reshape(-1, 6), output.report_codes.reshape(-1, 2),
            output.report_times.reshape(-1, 3), strict=True,
        )
        if int(ids[1]) == A_ENTRY and report_kinds[int(codes[0])] == "Canceled"
    ]
    assert canceled == [(12, 12, 15)]


def test_joint_partial_cancel_funding_wait_and_reallocation_survive_cold_restore():
    endpoint, actors, policies = _dynamic_endpoint()
    expected = endpoint.backtest()
    _assert_dynamic(expected, actors, policies)

    endpoint, actors, policies = _dynamic_endpoint()
    runner = endpoint.begin()
    try:
        while (frontier := runner.advance()) is not None and frontier.received_at < 13:
            pass
        assert frontier is not None and frontier.received_at == 13
        assert policies[-1].pre_release == (110, 0, 22, ("a",))
        checkpoint = runner.checkpoint()
    finally:
        runner.close()

    restored = endpoint.begin(checkpoint=checkpoint)
    try:
        while restored.advance() is not None:
            pass
        actual = restored.finish()
    finally:
        restored.close()
    _assert_dynamic(actual, actors, policies)
    assert len(actors["a"]) == len(actors["b"]) == len(policies) == 2
    assert actual.manifest == expected.manifest
    assert actual.capital_decisions == expected.capital_decisions
    assert actual.claim_boundaries == expected.claim_boundaries
    assert actual.alpha_returns == expected.alpha_returns
    for section in ("account.operations", "account.fees", "account.position_postings", "account.terminal_balances"):
        actual_page = actual.native_result.financial_audit_page(section, 0)
        expected_page = expected.native_result.financial_audit_page(section, 0)
        assert {key: value for key, value in actual_page.items() if key != "account_owner"} == {
            key: value for key, value in expected_page.items() if key != "account_owner"
        }



def test_joint_preflight_refuses_conflicting_instruments_and_clocks_before_opening_account(monkeypatch):
    from quantbt.alpha_portfolio import _runner

    def unexpected_owner(*args, **kwargs):
        pytest.fail("invalid configuration opened the native account")

    monkeypatch.setattr(_runner, "CapitalSession", unexpected_owner)
    spec, registry, market, actors = configuration()
    first, second = spec.alphas
    with pytest.raises(ContractError, match="OVERLAPPING_OWNER_UNIVERSE"):
        replace(spec, alphas=(first, replace(second, instruments=first.instruments)))
    a_instrument = next(alias.instrument_id for alias in market.identities.aliases if alias.alias == "A")
    alias = InstrumentAliasV1("A-ALT", a_instrument)
    alias_market = replace(
        market, identities=replace(market.identities, aliases=(*market.identities.aliases, alias)),
    )
    cases = (
        (replace(spec, alphas=(first,)), market, "INSTRUMENT_BINDING|JOINT_ALPHA_REQUIRED"),
        (replace(spec, alphas=(first, replace(second, instruments=("A-ALT",)))),
         alias_market, "ALPHA_INSTRUMENT_OWNERSHIP"),
        (spec, replace(market, decision_times_by_alpha=(CLOCKS[0], CLOCKS[0])), "ALPHA_CLOCKS"),
        (spec, replace(market, decision_times_by_alpha=(CLOCKS[0], ("b", (B_OPEN + 1,)))), "ALPHA_CLOCKS"),
        (spec, replace(market, decision_times_by_alpha=(CLOCKS[0], ("b", (B_OPEN, B_OPEN)))), "ALPHA_CLOCKS"),
    )
    for candidate_spec, candidate_market, error in cases:
        endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=candidate_market, spec=candidate_spec)
        with pytest.raises(ContractError, match=error):
            endpoint.begin()
    assert not actors


def test_joint_missing_flow_marks_leave_owner_returns_unavailable():
    spec, registry, market, _ = configuration()
    request = market.request.financial
    financial = replace(request, observation_plan=replace(request.observation_plan, capture_events=False))
    reduced_market = replace(market, request=replace(market.request, financial=financial))
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=reduced_market, spec=spec)
    result = endpoint.backtest()
    assert result.nav == 1030
    assert result.account(0) is result.native_result
    assert result.alpha("a").unrealized == 20
    assert result.alpha_returns["a"].status == "FLOW_BOUNDARY_UNAVAILABLE"
    assert result.alpha_returns["a"].total_return is None
    with pytest.raises(ContractError, match="UNKNOWN_ALPHA"):
        result.alpha("missing")
    with pytest.raises(ContractError, match="UNKNOWN_ACCOUNT"):
        result.account(1)


def test_joint_refuses_factories_sharing_mutable_strategy_before_account_open(monkeypatch):
    from quantbt.alpha_portfolio import _runner

    def unexpected_owner(*args, **kwargs):
        pytest.fail("shared strategy state opened the native account")

    monkeypatch.setattr(_runner, "CapitalSession", unexpected_owner)
    state = ClockedAlpha(0, {})

    def shared_factory(params):
        return state

    spec, registry, market = _inputs(
        joint_request(), CLOCKS, shared_factory, shared_factory,
        lambda params: StaticAllocation({"a": "0.4", "b": "0.3"}),
    )
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    endpoint.validate()
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE"):
        endpoint.begin()


@pytest.mark.parametrize("foreign_action", ("reduce_only", "cancel"))
def test_joint_native_ingress_refuses_orders_on_another_alphas_position_or_working_order(foreign_action):
    class MisroutedAlpha:
        def on_order_event(self, context):
            if context.received_at != A_OPEN:
                return
            if foreign_action == "cancel":
                context.submit(OrderExecutionCommand(command_id=A_CANCEL, order_id=B_ENTRY, action="cancel"))
            else:
                context.submit(replace(_limit(A_ENTRY, side=1, lots=1, price=100, reduce_only=True), symbol=1))

    def create_b(params):
        return ClockedAlpha(1, {
            B_OPEN: replace(_limit(B_ENTRY, side=-1, lots=2, price=100), symbol=1),
        })

    spec, registry, market = _inputs(
        joint_request(), CLOCKS, lambda params: MisroutedAlpha(), create_b,
        lambda params: StaticAllocation({"a": "0.4", "b": "0.3"}),
    )
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    with pytest.raises(ContractError, match="ORDER_OWNERSHIP"):
        endpoint.backtest()
