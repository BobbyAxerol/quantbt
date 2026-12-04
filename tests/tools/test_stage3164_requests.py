"""Pure retained-data and synthetic identity, route binding and horizon checks."""
from dataclasses import replace,FrozenInstanceError
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256

import pytest

from tools.q121_runtime import qualify as q
from tools.q121_runtime.spot164_facts import Bar,HOUR,MS,START,SpotMarket,load_market
from tools.q121_runtime.stage3164_facts import CalendarMarket,DatedDefinition,NAMES,load_calendar
from tools.q121_runtime.stage3164_calendar import make_calendar
from tools.q121_runtime.stage3164_shared import make_shared
from tools.q121_runtime.stage3164_checks import inspect
from tests.tools.test_spot164_facts import market as synthetic_spot


@pytest.fixture(scope='module')
def dated():return load_calendar(q.ROOT)


@pytest.fixture(scope='module')
def spot():return load_market(q.ROOT)


@pytest.fixture(scope="module")
def synthetic_calendar():
    definitions = (
        DatedDefinition(NAMES[0], listed_at=HOUR, expires_at=4 * HOUR),
        DatedDefinition(NAMES[1], listed_at=HOUR, expires_at=6 * HOUR),
    )
    series = tuple(
        (Bar(opened_at=HOUR, opening="100", closing=closing, source_row=0, row_hash=row_hash),)
        for closing, row_hash in (("101", "1" * 64), ("102", "2" * 64))
    )
    return CalendarMarket(definitions, series)


@pytest.fixture(scope="module")
def synthetic_calendar_request():
    definitions = (
        DatedDefinition(NAMES[0], listed_at=HOUR, expires_at=6 * HOUR),
        DatedDefinition(NAMES[1], listed_at=HOUR, expires_at=8 * HOUR),
    )
    series = tuple(
        tuple(
            Bar(
                opened_at=hour * HOUR, opening=price, closing=price, source_row=hour,
                row_hash=sha256(f"{name}:{hour}".encode()).hexdigest(),
            )
            for hour in range(1, 6)
        )
        for name, price in zip(NAMES, ("101", "102"), strict=True)
    )
    return CalendarMarket(definitions, series)


@pytest.mark.parametrize('scenario',['base','adverse'])
def test_calendar_typed_actual_definitions_preexpiry_explicit_risk(dated,scenario):
    p=make_calendar(dated,scenario);out=inspect(dated,p)
    assert out['status']=='PASS_STAGE3_PURE_NOT_EXECUTED'
    assert out['opening_net_nav_count']==2_000_000_000_000
    r=p.request;b=r.order_bundle
    assert r.as_of<dated.definitions[0].expires_at
    assert len(r.product_bundle.events)==2
    assert all(e.kind=='definition' for e in r.product_bundle.events)
    assert b.risk_observation_plan is None and len(b.package_bundle.risk_updates)==1
    assert b.package_bundle.plans[0].locus=='native'
    assert p.new_strategy() is not p.new_strategy()
    assert out['conditional_snapshots_bound']<=r.observation_plan.maximum_snapshots
    assert out['conditional_cells_bound']<1_000_000


@pytest.mark.parametrize('scenario',['base','adverse'])
def test_shared_net_capital_debt_and_no_standalone_curve(spot,scenario):
    p=make_shared(spot,scenario);out=inspect(spot,p)
    r=p.request
    assert out['opening_net_nav_count']==20_000*100_000_000
    assert r.accounts==(0,) and r.instruments==()
    assert len(r.order_bundle.instruments)==2
    assert not any(e.kind in ('borrow','repay') for e in r.carry_bundle.events)
    assert r.opening_balances[0][2][3]==500*100_000_000
    assert r.opening_balances[0][2][2]==(15_000*100_000_000 if scenario=='adverse' else 0)
    assert r.order_bundle.risk_observation_plan is not None
    assert p.new_strategy() is not p.new_strategy()


def test_calendar_suffix_mutation_changes_custody_not_earlier_decision(synthetic_calendar_request):
    dated = synthetic_calendar_request
    first=make_calendar(dated);cutoff=first.decisions[0][0].cutoff
    series=[]
    for name in NAMES:
        rows=tuple(replace(b,closing=str(Decimal(b.closing)+Decimal('.25')),row_hash='f'*64)
            if b.opened_at>=cutoff else b for b in dated.rows[name].values())
        series.append(rows)
    changed=CalendarMarket(dated.definitions,series,dated.pins)
    assert changed.identity!=dated.identity
    assert changed.view(cutoff)==dated.view(cutoff)
    assert make_calendar(changed).policy_setup==first.policy_setup
    assert changed.view(first.policy_setup.exit_at-MS)!=dated.view(first.policy_setup.exit_at-MS)


def test_calendar_prefix_row_hash_is_part_of_decision(synthetic_calendar_request):
    dated = synthetic_calendar_request
    p=make_calendar(dated);cutoff=p.decisions[0][0].cutoff
    series=[tuple(replace(b,row_hash='e'*64) if b.opened_at==cutoff//HOUR*HOUR-HOUR else b
        for b in dated.rows[name].values()) for name in NAMES]
    changed=CalendarMarket(dated.definitions,series,dated.pins)
    assert changed.view(cutoff)!=dated.view(cutoff)


def test_calendar_views_and_market_are_immutable(synthetic_calendar):
    view, _ = synthetic_calendar.view(2 * HOUR + MS)
    with pytest.raises(FrozenInstanceError):
        view.cutoff += 1
    with pytest.raises(TypeError):
        view.rows[0][1] = 0
    with pytest.raises(TypeError):
        synthetic_calendar.rows[NAMES[0]][HOUR] = None


def test_calendar_missing_exact_row_not_backfilled(synthetic_calendar):
    assert synthetic_calendar.bar(NAMES[0], HOUR).closing == "101"
    with pytest.raises(ValueError, match="missing"):
        synthetic_calendar.bar(NAMES[0], 2 * HOUR)
    with pytest.raises(ValueError, match="expiry"):
        synthetic_calendar.view(synthetic_calendar.definitions[0].expires_at + MS)


@pytest.mark.parametrize('change',[{'quantity':'1'},{'multiplier':'10'},{'name':'ETHUSDT'},
    {'expires_at':True},{'listed_at':-1}])
def test_dated_units_and_clocks_not_silently_coerced(change):
    definition = DatedDefinition(NAMES[0], listed_at=HOUR, expires_at=2 * HOUR)
    with pytest.raises(ValueError, match="exact linear ETH/USDC dated definition required"):
        replace(definition, **change)


@pytest.mark.parametrize('family',['calendar','shared'])
def test_undeclared_recipe_changes_fail_before_execution(synthetic_calendar_request, family):
    market = synthetic_calendar_request if family == 'calendar' else synthetic_spot()
    p=(make_calendar if family=='calendar' else make_shared)(market)
    with pytest.raises(ValueError,match='override'):
        inspect(market,replace(p,request=replace(p.request,as_of=p.request.as_of+1)))
    with pytest.raises(ValueError):
        (make_calendar if family=='calendar' else make_shared)(market,'unregistered')


def test_shared_future_rows_not_used_for_prefix_policy():
    spot = synthetic_spot()
    first=make_shared(spot);cutoff=START+MS
    changed=SpotMarket(tuple((name,tuple(replace(b,closing=str(Decimal(b.closing)+1),row_hash='d'*64)
        if b.opened_at>=START else b for b in rows.values())) for name,rows in spot.rows.items()),spot.pins)
    assert changed.identity!=spot.identity
    assert make_shared(changed).decisions==first.decisions
    assert make_shared(changed).policy_setup==first.policy_setup
