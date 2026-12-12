"""Typed transport and read-only views over the actual Rust owner."""
from collections.abc import Mapping
from types import MappingProxyType,SimpleNamespace
import math
import numpy as np
from ..core import generated_owned_execution_contracts as w
from ..core.orders import OrderAction
from ..core.owned_protection import OwnedProtectionV2

CAPABILITY='native_event_owned_execution_v1'

def require_support(native):
    expected=dict(schema=w.OWNED_EXECUTION_SCHEMA,fingerprint=w.OWNED_EXECUTION_FINGERPRINT,
        authority='FullSession',code_width=w.CODE_WIDTH,value_width=w.VALUE_WIDTH,
        legacy_boolean_abi_unchanged=True,limit=w.DEFAULT_LIMIT)
    descriptor=getattr(native,'owned_execution_descriptor_v1',None)
    core=getattr(native,'FullReactiveSessionCore',None)
    if (not callable(descriptor) or descriptor()!=expected or not all(callable(getattr(core,n,None))
            for n in ('set_owned_execution_v1','register_owned_commands_v1','owned_execution_snapshot_v1','owned_execution_binding_v1'))):
        raise NotImplementedError('actual Rust owned execution transport requires its exact versioned descriptor/methods; rebuild the native wheel')


def encode(commands,sources,owners):
    """No sizing or matching: preserve typed source policy in separate columns."""
    selected=tuple((c,source) for c,source in zip(commands,sources,strict=True)
        if c.strategy_id is not None or c.close_group_on_flat_fill or c.owned_protection is not None
        or c.actual_fill_group is not None or c.portfolio_target is not None)
    codes=np.zeros((len(selected),w.CODE_WIDTH),dtype=np.int64)
    values=np.zeros((len(selected),w.VALUE_WIDTH),dtype=np.float64)
    for i,(c,source) in enumerate(selected):
        actor='__account__' if c.strategy_id is None else c.strategy_id
        if actor not in owners:owners[actor]=len(owners)
        role=w.ROLE_PLAIN;flags=w.FLAG_CLOSE_GROUP_ON_FLAT if c.close_group_on_flat_fill else 0
        policy=c.owned_protection or c.actual_fill_group
        if policy is not None:
            flags|=w.FLAG_HAS_PROTECTION
            if c.owned_protection is None:flags|=w.FLAG_EXCLUSIVE_SYMBOL
            if policy.take_profit_pct is not None:flags|=w.FLAG_HAS_TP;values[i,0]=policy.take_profit_pct
            if policy.stop_loss_pct is not None:flags|=w.FLAG_HAS_SL;values[i,1]=policy.stop_loss_pct
            if getattr(policy,'adopt_inventory',False):flags|=w.FLAG_ADOPT_INVENTORY
            if getattr(policy,'allow_reversal',False):flags|=w.FLAG_ALLOW_REVERSAL
            if getattr(policy,'refill_after_partial_tp',False):flags|=w.FLAG_REFILL_AFTER_PARTIAL_TP
            if c.action is not OrderAction.AMEND:
                from ..core.schema import OrderType
                role=(w.ROLE_TAKE_PROFIT if c.order_type is OrderType.LIMIT else w.ROLE_STOP_LOSS) if c.reduce_only else w.ROLE_ENTRY
        basis=w.TARGET_NONE
        if c.portfolio_target is not None:
            role=w.ROLE_TARGET;target=c.portfolio_target
            basis={'units':w.TARGET_UNITS,'notional':w.TARGET_NOTIONAL,'weight':w.TARGET_WEIGHT}[target.basis]
            values[i,2]=target.value
            if target.limit_offset_pct is not None:flags|=w.FLAG_HAS_LIMIT_OFFSET;values[i,3]=target.limit_offset_pct
        codes[i]=source,owners[actor],role,flags,basis
    if len(owners)>w.DEFAULT_LIMIT or len(selected)>w.DEFAULT_LIMIT:raise ValueError('native owned policy capacity exceeded')
    return codes,values


_LOT=('quantity','average_entry_price','realized_pnl','fees','funding','terminated_mtm','adjustment','unrealized_pnl','net_pnl')

class NativeInventoryView:
    """Detached native facts; exposes no fill/funding/account mutation methods."""
    def __init__(self,projection):self.projection=projection
    @property
    def enabled(self):return bool(self.projection.payload and self.projection.payload['enabled'])
    def positions(self):
        rows=self.projection.rows();out={}
        for row in rows:out.setdefault(row['strategy_id'],{})[row['symbol']]=row['quantity']
        return out
    def context_view(self,**_):
        out={}
        for row in self.projection.rows():out.setdefault(row['strategy_id'],{})[row['symbol']]=MappingProxyType(dict(row))
        return MappingProxyType({k:MappingProxyType(v) for k,v in out.items()})
    def snapshot(self,*,include_details=True,include_marks=True,**_):
        p=self.projection
        value=p.final_snapshot if p.final_snapshot is not None else p.read(details=include_details or include_marks)
        result=dict(schema='strategy-inventory-result-v1',account_model='NETTING',
            netting_policy='command_owner_first_then_owner_insertion_order',reduce_only_policy='command_owner_inventory_only',
            fee_owner='command_strategy',funding_owner='actual_entitled_inventory',basis='owner_actual_entry_vwap',
            realized_basis_bridge='owner_realization_plus_owner_unrealized_reconciles_account_total',
            native_currency_rounding=(),rows=p.rows(value),fill_count=value['fill_count'],
            detail_start_fill=value['detail_start_fill'],total_net_pnl=value['total_net_pnl'],account_pnl=value['account_pnl'],
            quantity_reconciled=True,pnl_reconciled=True,authority='Rust FullSession',
            owned_execution_fingerprint=w.OWNED_EXECUTION_FINGERPRINT)
        result['fills']=tuple(dict(bar=f[0],order_id=p.owner._chronology_projection.public_id(f[1]),strategy_id=p.name(f[2]),
            symbol=p.owner.symbols[f[3]],quantity=f[4],price=f[5],fee=f[6],
            allocations=tuple((p.name(a),q,g) for a,q,g in f[7])) for f in value['fills']) if include_details else ()
        result['marks']=tuple(dict(bar=b,rows=p.rows({'rows':r}),total_net_pnl=n) for b,r,n,_ in value['marks']) if include_marks else ()
        result['native_target_resolutions_v1']=tuple(dict(source_index=source,bar=bar,strategy_id=p.name(actor),symbol=p.owner.symbols[symbol],
            desired_units=desired,valuation_price=price,account_equity=equity,actual_owner_units=current)
            for source,bar,actor,symbol,desired,price,equity,current in value['targets'])
        return result


class NativeOwnedProjection:
    def __init__(self,owner):self.owner=owner;self.reset()
    def reset(self):
        self.owners={'__account__':0};self.payload=None;self.target_facts={};self.pending=None;self.final_snapshot=None
        self.owner.strategy_inventory=NativeInventoryView(self)
        self.owner.owned_protection_groups={};self.owner.actual_fill_groups={};self.owner.closed_order_groups=set()
        self.owner._capacity_total=np.zeros(len(self.owner.symbols))
        self.owner._chronology_prices=np.array(self.owner.opens_arr[self.owner.window.start],copy=True)
    def name(self,code):
        for k,v in self.owners.items():
            if v==code:return k
        raise ValueError('native inventory owner outside the registered namespace')
    def rows(self,value=None):
        value=self.payload if value is None else value
        if value is None:return ()
        result=[]
        for row in value['rows']:
            if len(row)!=11:raise ValueError('native owned lot row width')
            result.append(dict(strategy_id=self.name(row[0]),symbol=self.owner.symbols[row[1]],**dict(zip(_LOT,row[2:],strict=True))))
        return tuple(result)
    def register(self,commands,sources):
        if not commands:return
        codes,values=encode(commands,sources,self.owners)
        if not len(codes):return
        self.owner._core.register_owned_commands_v1(len(self.owners),codes,values,w.OWNED_EXECUTION_FINGERPRINT)
        self.owner.execution_counters['bytes_copied_to_rust']+=codes.nbytes+values.nbytes
        self.owner.execution_counters['pyo3_calls']+=1
    def read(self,*,details=False):
        value=self.owner._core.owned_execution_snapshot_v1(details)
        counters=self.owner.execution_counters
        counters['pyo3_calls']+=1
        counters['native_owned_getter_calls']=counters.get('native_owned_getter_calls',0)+1
        from ..core.event_contracts import get_event_clock_contract
        if (not isinstance(value,Mapping) or value.get('schema')!=w.OWNED_EXECUTION_SCHEMA
                or value.get('fingerprint')!=w.OWNED_EXECUTION_FINGERPRINT
                or value.get('contract_id')!=get_event_clock_contract(self.owner.chronology).contract_id
                or tuple(value.get('quantity_steps',()))!=tuple(self.owner.constraints.qty_step)
                or value.get('owner_count')!=len(self.owners)):
            raise ValueError('actual native owner/rule/contract binding mismatch')
        for row in value['rows']:
            if (len(row)!=11 or type(row[0]) is not int or not 0<=row[0]<len(self.owners)
                    or type(row[1]) is not int or not 0<=row[1]<len(self.owner.symbols)
                    or any(type(x) is not float or not math.isfinite(x) for x in row[2:])):
                raise ValueError('invalid actual native lot values')
        # A small owner PnL can be lost on subtraction of two rounded NAVs.
        # Require an exact forward projection in that case.
        pnl = value['account_pnl']
        if not math.isfinite(pnl) or (
            self.owner.initial_capital + pnl != self.owner.equity
            and not math.isclose(pnl, self.owner.equity - self.owner.initial_capital,
                                 rel_tol=1e-10, abs_tol=1e-9)
        ):
            raise ValueError('native inventory/account frontier disagreement')
        if getattr(self.owner, "_bar_input_uses_native_window", False) and self.owner.window.start:
            offset = self.owner.window.start
            def absolute_rows(rows, bar_column):
                return tuple((*row[:bar_column], row[bar_column] + offset, *row[bar_column + 1:])
                             for row in rows)
            value = {**value, 'bar': value['bar'] + offset if value['bar'] is not None else None,
                     'fills': absolute_rows(value['fills'], 0),
                     'marks': absolute_rows(value['marks'], 0),
                     'targets': absolute_rows(value['targets'], 1)}
        return value
    def prefetch(self):
        self.final_snapshot=None
        self.pending=self.read()
        for row in self.pending['targets']:
            if (len(row)!=8 or any(type(x) is not int for x in row[:4])
                    or not 0<=row[0] or not 0<=row[2]<len(self.owners)
                    or not 0<=row[3]<len(self.owner.symbols)
                    or any(type(x) is not float or not math.isfinite(x) for x in row[4:])):
                raise ValueError('invalid actual native target-resolution facts')
            self.target_facts[row[0]]=tuple(row)

    def resolution(self,source):
        row=self.target_facts.get(source)
        if row is None:return None
        return dict(desired_units=row[4],actual_owner_units=row[7],valuation_price=row[5],account_equity=row[6],
            contract_size=float(self.owner.contract_sizes[row[3]]))

    def refresh_reporting(self):
        self.final_snapshot=self.read(details=True);self._closed_groups(self.final_snapshot)

    def _closed_groups(self,value):
        owner=self.owner
        owner.closed_order_groups={(owner.symbols[s],None if a==0 else self.name(a),owner._chronology_projection.public_id(g))
            for s,a,g in value['closed_groups']}

    def consume(self):
        value=self.pending if self.pending is not None else self.read();self.pending=None
        self.payload=value;owner=self.owner
        owner._capacity_total=np.array(value['capacity_totals'],dtype=float)
        owner._chronology_prices=np.array(owner.market_arrays.closes[value['bar']],copy=True)
        owner.owned_protection_groups={};owner.actual_fill_groups={}
        for a,s,tp,sl,adopt,reverse,refill,groups,entered,closing,exclusive,sign in value['policies']:
            policy=OwnedProtectionV2(tp,sl,adopt,reverse,refill)
            names={owner._chronology_projection.public_id(g) for g in groups}
            if a!=0:owner.owned_protection_groups[(owner.symbols[s],self.name(a))]=SimpleNamespace(
                policy=policy,groups=names,entered=entered,closing=closing,sign=sign)
            if exclusive:
                lot=next((r for r in value['rows'] if r[0]==a and r[1]==s),None)
                owner.actual_fill_groups[owner.symbols[s]]=SimpleNamespace(group_id=next(iter(names)),
                    quantity=0. if lot is None else lot[2],basis=0. if lot is None else lot[3])
        for code,disabled,armed in value['working_flags']:
            state=owner._chronology_projection.states.get(code)
            if state is not None:state.policy_disabled=disabled;state.trigger_armed=armed;state.active=state.status==0 and not disabled and not state.waiting_parent
        for state in owner._chronology_projection.states.values():
            facts=self.target_facts.get(state.command_index)
            if facts is not None:state.target_units=facts[4]
        if owner.emit_context_active_orders:owner._active_snapshot_cache=owner._chronology_projection.materialize_active()
