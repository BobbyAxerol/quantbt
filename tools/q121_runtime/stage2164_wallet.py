"""Cold supplied-fill arithmetic for two wallets, not a matching/account engine.

This witness covers available-only spot wallets. Nonzero debt, reservations or
claims fail explicitly; the loan oracle and seven-bucket packet witness have
separate scopes. Opening holdings are valued at the same current common marks
to distinguish inventory MTM from incremental trading PnL.
"""
from dataclasses import dataclass
from fractions import Fraction

from .spot164_math import Currency, CurrencyCount, SpotFee, SpotLeg, SpotFill, require_funded
from .stage2164_loan import CurrencyMark


@dataclass(frozen=True, slots=True)
class WalletRow:
    account: int
    currency: Currency
    buckets: tuple

    def __post_init__(self):
        if type(self.account) is not int or self.account not in (0,1) or type(self.currency) is not Currency:
            raise ValueError('explicit account 0/1 and Currency required')
        if (type(self.buckets) is not tuple or len(self.buckets)!=7
            or any(type(v) is not int or v<0 for v in self.buckets)):
            raise ValueError('seven nonnegative integer wallet buckets required')
        if any(self.buckets[1:]):raise ValueError('available-only oracle; debt/reservation/claim requires separate witness')


@dataclass(frozen=True, slots=True)
class ReceivedFill:
    account: int
    at_ns: int
    fill: SpotFill

    def __post_init__(self):
        if type(self.account) is not int or self.account not in (0,1) or type(self.at_ns) is not int or self.at_ns<0:
            raise ValueError('explicit physical account and economic clock required')
        if type(self.fill) is not SpotFill:raise TypeError('supplied actual SpotFill required')


def roster(rows):
    rows=tuple(rows)
    if not rows or any(type(row) is not WalletRow for row in rows):raise ValueError('WalletRow roster required')
    values={(row.account,row.currency.code):row for row in rows}
    if len(values)!=len(rows) or {row.account for row in rows}!={0,1}:raise ValueError('two distinct unpooled wallets required')
    currencies={row.currency.code:row.currency for row in rows}
    if (any(row.currency!=currencies[row.currency.code] for row in rows)
        or set(values)!={(a,c) for a in (0,1) for c in currencies}):raise ValueError('complete compatible currency roster required')
    return values


def common_nav(rows,marks,at_ns):
    if type(at_ns) is not int or at_ns<0:raise ValueError('explicit valuation clock required')
    values=roster(rows);prices={}
    for mark in marks:
        if type(mark) is not CurrencyMark:raise TypeError('explicit CurrencyMark required')
        if (mark.currency.code in prices or mark.available_at_ns>at_ns
            or at_ns-mark.at_ns>mark.maximum_age_ns):raise ValueError('duplicate/future/stale common mark')
        prices[mark.currency.code]=mark
    output=[]
    for account in (0,1):
        total=Fraction(0)
        for (a,code),row in values.items():
            if a!=account:continue
            if code not in prices or prices[code].currency!=row.currency:raise ValueError('missing or incompatible common FX')
            total+=row.buckets[0]*row.currency.quantum*prices[code].value
        output.append((account,total))
    return tuple(output)


@dataclass(frozen=True, slots=True)
class WalletWitness:
    wallets: tuple
    account_nav: tuple
    nav: Fraction
    opening_marked_now: Fraction
    incremental_trading_pnl: Fraction
    supplied_fills: int


def evaluate(opening,fills,marks,*,opening_at_ns,at_ns):
    """Reduce supplied fills only, with local funding checked before each flow."""
    if type(opening_at_ns) is not int or opening_at_ns<0 or type(at_ns) is not int or at_ns<opening_at_ns:
        raise ValueError('ordered explicit horizon required')
    opening=tuple(opening);values=roster(opening);seen=set();clock=opening_at_ns;count=0
    for event in fills:
        if type(event) is not ReceivedFill:raise TypeError('ReceivedFill required')
        if not clock<=event.at_ns<=at_ns:raise ValueError('unordered or future supplied fill')
        identity=(event.account,event.fill.fill_id)
        if identity in seen:raise ValueError('duplicate supplied fill')
        seen.add(identity);clock=event.at_ns
        available=tuple(CurrencyCount(row.currency,row.buckets[0]) for (a,c),row in values.items() if a==event.account)
        flows=require_funded(event.fill,available)
        for flow in flows:
            key=(event.account,flow.currency.code)
            if key not in values or values[key].currency!=flow.currency:raise ValueError('undeclared local fill currency')
            old=values[key];next_count=old.buckets[0]+flow.count
            if next_count<0:raise ValueError('unfunded local wallet')
            values[key]=WalletRow(old.account,old.currency,(next_count,0,0,0,0,0,0))
        count+=1
    wallets=tuple(values[key] for key in sorted(values))
    navs=common_nav(wallets,marks,at_ns);reference=sum((v for a,v in common_nav(opening,marks,at_ns)),Fraction(0))
    nav=sum((v for a,v in navs),Fraction(0))
    return WalletWitness(wallets,navs,nav,reference,nav-reference,count)


def qualify_wallets():
    quote=Currency('USDT','0.00000001');base=Currency('ETH','0.00000001');q=100_000_000
    opening=tuple(WalletRow(a,c,(n,0,0,0,0,0,0)) for a in (0,1) for c,n in ((quote,7000*q),(base,q)))
    leg=SpotLeg('supplied-venue-fill',base,quote,'0.0001','0.01',
        (SpotFee(quote,'quote_notional',Fraction(1,2500)),))
    fills=(ReceivedFill(0,1,SpotFill('buy',leg,'buy',100,300000)),
           ReceivedFill(1,1,SpotFill('sell',leg,'sell',100,301000)))
    marks=(CurrencyMark(quote,Fraction(1),2,2,0),CurrencyMark(base,Fraction(3100),2,2,0))
    result=evaluate(opening,fills,marks,opening_at_ns=0,at_ns=2)
    if (result.nav!=Fraction('20200.07596') or result.opening_marked_now!=20200
        or result.incremental_trading_pnl!=Fraction('0.07596')):raise AssertionError('literal common-FX hand golden differs')
    return dict(status='PASS_TWO_ACCOUNT_HAND_ORACLE_ONLY',supplied_fills=2,opening_nav='20000',
        terminal_nav=str(result.nav),opening_inventory_mtm='200',incremental_trading_pnl=str(result.incremental_trading_pnl),
        account_nav=[(a,str(v)) for a,v in result.account_nav],native_outputs_checked=0,
        scope='SUPPLIED_SPOT_AVAILABLE_ONLY_NO_MATCHING_OR_NATIVE_PARITY')
