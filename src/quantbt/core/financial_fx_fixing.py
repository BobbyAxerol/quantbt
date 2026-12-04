"""Versioned analytical FX fixings; never native cash or matching operations."""
from dataclasses import dataclass
from fractions import Fraction
import math

from .financial_position_episodes import _signed,_unsigned
from .financial_action_cash import require
from .outcome_source import OutcomeUnavailable

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialActionFxPolicyV1:
    fixing:str='actual_native_dispatch_v1'
    conversion:str='native_binary_amount_fx_rounding_v1'

    def __post_init__(self):self.validate()
    def validate(self):
        require(type(self) is FinancialActionFxPolicyV1 and self.fixing=='actual_native_dispatch_v1'
            and self.conversion=='native_binary_amount_fx_rounding_v1','exact declared action FX policy V1 required')
    def to_metadata(self):
        self.validate()
        return dict(schema='quantbt.financial-action-fx-policy.v1',fixing=self.fixing,conversion=self.conversion,
            scope='AS_BOOKED_NATIVE_KNOWLEDGE_NOT_VENUE_ECONOMIC_FX_HISTORY',
            completion='SAME_NATIVE_OBLIGATIONS_WITH_QUALIFIED_HISTORICAL_FX_BASIS',
            spendable_cash_or_risk_authority=False)

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialFxQuoteV1:
    currency:int
    value_hex:str|None
    economic_at:int
    available_at:int
    revision:int
    maximum_age_ns:int
    event_id:int|None=None
    dispatch_ordinal:int=0

    def __post_init__(self):self.validate()
    def validate(self):
        require(type(self) is FinancialFxQuoteV1,'exact immutable FX quote required')
        _unsigned(self.currency,'FX currency',16);_unsigned(self.revision,'FX revision')
        _signed(self.economic_at,'FX economic time');_signed(self.available_at,'FX available time')
        _signed(self.maximum_age_ns,'FX maximum age');_unsigned(self.dispatch_ordinal,'FX dispatch ordinal')
        require(self.economic_at<=self.available_at and self.maximum_age_ns>=0,'FX clock/maximum age mismatch')
        if self.event_id is None:require(self.dispatch_ordinal==0,'opening FX cannot invent a dispatch')
        else:
            _unsigned(self.event_id,'FX event');require(self.dispatch_ordinal>0,'observed FX event lacks actual dispatch')
        if self.value_hex is not None:
            require(type(self.value_hex) is str,'exact observed FX binary quote required')
            try:value=float.fromhex(self.value_hex)
            except (ValueError,OverflowError) as error:
                from .outcome_source import OutcomeInvalid
                raise OutcomeInvalid('invalid observed FX quote') from error
            require(math.isfinite(value) and value>0 and value.hex()==self.value_hex,'positive finite canonical FX quote required')
    def at(self,at):
        self.validate();_signed(at,'FX fixing time')
        if self.value_hex is None:raise OutcomeUnavailable('observed FX authority was invalidated')
        if not self.economic_at<=at or not self.available_at<=at:
            raise OutcomeUnavailable('FX fixing requires an already known observation')
        if at-self.economic_at>self.maximum_age_ns:
            raise OutcomeUnavailable('FX fixing observation is stale at actual dispatch')
        return float.fromhex(self.value_hex)
    def __reduce__(self):
        self.validate()
        return _restore_quote,(self.currency,self.value_hex,self.economic_at,self.available_at,
            self.revision,self.maximum_age_ns,self.event_id,self.dispatch_ordinal)

def _restore_quote(currency,value,economic,available,revision,age,event,ordinal):
    return FinancialFxQuoteV1(currency=currency,value_hex=value,economic_at=economic,available_at=available,
        revision=revision,maximum_age_ns=age,event_id=event,dispatch_ordinal=ordinal)

def convert_fx_count(count,source_quantum,quote,report_quantum,rounding):
    """Native binary amount/FX boundary, rounded once per monetary root.

    Match native_float, followed by observed f64 FX, followed by book_float's
    reporting quantum/rounding/precision boundary. This does not post, preview
    or create balances, PnL fills or collateral.
    """
    _signed(count,'native FX source count')
    require(type(quote) is float and math.isfinite(quote) and quote>0,'positive observed f64 FX required')
    require(type(source_quantum) in (str,Fraction) and type(report_quantum) in (str,Fraction),
        'exact native FX currency quanta required')
    try:source,target=Fraction(source_quantum),Fraction(report_quantum)
    except (ValueError,ZeroDivisionError,TypeError) as error:
        from .outcome_source import OutcomeInvalid
        raise OutcomeInvalid('exact native FX currency quanta required') from error
    require(source>0 and target>0,'positive native FX currency quanta required')
    require(type(rounding) is str and rounding in ('Exact','Floor','Ceiling','TowardZero','HalfEven'),
        'declared native reporting rounding required')
    # native_float converts the exact decimal amount once; it does not first
    # round the count and quantum independently to binary floats.
    try:scaled=(float(Fraction(count)*source)*quote)/float(target)
    except (OverflowError,ZeroDivisionError) as error:
        raise OutcomeUnavailable('FX fixing exceeds the native binary conversion range') from error
    if not math.isfinite(scaled) or abs(scaled)>9_007_199_254_740_991.:
        raise OutcomeUnavailable('FX fixing exceeds the native binary pricing precision boundary')
    if rounding=='Exact':
        if not scaled.is_integer():raise OutcomeUnavailable('FX fixing is off-grid under Exact reporting rounding')
        converted=int(scaled)
    elif rounding=='Floor':converted=math.floor(scaled)
    elif rounding=='Ceiling':converted=math.ceil(scaled)
    elif rounding=='TowardZero':converted=math.trunc(scaled)
    else:converted=round(scaled)
    _signed(converted,'converted reporting FX count')
    return converted
