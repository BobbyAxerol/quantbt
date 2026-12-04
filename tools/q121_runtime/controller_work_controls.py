"""Finite synthetic public-controller witness inputs; no execution authority."""
from dataclasses import dataclass, replace

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core import order_bar_controller as bar
from .controller_controls import build_request as component_template

HOUR, MS, COUNT = bar.HOUR_NS, 1_000_000, 100_000_000


@dataclass(frozen=True)
class Control:
    name: str
    route: str
    enabled: bool
    retention: str
    event_only: bool = False
    expected_stop: bool = False

    def __post_init__(self):
        if (type(self.name) is not str or self.name not in {f'A{i:02d}' for i in range(1,9)}
                or type(self.route) is not str or self.route not in {'static','feedback'}
                or type(self.retention) is not str or self.retention not in {'audit','compact','score'}
                or any(type(value) is not bool for value in (self.enabled,self.event_only,self.expected_stop))):
            raise ValueError('exact registered control fields required')


ROSTER = (
    Control('A01','static',False,'audit'), Control('A02','static',True,'audit'),
    Control('A03','feedback',False,'audit'), Control('A04','feedback',True,'audit'),
    Control('A05','static',True,'compact'), Control('A06','static',True,'score'),
    Control('A07','static',True,'audit',event_only=True),
    Control('A08','feedback',True,'audit',expected_stop=True),
)


def request(control):
    if type(control) is not Control or control not in ROSTER:
        raise ValueError('one registered immutable control required')
    original = component_template('residual_exit',retention=control.retention).financial
    events = tuple(event for event in original.carry_bundle.events
                   if event.kind.startswith('ta_bar') and not control.event_only)
    value = replace(original,opening_balances=((0,2,(1000*COUNT,0,0,0,0,0,0)),),
        carry_bundle=CarryBundle(events,maximum_events=256))
    envelope=FinancialExecutionRequestV1(financial=value)
    envelope.validate_components()
    if bar.validate_request(value) != (not control.event_only):
        raise ValueError('controller discovery disagrees with registered event-only profile')
    return envelope


class ExpectedCallbackStop(RuntimeError):
    pass


class Policy:
    """Never submits orders; optional stop depends only on received actual lots."""
    def __init__(self,expected_stop=False):
        if type(expected_stop) is not bool:raise TypeError('explicit expected-stop flag required')
        self.expected_stop=expected_stop
        self.observations=[]

    def on_order_event(self,context):
        if len(self.observations)>=128:
            raise RuntimeError('registered callback observation budget exceeded')
        position=context.known_position_count(0,1)
        self.observations.append((int(context.received_at),position))
        if self.expected_stop and context.received_at>=2*HOUR+MS and position==400:
            raise ExpectedCallbackStop('CONTROLLER_PUBLIC_EXPECTED_CALLBACK_STOP_V1')
        return ()
