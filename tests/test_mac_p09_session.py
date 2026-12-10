"""MAC preflight and installed single-owner parity on actual financial events."""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import (
    AccountSpec, AlphaPortfolioSpec, AlphaSpec, ComponentRef, ComponentRegistration, ComponentRegistry,
)
from quantbt.alpha_portfolio._binding import FEEDBACK_POLICY, ORDER_CONTRACT, PortfolioMarket, bind_portfolio
from quantbt.alpha_portfolio._session import AccountSession, run_single_alpha
from quantbt.alpha_portfolio.spec import normalize_alpha_portfolio
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.contracts._shared import ContractError
from quantbt.contracts.identity import AccountIdentityV1, IdentityRegistryV1, InstrumentAliasV1, InstrumentIdentityV1

from tests.test_mac_p09_native_reference import (
    CANCEL_ID, CHECKPOINT_AT, ENTRY_RECEIPT_AT, FUNDING_RECEIPT_AT, SingleAlpha, assert_native_reference, request, strategy,
)


DIGEST = sha256(b"synthetic P09 order strategy fixture").hexdigest()
STRATEGY = ComponentRef("fixture.order", "1", DIGEST, {})
CAPITAL = ComponentRef("fixture.fixed-funding", "1", DIGEST, {})


def configuration(factory=strategy, *, native=None):
    account = AccountSpec("main", "rust", ORDER_CONTRACT, "linear", "shared_cross",
                          "USD", "1", "model_proposal", "gross")
    alpha = AlphaSpec("trend", ("A",), STRATEGY, "order", True, "receipt")
    spec = AlphaPortfolioSpec.from_simple(
        account=account, initial_capital=1000, alphas=(alpha,), capital_policy=CAPITAL,
    )
    identity = InstrumentIdentityV1("modeled", "test", "A-USD")
    identities = IdentityRegistryV1(
        (), (identity,), (InstrumentAliasV1("A", identity.key), InstrumentAliasV1("A-ALIAS", identity.key)),
        (AccountIdentityV1("modeled", "test", "main", "physical"),),
    )
    registry = ComponentRegistry((
        ComponentRegistration("strategy", STRATEGY.ref, "1", DIGEST, factory, {}, ("order", True, "receipt")),
        ComponentRegistration("capital", CAPITAL.ref, "1", DIGEST, lambda params: None, {}),
    ))
    return spec, registry, PortfolioMarket(request() if native is None else native, identities, ("A",))


def test_canonical_forms_funding_identity_and_retention():
    simple, registry, market = configuration()
    alternate = AlphaPortfolioSpec.from_json(simple.to_json())
    assert simple.to_json() == alternate.to_json()
    assert normalize_alpha_portfolio(spec=alternate).fingerprint == simple.fingerprint
    assert bind_portfolio(simple, registry, market).manifest == bind_portfolio(alternate, registry, market).manifest
    score = replace(simple, retention="score")
    assert score.economic_fingerprint == simple.economic_fingerprint
    assert score.fingerprint != simple.fingerprint
    assert simple.initial_funds[0].amount == "1000"
    with pytest.raises(ContractError, match="INVALID_CONFIG_CONFLICT"):
        normalize_alpha_portfolio(spec=simple, initial_capital=None)
    with pytest.raises(ContractError, match="one opening funding row"):
        replace(simple, initial_funds=simple.initial_funds * 2)
    with pytest.raises(ContractError, match="OPENING_FUNDS_MISMATCH"):
        bind_portfolio(replace(simple, initial_funds=(replace(simple.initial_funds[0], amount="999"),)), registry, market)
    with pytest.raises(ContractError, match="UNSUPPORTED_RETENTION"):
        bind_portfolio(score, registry, market)


@pytest.mark.parametrize("changed", [True, 0, 2])
def test_spec_requires_exact_supported_schema(changed):
    spec, _, _ = configuration()
    with pytest.raises(ContractError, match="SCHEMA_VERSION"):
        AlphaPortfolioSpec.from_dict({**spec.to_dict(), "schema_version": changed})


@pytest.mark.parametrize("field", ["opening_cash", "initial_capital", "mystery"])
def test_spec_rejects_unknown_economic_fields_and_duplicate_json(field):
    spec, _, _ = configuration()
    values = spec.to_dict()
    values["accounts"][0][field] = 5
    with pytest.raises(ContractError, match=r"accounts\[0\]"):
        AlphaPortfolioSpec.from_dict(values)
    with pytest.raises(ContractError, match="duplicate JSON key"):
        AlphaPortfolioSpec.from_json('{"schema_version":1,"schema_version":1}')


@pytest.mark.parametrize("amount", ["NaN", "inf", "1e10000", .1, True])
def test_spec_refuses_impossible_opening_amount(amount):
    spec, _, _ = configuration()
    with pytest.raises(ContractError, match="INVALID_DECIMAL|FUNDING_QUANTUM"):
        changed = replace(spec.initial_funds[0], amount=amount)
        replace(spec, initial_funds=(changed,))


def test_component_tags_preserve_type_and_resolve_without_execution():
    calls = []
    ref = ComponentRef("trained", "v1", DIGEST, {"a": Decimal("1.00"), "flag": True, "s": "1", "n": 1})
    entry = ComponentRegistration("strategy", "trained", "v1", DIGEST, lambda params: calls.append(params),
                                  {"a": Decimal, "flag": bool, "s": str, "n": int})
    registry = ComponentRegistry((entry,))
    roundtrip = ComponentRef.from_dict(ref.to_dict())
    resolved = registry.resolve(roundtrip, "strategy")
    assert calls == []
    assert resolved.params == {"a": Decimal("1"), "flag": True, "s": "1", "n": 1}
    resolved.instantiate()
    assert len(calls) == 1 and type(calls[0]["flag"]) is bool and type(calls[0]["n"]) is int
    for bad in ({"n": 2**53}, {"$execute": "module.Factory"}, {"complex": float("nan")}):
        with pytest.raises(ContractError):
            replace(ref, params=bad)
    with pytest.raises(ContractError, match="COMPONENT_DIGEST_MISMATCH"):
        registry.resolve(replace(ref, code_sha256="0" * 64), "strategy")
    with pytest.raises(ContractError, match="UNREGISTERED_COMPONENT"):
        registry.resolve(ref, "capital")
    with pytest.raises(ContractError, match="UNREGISTERED_COMPONENT"):
        registry.resolve(replace(ref, ref="module.Factory"), "strategy")


def test_preflight_owner_and_clock_failures_before_factory(monkeypatch):
    def must_not_start(params):
        pytest.fail("preflight called the factory")

    spec, registry, market = configuration(must_not_start)
    first = spec.alphas[0]
    with pytest.raises(ContractError, match="DUPLICATE_OWNER"):
        replace(spec, alphas=(replace(first, id=spec.portfolio_id),))
    with pytest.raises(ContractError, match="ALPHA_INSTRUMENT_OWNERSHIP"):
        bind_portfolio(replace(spec, alphas=(first, replace(first, id="hedge", instruments=("A-ALIAS",)))), registry, market)
    with pytest.raises(ContractError, match="UNKNOWN_ACCOUNT"):
        replace(spec, alphas=(replace(first, account_id="unknown"),))
    with pytest.raises(ContractError, match="UNSUPPORTED_INTENT_OR_CLOCK"):
        bind_portfolio(replace(spec, alphas=(replace(first, intent_kind="target"),)), registry, market)
    with pytest.raises(ContractError, match="UNSUPPORTED_EXECUTION_PROFILE"):
        bind_portfolio(replace(spec, accounts=(replace(spec.accounts[0], contract="next_close"),)), registry, market)
    with pytest.raises(ContractError, match="UNSUPPORTED_BACKEND"):
        bind_portfolio(replace(spec, accounts=(replace(spec.accounts[0], backend="python"),)), registry, market)
    auto = bind_portfolio(replace(spec, accounts=(replace(spec.accounts[0], backend="auto"),)), registry, market)
    assert auto.manifest.resolved_backend == "rust"
    assert auto.manifest.backend_reason != "explicit"
    from quantbt.alpha_portfolio import _binding

    def missing(request):
        raise RuntimeError("native wheel is missing")

    monkeypatch.setattr(_binding, "native_financial_module", missing)
    with pytest.raises(RuntimeError, match="wheel is missing"):
        bind_portfolio(spec, registry, market)


def test_preflight_refuses_missing_opening_marks_and_changed_plan():
    spec, registry, market = configuration()
    bound = bind_portfolio(spec, registry, market)
    absent = replace(market.request, financial=replace(market.request.financial, marks=(None,)))
    with pytest.raises(ContractError, match="MISSING_OPENING_MARK"):
        bind_portfolio(spec, registry, replace(market, request=absent))
    different = replace(bound, market=replace(market, request=request(exit_price=109)))
    with pytest.raises(ContractError, match="PORTFOLIO_PLAN_DRIFT"):
        AccountSession(different)
    for value in ((), {"observed_fills": [3]}, object()):
        with pytest.raises(ContractError, match="ComponentRef"):
            replace(spec.alphas[0], strategy=value)


def standalone(native, actor):
    return QuantBTEndpoint.event_driven(
        input_mode="strategy", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    ).simulate(financial_request=native, strategy=actor, feedback_policy=FEEDBACK_POLICY)


def assert_same_native(left, right):
    assert left.nav == right.nav
    for section in ("account.operations", "account.fees", "account.position_postings", "account.terminal_balances",
                    "account.terminal_positions", "carry.entitlements", "carry.funding_payments"):
        assert left.financial_audit_page(section, 0)["rows"] == right.financial_audit_page(section, 0)["rows"]
    for field in ("report_ids", "report_codes", "report_times", "report_quantities", "report_fee_counts"):
        np.testing.assert_array_equal(getattr(left.native.order_execution, field), getattr(right.native.order_execution, field))
    assert left.native.risk_summary() == right.native.risk_summary()


def test_single_alpha_matches_actual_standalone_per_receipt_and_recreates_state():
    actors = []

    def factory(params):
        actor = strategy(params)
        actors.append(actor)
        return actor

    spec, registry, market = configuration(factory)
    bound = bind_portfolio(spec, registry, market)
    assert actors == []
    public_actor = strategy()
    public_result = standalone(market.request, public_actor)
    for _ in range(2):
        adapted = run_single_alpha(bound)
        assert_native_reference(adapted, actors[-1])
        assert actors[-1].commands == public_actor.commands
        assert actors[-1].views == public_actor.views
        assert_same_native(adapted, public_result)
    assert len(actors) == 2 and actors[0] is not actors[1]


def _step(session, frontier, actor):
    context = FinancialOrderContext(frontier.observations, session.maximum_commands)
    actor.on_order_event(context)
    session.submit((("trend", context._finished_commands(None)),), expected=frontier)


def test_checkpoint_restores_pending_frontier_ownership_and_exact_native_ledger():
    spec, registry, market = configuration()
    bound = bind_portfolio(spec, registry, market)
    actor = strategy()
    with AccountSession(bound) as session:
        first = session.advance()
        _step(session, first, actor)
        while (frontier := session.advance()).received_at != CHECKPOINT_AT:
            _step(session, frontier, actor)
        with pytest.raises(ContractError, match="STALE_DECISION"):
            session.submit((), expected=first)
        state = {k: v for k, v in vars(actor).items() if type(v) is bool}
        checkpoint = session.checkpoint(json.dumps(state).encode("ascii"))
    prefix_views = actor.views[:]
    prefix_commands = actor.commands[:]
    resumed_actor = strategy()
    restored, payload = AccountSession.restore(bound, checkpoint)
    with restored:
        vars(resumed_actor).update(json.loads(payload))
        assert restored.pending.received_at == CHECKPOINT_AT
        _step(restored, restored.pending, resumed_actor)
        while (frontier := restored.advance()) is not None:
            _step(restored, frontier, resumed_actor)
        actual = restored.finish()
    resumed_actor.views[:0] = prefix_views
    resumed_actor.commands[:0] = prefix_commands
    uninterrupted = run_single_alpha(bound)
    assert_native_reference(actual, resumed_actor)
    assert_same_native(actual, uninterrupted)
    with pytest.raises(ContractError, match="CHECKPOINT_BINDING"):
        AccountSession.restore(bound, replace(checkpoint, run_sha256="f" * 64))


def test_future_executable_quote_change_cannot_change_received_prefix():
    seen = []

    def factory(params):
        seen.append(strategy(params))
        return seen[-1]

    spec, registry, market = configuration(factory)
    root = bind_portfolio(spec, registry, market)
    changed = bind_portfolio(spec, registry, replace(market, request=request(exit_price=109)))
    reference = run_single_alpha(root)
    missed = run_single_alpha(changed)
    assert root.manifest.prepared_inputs_sha256 != changed.manifest.prepared_inputs_sha256
    assert [v for v in seen[0].views if v[0] <= FUNDING_RECEIPT_AT] == [
        v for v in seen[1].views if v[0] <= FUNDING_RECEIPT_AT
    ]
    assert seen[0].commands == seen[1].commands
    assert (reference.native.order_execution.original_fill_count, missed.native.order_execution.original_fill_count) == (2, 1)
    assert reference.nav == 1023. and missed.nav == 995.


def test_callback_failure_discards_staged_cancel_without_rewinding_actual_fill():
    class FailingStrategy(SingleAlpha):
        def on_order_event(self, context):
            super().on_order_event(context)
            if context.received_at == ENTRY_RECEIPT_AT:
                assert self.commands[-1][1].command_id == CANCEL_ID
                raise RuntimeError("test callback failed after cancel intent")

    spec, registry, market = configuration(lambda params: FailingStrategy())
    with pytest.raises(RuntimeError, match="test callback failed") as stopped:
        run_single_alpha(bind_portfolio(spec, registry, market))
    partial = stopped.value.quantbt_financial_partial
    assert partial.order_execution.original_fill_count == 1
    assert partial.position_lots.tolist() == [3]
    assert 7 not in partial.order_execution.report_codes.reshape(-1, 2)[:, 0]
