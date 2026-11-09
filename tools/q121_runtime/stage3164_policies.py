"""Bounded received-state intents; no account, fill or risk engine in Python."""
from dataclasses import dataclass

from quantbt.core.order_execution import OrderExecutionCommand


def place(task,symbol,side,count,*,reduce=False,unit='lots',price=None):
    return OrderExecutionCommand(command_id=task*256,order_id=task*256,task_id=task,
        action='place',revision_id=1,account=0,symbol=symbol,side=side,
        style='market' if price is None else 'limit',price_ticks=price,
        tif='ioc' if price is None else 'gtc',demand_unit=unit,demand_count=count,
        reduce_only=reduce,post_only=False)


def _count(value):
    if type(value) is not int:raise ValueError('received integer count unavailable; no zero substitution')
    return value


@dataclass(frozen=True,slots=True)
class CalendarSetup:
    entry_at: int
    exit_at: int
    maximum_primary_lots: int

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.entry_at,self.exit_at,self.maximum_primary_lots))
            or not 0<self.entry_at<self.exit_at or self.maximum_primary_lots<=0):
            raise ValueError('positive registered calendar clocks/lots required')


class CalendarPolicy:
    """One primary, actual-fill hedge, then release-dependent unwind; no retry."""
    def __init__(self,setup):
        self.setup=setup;self.entry_sent=False;self.hedge_sent=False
        self.close_near_sent=False;self.close_far_sent=False;self.near_before_exit=0

    def on_order_event(self,context):
        at=context.received_at
        if not self.entry_sent:
            if at<self.setup.entry_at:return ()
            if at!=self.setup.entry_at:raise ValueError('missed calendar entry; no backdating')
            self.entry_sent=True
            # The registered native package owns primary entry, not this callback.
            return ()
        near=_count(context.known_position_count(0,0))
        far=_count(context.known_position_count(0,1))
        if not 0<=near<=self.setup.maximum_primary_lots or not -self.setup.maximum_primary_lots<=far<=0:
            raise ValueError('received positions outside bounded long-near/short-far contract')
        if at<self.setup.exit_at:
            if not self.hedge_sent and near>0:
                self.hedge_sent=True
                return (place(102,1,-1,min(near,self.setup.maximum_primary_lots)),)
            return ()
        if not self.close_near_sent:
            if at!=self.setup.exit_at:raise ValueError('missed calendar unwind; no backdating')
            self.close_near_sent=True;self.near_before_exit=near
            return () if near==0 else (place(103,0,-1,near,reduce=True),)
        released=max(0,self.near_before_exit-near)
        lots=min(-far,released)
        if not self.close_far_sent and lots>0:
            self.close_far_sent=True
            return (place(104,1,1,lots,reduce=True),)
        return ()


@dataclass(frozen=True,slots=True)
class SharedSetup:
    entry_at: int
    cancel_at: int
    exit_at: int
    upper_ticks: tuple[int,int]
    opening_base_counts: tuple[int,int]
    counts_per_lot: tuple[int,int]=(10_000,100)
    budget_count: int=200_000_000_000

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.entry_at,self.cancel_at,self.exit_at,self.budget_count))
            or not 0<self.entry_at<self.cancel_at<self.exit_at or self.budget_count<=0):
            raise ValueError('registered shared clocks/budget required')
        for values,positive in ((self.upper_ticks,True),(self.opening_base_counts,False),(self.counts_per_lot,True)):
            if type(values) is not tuple or len(values)!=2 or any(type(v) is not int or v<(1 if positive else 0) for v in values):
                raise ValueError('two exact shared symbol bounds required')


class SharedPolicy:
    """Two fresh policies, fixed order; native alone resolves shared admission."""
    def __init__(self,setup):
        self.setup=setup;self.entry_sent=False;self.cancel_sent=False;self.exit_sent=False

    def on_order_event(self,context):
        at=context.received_at
        if not self.entry_sent:
            if at<self.setup.entry_at:return ()
            if at!=self.setup.entry_at:raise ValueError('missed shared entry; no backdating')
            self.entry_sent=True
            return tuple(place(201+i,i,1,self.setup.budget_count,unit='quote_fee_inclusive',price=upper)
                         for i,upper in enumerate(self.setup.upper_ticks))
        if at<self.setup.cancel_at:return ()
        if not self.cancel_sent:
            if at!=self.setup.cancel_at:raise ValueError('missed shared cancel; no backdating')
            self.cancel_sent=True
            return tuple(OrderExecutionCommand(command_id=301+i,action='cancel',order_id=(201+i)*256) for i in range(2))
        if at<self.setup.exit_at or self.exit_sent:return ()
        reserved=tuple(_count(context.known_balance_count(0,c,1)) for c in range(3))
        if min(reserved)<0:raise ValueError('negative received reservation')
        if any(reserved):return ()
        available=tuple(_count(context.known_balance_count(0,c,0)) for c in (1,2))
        if min(available)<0:raise ValueError('negative received available balance')
        orders=[]
        for i,(value,opening,quantum) in enumerate(zip(available,self.setup.opening_base_counts,
                self.setup.counts_per_lot,strict=True)):
            lots=max(0,value-opening)//quantum
            if lots:orders.append(place(401+i,i,-1,lots))
        self.exit_sent=True
        return tuple(orders)
