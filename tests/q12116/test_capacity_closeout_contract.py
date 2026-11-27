"""Pure policy/frontier refusals before any financial owner is constructed."""
from dataclasses import replace
from types import SimpleNamespace
import pickle
import pytest

from quantbt import LiquidationCloseoutV1, LiquidationCloseoutV2
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.close_ingress import CloseIngressOHLCV1
from quantbt.core.liquidation_closeout import require_closeout_support, require_endpoint_closeout_support
from quantbt.backends.native_capacity_closeout_rust import require_support


def profile(kind=ChronologicalOHLCV1, capacity=True):
    return kind(opening_ns=(0, 10), path='OHLC',
                fill_capacity=CandleFillCapacityV1(((0.,), (1.,))) if capacity else None)


@pytest.mark.parametrize('kind', [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize('backend', ['python', 'rust'])
def test_explicit_capacity_policy_admits_only_the_declared_chronological_model(kind, backend):
    require_closeout_support(LiquidationCloseoutV2(), chronology=profile(kind), native_backend=backend)
    with pytest.raises(NotImplementedError, match='shared capacity'):
        require_closeout_support(LiquidationCloseoutV2(), chronology=profile(kind, False), native_backend=backend)
    with pytest.raises(NotImplementedError, match='continuing obligation'):
        require_closeout_support(LiquidationCloseoutV1(), chronology=profile(kind), native_backend=backend)
    require_closeout_support(LiquidationCloseoutV1(), chronology=profile(kind, False), native_backend=backend)


@pytest.mark.parametrize('value', [-.01, 1., float('nan'), float('inf'), True, '0.01'])
def test_invalid_liquidation_cost_cannot_reach_an_account(value):
    with pytest.raises(ValueError):
        LiquidationCloseoutV2(additional_fee_rate=value)


@pytest.mark.parametrize('field,value', [
    ('after_liquidation', 'resume_when_price_recovers'),
    ('insolvency', 'erase_debt_while_inventory_remains'),
    ('horizon', 'force_flat_without_capacity'),
])
def test_undeclared_inventory_or_debt_discharge_contract_is_rejected(field, value):
    with pytest.raises(ValueError):
        replace(LiquidationCloseoutV2(), **{field: value})


@pytest.mark.parametrize('mode', ['native_event_strategy', 'portfolio', 'simulate', 'legacy'])
def test_unqualified_frontier_routes_refuse_before_financial_work(mode):
    with pytest.raises(NotImplementedError, match='frontier qualification'):
        require_endpoint_closeout_support(LiquidationCloseoutV2(), mode=mode,
            backend='native_event', native_backend='python', chronology=profile())


def test_policy_transport_retains_once_only_flat_boundary_and_pending_authority():
    policy = LiquidationCloseoutV2(additional_fee_rate=.01)
    restored = pickle.loads(pickle.dumps(policy))
    assert restored == policy and restored.identity == policy.identity
    facts = restored.to_metadata()
    assert facts['schema'] == 'quantbt.liquidation-closeout.v2'
    assert facts['writeoff'] == 'once_after_actual_flat_inventory'
    assert facts['horizon'] == 'retain_unfilled_inventory_and_obligations_v2'
    assert 'shared_remaining' in facts['capacity']
    assert facts['market_model'] == LiquidationCloseoutV1().to_metadata()['market_model']


@pytest.mark.parametrize('native', [SimpleNamespace(), SimpleNamespace(
    event_capacity_closeout_descriptor_v2=lambda: {'contract': 'liquidation_closeout_v1'})])
def test_older_or_ambiguous_native_artifact_never_starts_a_v2_owner(native):
    with pytest.raises(NotImplementedError) as error:
        require_support(native)
    assert error.value.quantbt_preflight_refusal_v1 == dict(
        native_owner_started=False, contract='liquidation_closeout_v2')
