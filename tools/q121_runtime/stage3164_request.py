"""Shared typed construction only; existing native authority owns execution."""
from dataclasses import dataclass
from fractions import Fraction

from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.financial_family import FamilyAccountBinding, FamilyAssetBinding, FamilyExecutionSpec, FamilyInstrumentBinding
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.order_execution import OrderExecutionOpportunity, OrderExecutionProfile
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from .spot164_facts import HOUR, MS

Q=100_000_000
AGE=2*HOUR
RULE_AGE=3650*24*HOUR


def ceil(value):return -(-value.numerator//value.denominator)


def ticks(value,quantum):
    scaled=Fraction(value)/Fraction(quantum)
    if scaled<=0 or scaled.denominator!=1:raise ValueError('positive source price off exact grid')
    return scaled.numerator


def financial_price(value,economic,available,age=AGE):
    if Fraction(value)<=0 or economic>available:raise ValueError('positive eligible price required')
    return FinancialPrice(float(value),economic,available,maximum_age_ns=age)


def risk(at,fx,marks):
    profile=RiskProfile(0,1211643,1,at,at,RULE_AGE,'gross',
        tuple(CollateralSchedule(i,(CollateralTier(None,1.),)) for i in range(len(fx))),MarginParameters(1.,.05))
    return RiskRequest(RiskFrame(at,0,tuple(fx),tuple(marks)),(profile,))


def order_profile():
    return OrderExecutionProfile(revision=1211643,maximum_orders=32,maximum_reports_per_order=32,
        maximum_commands_per_callback=8,submit_latency_ns=0,cancel_latency_ns=MS,
        amend_latency_ns=0,feedback_latency_ns=MS)


def observation_plan(opening,entry,exit_at,end):
    return FinancialObservationPlan(opening_at=opening,
        grid_times=(entry+3*MS,exit_at+5*MS,end),capture_events=True,maximum_snapshots=12_000)


def opportunity(identifier,symbol,side,price,quantum,lots,economic,available):
    if type(lots) is not int or lots<=0:raise ValueError('positive finite modeled liquidity required')
    return OrderExecutionOpportunity(event_id=identifier,source_id=2,source_sequence=identifier,
        economic_at=economic,available_at=available,received_at=available,
        liquidity_id=identifier,symbol=symbol,side=side,price_ticks=ticks(price,quantum),
        lots=lots,role='taker',maximum_age_ns=10*MS)


def family_spec(family,names,aliases,bindings):
    venue='deribit-price-modeled-execution' if family=='calendar_spread' else 'binance-price-modeled-execution'
    entity='research-model'
    assets=tuple(FamilyAssetBinding(currency=i,identity=AssetIdentityV1(
        {'USDC':'circle','USDT':'tether','ETH':'ethereum','BTC':'bitcoin'}[name],'asset-identity',name)) for i,name in enumerate(names))
    return FamilyExecutionSpec(family=family,assets=assets,
        accounts=(FamilyAccountBinding(account=0,identity=AccountIdentityV1(venue,entity,'stage3-'+family,'shared')),),
        instruments=tuple(FamilyInstrumentBinding(definition=b,accounts=(0,),alias=alias,
            identity=InstrumentIdentityV1(venue,entity,alias)) for alias,b in zip(aliases,bindings,strict=True)),
        domain_requirements=(('orders','carry','joint_risk','products','packages')
            if family=='calendar_spread' else ('orders','carry','joint_risk')),profile_scope='generic_modeled')


@dataclass(frozen=True,slots=True)
class PreparedPilot:
    family: str
    scenario: str
    request: object
    spec: object
    policy_setup: object
    decisions: tuple
    limits: tuple

    def new_strategy(self):
        from .stage3164_policies import CalendarPolicy,SharedPolicy
        return (CalendarPolicy if self.family=='calendar_spread' else SharedPolicy)(self.policy_setup)
