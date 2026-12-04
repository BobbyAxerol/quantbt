"""Independent literal accounting witnesses, never executed native outputs."""
from fractions import Fraction

from .spot164_math import Currency,CurrencyCount,SpotLeg,SpotFee,SpotFill,fill_flows,require_funded
from .stage3164_linear_math import LinearPosition,LinearFill,apply_fill,unrealized,fix_cash_settlement,pay_claim


def qualify():
    usd=Currency('USD','.01')
    terms=dict(quantity_quantum=1,price_quantum=1,multiplier=1,currency=usd,fee_rate='.001')
    near=apply_fill(LinearPosition(),LinearFill('near',0,3,100),**terms)
    far=apply_fill(LinearPosition(),LinearFill('far',1,-3,105),**terms)
    pnl=unrealized(near.position,110,quantity_quantum=1,multiplier=1)
    hedge=unrealized(far.position,108,quantity_quantum=1,multiplier=1)
    assert (near.fee_count,far.fee_count,pnl,hedge)==(30,32,30,-9)
    fixed=fix_cash_settlement(near.position,110,quantity_quantum=1,multiplier=1,currency=usd,available_at=23)
    paid=pay_claim(fixed.claim,'partial',1200,at=25)
    assert fixed.position.lots==0 and fixed.claim.fixed_count==3000 and paid.remaining_count==1800
    assert far.position==LinearPosition(-3,105)
    assert usd.count(pnl+hedge)-near.fee_count-far.fee_count==2038
    assert 1200+paid.remaining_count==fixed.claim.fixed_count  # payment is not new PnL
    eth=Currency('ETH','.001')
    leg=SpotLeg('policy-eth',eth,usd,'.001','1',(SpotFee(usd,'quote_notional','.001'),))
    actual=SpotFill('partial',leg,'buy',100,2000)
    flows={v.currency.code:v.count for v in require_funded(actual,(CurrencyCount(usd,40000),))}
    assert flows=={'ETH':100,'USD':-20020}
    # Same physical account: 19500 cash + .5 ETH @2000 - 500 principal =20000.
    assert Fraction(19500)+Fraction(1,2)*2000-500==20000
    # Reserving 4000 moves available -> reserved, not into NAV/income.
    assert 15500+4000+1000-500==20000
    # One week simple interest on existing principal, no new loan proceeds.
    interest=usd.count(Fraction(500)*Fraction(5,100)*Fraction(7,365))
    assert interest==48
    return dict(status='PASS_LITERAL_ARITHMETIC_ONLY_NOT_NATIVE',
        calendar=dict(near_lots=3,far_lots=-3,near_upl='30',far_upl='-9',fees_count=62,
            net_pnl_count=2038,claim_fixed_count=3000,paid_count=1200,claim_remaining_count=1800,
            far_survives=True,clock_scope='SYNTHETIC_SUPPLIED_NOT_HISTORICAL_SETTLEMENT'),
        shared=dict(net_opening_nav='20000',gross_cash='19500',opening_eth='.5',principal='500',
            partial_eth_count=100,partial_quote_flow_count=-20020,weekly_interest_count=interest,
            reservation_is_not_income=True),native_imports=0,native_sessions=0)
