"""Strategy lots on one netting account; never owns cash or price discovery."""
from dataclasses import dataclass
import math
from .quantity_lattice import normalize_lot_quantity
from .entry_basis import entry_remainder, mark_cost, release_cost, updated_entry_basis

ACCOUNT_OWNER = '__account__'
STRATEGY_LOTS_V1 = 'strategy_lots_v1'


@dataclass
class _OwnedInventory:
    quantity: float = 0.0
    basis: float = 0.0
    remainder: float = 0.0
    realized: float = 0.0
    fees: float = 0.0
    funding: float = 0.0
    terminated_mtm: float = 0.0
    adjustment: float = 0.0


class StrategyInventoryBook:
    """Owner-first then insertion-order netting; owner-only reduce commands.

    Owner realized PnL uses that owner's actual entry basis. It can differ from
    account average-cost realization; the corresponding unrealized difference
    offsets it. Total owner PnL must reconcile to the one account NAV.
    """

    def __init__(self, symbols, multipliers, *, retain_details=True, limit=16384, quantity_steps=None, carry_cost=False):
        self.carry_cost = carry_cost
        self.symbols = tuple(symbols)
        self.multipliers = tuple(map(float, multipliers))
        self.lots = {}
        self.rows = []
        self.marks = []
        self.limit = limit
        self.retain_details = retain_details
        self.fill_count = 0
        self.enabled = False
        self.activation_fill_count = None
        self.currency_rounding = {}
        self.quantity_scales = [0.0] * len(self.symbols)
        self.quantity_steps=None if quantity_steps is None else tuple(map(float,quantity_steps))
        if self.quantity_steps is not None and (len(self.quantity_steps)!=len(self.symbols)
                or any(not math.isfinite(x) or x<0. for x in self.quantity_steps)):
            raise ValueError('inventory requires nonnegative aligned quantity steps')

    def _quantity(self,value,symbol):
        if self.quantity_steps is None:return value
        if self.quantity_steps[symbol]==0.:return value
        return normalize_lot_quantity(value,self.quantity_steps[symbol])

    def enable(self):
        if not self.enabled:
            self.enabled = True
            self.activation_fill_count = self.fill_count

    @staticmethod
    def owner(value):
        return ACCOUNT_OWNER if value is None else value

    def quantity(self, strategy_id, symbol):
        lot = self.lots.get((self.owner(strategy_id), symbol))
        return 0.0 if lot is None else lot.quantity

    def check_capacity(self, strategy_id, symbol):
        key = (self.owner(strategy_id), symbol)
        if key not in self.lots and len(self.lots) >= self.limit:
            raise ValueError('strategy inventory owner/symbol capacity exceeded before fill')
        if self.enabled and self.retain_details and len(self.rows) >= self.limit:
            raise ValueError('strategy inventory detail capacity exceeded before fill')

    def fill(self, *, strategy_id, symbol, delta, price, fee, bar, order_id):
        """Consume only a committed account fill, preserving total signed units."""
        owner = self.owner(strategy_id)
        self._quantity(delta,symbol)
        key = (owner, symbol)
        self.check_capacity(strategy_id, symbol)
        self.quantity_scales[symbol] = max(self.quantity_scales[symbol],abs(delta))
        own = self.lots.setdefault(key, _OwnedInventory())
        own.fees += fee
        remaining = delta
        allocations = []
        # An opposite entry may close another strategy's lots on a NETTING
        # account. Reduce-only is clamped to its own inventory by the matcher.
        keys = [key] + [k for k in self.lots if k != key and k[1] == symbol]
        for k in keys:
            lot = self.lots[k]
            if not remaining or not lot.quantity or (lot.quantity>0.)==(remaining>0.):
                continue
            closed = min(abs(remaining), abs(lot.quantity))
            signed = math.copysign(closed, remaining)
            gross, lot.remainder = release_cost(lot.quantity, lot.basis, lot.remainder,
                                                closed, price, self.multipliers[symbol], lot.realized)
            if not self.carry_cost:
                lot.remainder = 0.
            lot.realized += gross
            lot.quantity = self._quantity(lot.quantity+signed,symbol)
            remaining = self._quantity(remaining-signed,symbol)
            if lot.quantity == 0.:
                lot.basis = lot.remainder = 0.
            allocations.append((k[0], signed, gross))
        if remaining:
            combined=self._quantity(own.quantity+remaining,symbol)
            new_basis = updated_entry_basis(own.quantity, own.basis, remaining, price, combined)
            if self.carry_cost:
                own.remainder = entry_remainder(own.quantity, own.basis, own.remainder, remaining, price, new_basis)
            own.basis = new_basis
            own.quantity=combined
            allocations.append((owner, remaining, 0.))
        if self.enabled and self.retain_details:
            self.rows.append(dict(bar=int(bar),order_id=order_id,symbol=self.symbols[symbol],
                strategy_id=owner,quantity=float(delta),price=float(price),fee=float(fee),
                allocations=tuple(allocations)))
        self.fill_count += 1

    def funding(self, *, symbol, cost):
        active = [(k, lot) for k, lot in self.lots.items() if k[1] == symbol and lot.quantity]
        total = sum(lot.quantity for _, lot in active)
        if not total:
            if cost:
                raise ValueError('funding cost without owned entitlement')
            return
        assigned = 0.
        updates = []
        for index, (_, lot) in enumerate(active):
            amount = cost - assigned if index == len(active)-1 else cost * lot.quantity / total
            updated = lot.funding + amount
            assigned += amount
            if not math.isfinite(updated) or not math.isfinite(assigned):
                raise ValueError("owned funding arithmetic overflow")
            updates.append((lot, updated))
        for lot, updated in updates:
            lot.funding = updated

    def terminate(self, prices, pre_equity):
        """Non-fill termination stays distinct from a realized exit fill."""
        active = [(k, lot) for k, lot in self.lots.items() if lot.quantity]
        weights = [abs(lot.quantity * prices[k[1]] * self.multipliers[k[1]]) for k, lot in active]
        total = sum(weights)
        if not total:
            lot = self.lots.setdefault((ACCOUNT_OWNER,0),_OwnedInventory())
            lot.adjustment -= pre_equity
            return
        assigned = 0.
        for index, ((key,lot), weight) in enumerate(zip(active,weights)):
            lot.terminated_mtm += mark_cost(lot.quantity, lot.basis, lot.remainder, prices[key[1]], self.multipliers[key[1]])
            amount = -pre_equity-assigned if index == len(active)-1 else -pre_equity*weight/total
            lot.adjustment += amount
            assigned += amount
            lot.quantity = lot.basis = lot.remainder = 0.

    def positions(self):
        result = {}
        for (owner,symbol),lot in self.lots.items():
            result.setdefault(owner,{})[self.symbols[symbol]] = lot.quantity
        return result

    def observe_currency_rounding(self, *, symbol, amount):
        """Apply only independently validated native fill/mark quantization."""
        if not 0 <= symbol < len(self.symbols) or not math.isfinite(amount):
            raise ValueError('finite aligned currency quantization required')
        previous=self.currency_rounding.get(symbol,0.)
        if amount or previous:
            lot=self.lots.setdefault((ACCOUNT_OWNER,symbol),_OwnedInventory())
            lot.adjustment += amount-previous
        self.currency_rounding[symbol]=amount

    def context_view(self,*,prices,account_positions,account_pnl):
        result={}
        for row in self.snapshot(prices=prices,account_positions=account_positions,
                                 account_pnl=account_pnl,include_details=False,include_marks=False)['rows']:
            result.setdefault(row['strategy_id'],{})[row['symbol']]=dict(row)
        return result

    def record(self, *, bar, prices, account_positions, account_pnl):
        if not self.enabled or not self.retain_details:
            return
        if len(self.marks)>=self.limit and (not self.marks or self.marks[-1]['bar']!=bar):
            raise ValueError('strategy inventory mark capacity exceeded')
        snapshot=self.snapshot(prices=prices,account_positions=account_positions,
            account_pnl=account_pnl,include_details=False,include_marks=False)
        row=dict(bar=int(bar),rows=snapshot['rows'],total_net_pnl=snapshot['total_net_pnl'])
        if self.marks and self.marks[-1]['bar']==bar:self.marks[-1]=row
        else:self.marks.append(row)

    def snapshot(self, *, prices, account_positions, account_pnl, include_details=True, include_marks=True):
        rows = []
        for (owner,symbol),lot in self.lots.items():
            unrealized = mark_cost(lot.quantity, lot.basis, lot.remainder, prices[symbol], self.multipliers[symbol])
            pnl = lot.realized+unrealized+lot.terminated_mtm-lot.fees-lot.funding+lot.adjustment
            rows.append(dict(strategy_id=owner,symbol=self.symbols[symbol],quantity=lot.quantity,
                average_entry_price=lot.basis,realized_pnl=lot.realized,unrealized_pnl=unrealized,
                fees=lot.fees,funding=lot.funding,terminated_mtm=lot.terminated_mtm,
                adjustment=lot.adjustment,net_pnl=pnl))
        quantities = [sum(lot.quantity for (_,j),lot in self.lots.items() if j==i) for i in range(len(self.symbols))]
        for symbol,(actual,expected) in enumerate(zip(quantities,account_positions)):
            scale=max(self.quantity_scales[symbol],abs(actual),abs(expected))
            step=0.0 if self.quantity_steps is None else self.quantity_steps[symbol]
            tolerance=max(8*math.ulp(scale) if scale else 0.0,step*1e-8)
            if not math.isclose(actual,expected,rel_tol=0.0,abs_tol=tolerance):
                raise ValueError('owned strategy quantity does not reconcile to account')
        pnl = math.fsum(row['net_pnl'] for row in rows)
        if not math.isclose(pnl,account_pnl,rel_tol=1e-10,abs_tol=1e-9):
            raise ValueError('owned strategy PnL does not reconcile to account NAV')
        return dict(schema='strategy-inventory-result-v1',account_model='NETTING',
            netting_policy='command_owner_first_then_owner_insertion_order',
            reduce_only_policy='command_owner_inventory_only',fee_owner='command_strategy',
            funding_owner='actual_entitled_inventory',basis='owner_actual_entry_vwap',
            realized_basis_bridge='owner_realization_plus_owner_unrealized_reconciles_account_total',
            native_currency_rounding=tuple((self.symbols[symbol],amount) for symbol,amount in self.currency_rounding.items()),
            rows=tuple(rows),fills=tuple(dict(row) for row in self.rows) if include_details else (),fill_count=self.fill_count,
            marks=tuple(dict(row,rows=tuple(dict(item) for item in row['rows'])) for row in self.marks) if include_marks else (),
            detail_start_fill=self.activation_fill_count,
            total_net_pnl=pnl,account_pnl=float(account_pnl),quantity_reconciled=True,pnl_reconciled=True)
