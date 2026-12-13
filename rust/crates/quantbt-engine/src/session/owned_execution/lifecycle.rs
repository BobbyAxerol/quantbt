//! Native owner policy at actual command/fill frontiers; no second account.
use super::state::OwnedCycleV1;
use super::*;
use crate::session::*;

impl FullSession {
    fn owned_target_units(
        &self,
        target: &OwnedTargetV1,
        symbol: usize,
        bar: usize,
    ) -> Result<f64, String> {
        let mut value = target.value;
        if target.basis == TargetBasisV1::Weight {
            value *= self.equity;
        }
        if target.basis != TargetBasisV1::Units {
            value /= self.valuation_price(bar, symbol) * self.contract_sizes[symbol];
        }
        let step = self.owned_execution.as_ref().unwrap().quantity_steps()[symbol];
        if step > 0.0 {
            value = capacity_quantity_floor_v2(value.abs(), step)?.copysign(value);
        }
        if !value.is_finite() {
            return Err("native target sizing arithmetic overflow".to_owned());
        }
        Ok(value)
    }

    fn owned_target_reduces(desired: f64, current: f64) -> bool {
        desired == 0.0
            || (current != 0.0
                && desired.signum() == current.signum()
                && desired.abs() <= current.abs())
    }

    fn owned_meta(&self, source: i64) -> Option<OwnedCommandPolicyV1> {
        self.owned_execution.as_ref()?.metadata(source).cloned()
    }

    fn owned_actor(&self, source: i64) -> i64 {
        self.owned_execution
            .as_ref()
            .map_or(ACCOUNT_OWNER_V1, |s| s.owner_of(source))
    }

    fn owned_live(&self) -> Vec<(OrderHandle, OrderState)> {
        self.lifecycle_indexes
            .live_priority_iter()
            .filter_map(|h| self.orders.get(h).copied().map(|o| (h, o)))
            .collect()
    }

    pub(in crate::session) fn owned_supersede_targets(
        &mut self,
        codes: &[i64],
        count: usize,
        sink: &mut DetailSink<'_>,
    ) -> Result<(bool, i64), String> {
        let mut found = false;
        let mut canceled = 0;
        for index in 0..count {
            let code = &codes[index * CODE_WIDTH..(index + 1) * CODE_WIDTH];
            let Some(meta) = self.owned_meta(code[12]).filter(|m| m.target.is_some()) else {
                continue;
            };
            found = true;
            for (handle, order) in self.owned_live() {
                if !order.reduce_only() && self.owned_same(&order, meta.owner, code[1] as usize) {
                    canceled += self.owned_cancel_handle(handle, sink)?;
                }
            }
        }
        Ok((found, canceled))
    }

    fn owned_same(&self, order: &OrderState, owner: i64, symbol: usize) -> bool {
        order.symbol as usize == symbol && self.owned_actor(order.command_index) == owner
    }

    pub(in crate::session) fn owned_managed(&self, order: &OrderState) -> bool {
        self.owned_meta(order.command_index).is_some_and(|m| {
            m.protection.is_some()
                && matches!(
                    m.role,
                    OwnedOrderRoleV1::TakeProfit | OwnedOrderRoleV1::StopLoss
                )
        })
    }

    fn owned_stop_armed(&self, owner: i64, symbol: usize) -> bool {
        self.lifecycle_indexes.live_priority_iter().any(|handle| {
            self.orders.get(handle).is_some_and(|order| {
                order.trigger_armed
                    && self.owned_same(order, owner, symbol)
                    && self
                        .owned_meta(order.command_index)
                        .is_some_and(|m| m.role == OwnedOrderRoleV1::StopLoss)
            })
        })
    }

    pub(in crate::session) fn owned_command_reject(&self, code: &[i64]) -> i64 {
        if self.capacity_closeout_latched_v2() {
            return super::super::chronology::REJECT_LATCHED_LIQUIDATION_V2;
        }
        let Some(state) = &self.owned_execution else {
            return 0;
        };
        let actor = state.owner_of(code[12]);
        let action = code[0];
        let meta = state.metadata(code[12]);
        if matches!(action, ACTION_CANCEL | ACTION_REPLACE | ACTION_AMEND) {
            if let Some(handle) = self.find_pending(code[7]) {
                let target = self.orders.get(handle).unwrap();
                if state.book.enabled && state.owner_of(target.command_index) != actor {
                    return 11;
                }
                if !state.cycles.is_empty() && self.owned_managed(target) {
                    let Some(policy) = meta.and_then(|m| m.protection.as_ref()) else {
                        return 12;
                    };
                    if action != ACTION_AMEND || code[1] != i64::from(target.symbol) {
                        return 12;
                    }
                    // The policy covers both legs. An amendment addressed to
                    // the TP cannot withdraw a stop already converted to market.
                    if policy.stop_loss_pct.is_none()
                        && self.owned_stop_armed(actor, target.symbol as usize)
                    {
                        return 12;
                    }
                    if !state.cycles.iter().any(|c| {
                        c.owner == actor
                            && c.symbol == target.symbol as usize
                            && c.groups.contains(&code[9])
                    }) {
                        return 12;
                    }
                } else if action == ACTION_AMEND && meta.is_some_and(|m| m.protection.is_some()) {
                    return 12;
                }
            } else if action == ACTION_AMEND && meta.is_some_and(|m| m.protection.is_some()) {
                return 12;
            }
        }
        if !matches!(action, ACTION_PLACE | ACTION_REPLACE) {
            return 0;
        }
        if code[1] < 0 || code[1] >= self.market.n_symbols as i64 {
            return 0;
        }
        let symbol = code[1] as usize;
        let group = code[9];
        if state.closed_groups.contains(&(symbol, actor, group)) {
            return 9;
        }
        if state.book.enabled {
            for id in [code[6], code[8]] {
                if id >= 0
                    && state
                        .alias_owners
                        .get(&id)
                        .is_some_and(|owner| *owner != actor)
                {
                    return 11;
                }
                if let Some(handle) = self.find_pending(id)
                    && state.owner_of(self.orders.get(handle).unwrap().command_index) != actor
                {
                    return 11;
                }
            }
        }
        if state.cycles.iter().any(|c| {
            c.symbol == symbol
                && c.exclusive_symbol
                && (c.owner != actor || !c.groups.contains(&group))
        }) {
            return 10;
        }
        let Some(meta) = meta else {
            return 0;
        };
        match meta.role {
            OwnedOrderRoleV1::Entry if code[5] != 0 => return 12,
            OwnedOrderRoleV1::TakeProfit | OwnedOrderRoleV1::StopLoss => {
                let expected = if meta.role == OwnedOrderRoleV1::TakeProfit {
                    ORDER_LIMIT
                } else {
                    ORDER_STOP_MARKET
                };
                if code[5] == 0
                    || code[3] != expected
                    || code[4] != TIF_GTC
                    || code[8] < 0
                    || code[11] != ACTIVATION_ON_PARENT_FIRST_FILL
                    || !meta.close_group_on_flat
                {
                    return 12;
                }
            }
            OwnedOrderRoleV1::Target
                if (action != ACTION_PLACE
                    || code[5] != 0
                    || code[8] >= 0
                    || !matches!(code[3], ORDER_MARKET | ORDER_LIMIT)
                    || (code[3] == ORDER_LIMIT)
                        != meta
                            .target
                            .as_ref()
                            .is_some_and(|t| t.limit_offset_pct.is_some())) =>
            {
                return 12;
            }
            _ => {}
        }
        if meta.close_group_on_flat && (code[5] == 0 || group < 0) {
            return 12;
        }
        let Some(policy) = &meta.protection else {
            return 0;
        };
        if group < 0 || (meta.target.is_some() && actor == ACCOUNT_OWNER_V1) {
            return 12;
        }
        let quantity = state.book.quantity(actor, symbol);
        if meta.exclusive_symbol
            && self.positions[symbol] != 0.0
            && !state.cycles.iter().any(|c| {
                c.symbol == symbol
                    && c.owner == actor
                    && c.exclusive_symbol
                    && c.groups.contains(&group)
            })
        {
            return 10;
        }
        let lease = state
            .cycles
            .iter()
            .find(|c| c.owner == actor && c.symbol == symbol);
        let reducing = code[5] != 0;
        if let Some(lease) = lease {
            if lease.policy != *policy {
                return 12;
            }
            if lease.closing && !reducing {
                let Some(target) = &meta.target else {
                    return 12;
                };
                let Some(bar) = state.capacity_bar else {
                    return 12;
                };
                if !self
                    .owned_target_units(target, symbol, bar)
                    .is_ok_and(|v| Self::owned_target_reduces(v, quantity))
                {
                    return 12;
                }
            }
            if reducing {
                if self
                    .parent_outcomes
                    .lookup(code[8])
                    .is_none_or(|p| p.terminal && !p.ever_filled)
                {
                    return 12;
                }
            } else if quantity != 0.0
                && quantity.signum() != code[2] as f64
                && !policy.allow_reversal
            {
                return 12;
            }
        } else if reducing
            || (quantity != 0.0 && !policy.adopt_inventory)
            || (quantity != 0.0 && quantity.signum() != code[2] as f64 && !policy.allow_reversal)
        {
            return 12;
        }
        0
    }

    pub(in crate::session) fn owned_accept_order(
        &mut self,
        handle: OrderHandle,
        aliases: &[i64],
    ) -> Result<(), String> {
        let Some(order) = self.orders.get(handle).copied() else {
            return Err("native owned acceptance lost order".to_owned());
        };
        let Some(state) = &mut self.owned_execution else {
            return Ok(());
        };
        let meta = state.metadata(order.command_index).cloned();
        let owner = state.owner_of(order.command_index);
        if state.book.enabled || meta.is_some() {
            state.bind_alias(order.order_id, owner)?;
            for alias in aliases {
                state.bind_alias(*alias, owner)?;
            }
        }
        let Some(meta) = meta else {
            return Ok(());
        };
        let Some(policy) = meta.protection else {
            return Ok(());
        };
        let symbol = order.symbol as usize;
        let index = if let Some(i) = state
            .cycles
            .iter()
            .position(|c| c.owner == owner && c.symbol == symbol)
        {
            i
        } else {
            let quantity = state.book.quantity(owner, symbol);
            state.cycles.push(OwnedCycleV1 {
                owner,
                symbol,
                policy,
                sign: if quantity == 0.0 {
                    order.side
                } else {
                    quantity.signum() as i8
                },
                groups: Vec::new(),
                entered: quantity != 0.0,
                closing: false,
                exclusive_symbol: meta.exclusive_symbol,
            });
            state.cycles.len() - 1
        };
        if !state.cycles[index].groups.contains(&order.group_id) {
            state.cycles[index].groups.push(order.group_id);
        }
        Ok(())
    }

    fn owned_cancel_handle(
        &mut self,
        handle: OrderHandle,
        sink: &mut DetailSink<'_>,
    ) -> Result<i64, String> {
        let Some(order) = self.orders.get(handle).copied() else {
            return Ok(0);
        };
        if self
            .release_order_observed(
                handle,
                STATUS_CANCELED,
                EVENT_CANCEL,
                0.0,
                0,
                chronology::counts(sink),
            )?
            .is_none()
        {
            return Ok(0);
        }
        Self::add_event(
            sink,
            EVENT_CANCEL,
            STATUS_CANCELED,
            order.order_id,
            -1,
            i64::from(order.symbol),
        );
        Ok(1)
    }

    pub(in crate::session) fn owned_policy_amend(
        &mut self,
        code: &[i64],
        sink: &mut DetailSink<'_>,
    ) -> Result<bool, String> {
        if code[0] != ACTION_AMEND {
            return Ok(false);
        }
        let Some(meta) = self.owned_meta(code[12]) else {
            return Ok(false);
        };
        let Some(policy) = meta.protection else {
            return Ok(false);
        };
        let handle = self
            .find_pending(code[7])
            .ok_or_else(|| "validated owned policy target disappeared".to_owned())?;
        let target = *self.orders.get(handle).unwrap();
        let state = self.owned_execution.as_mut().unwrap();
        let lease = state
            .cycles
            .iter_mut()
            .find(|c| c.owner == meta.owner && c.symbol == target.symbol as usize)
            .ok_or_else(|| "validated native policy lease disappeared".to_owned())?;
        lease.policy = policy;
        self.record_chronological_order_handle(handle, chronology::counts(sink), EVENT_AMEND);
        Self::add_event(
            sink,
            EVENT_AMEND,
            STATUS_FILLED,
            code[6],
            target.order_id,
            i64::from(target.symbol),
        );
        Ok(true)
    }

    pub(in crate::session) fn owned_cancel_all_allows(
        &self,
        source: i64,
        order: &OrderState,
    ) -> bool {
        let Some(state) = &self.owned_execution else {
            return true;
        };
        let actor = state.owner_of(source);
        let owner = state.owner_of(order.command_index);
        if actor != ACCOUNT_OWNER_V1 && actor != owner {
            return false;
        }
        !(self.owned_managed(order)
            && state
                .cycles
                .iter()
                .any(|c| c.owner == owner && c.symbol == order.symbol as usize)
            && state.book.quantity(owner, order.symbol as usize) != 0.0)
    }

    pub(in crate::session) fn owned_oco_allows(&self, source: i64, sibling: &OrderState) -> bool {
        self.owned_execution.as_ref().is_none_or(|s| {
            !s.book.enabled || s.owner_of(source) == s.owner_of(sibling.command_index)
        })
    }

    pub(in crate::session) fn owned_ready_to_fill(&self, order: &OrderState) -> bool {
        let Some(meta) = self.owned_meta(order.command_index) else {
            return true;
        };
        let Some(policy) = meta.protection else {
            return true;
        };
        if order.reduce_only() {
            return true;
        }
        let mut tp = false;
        let mut sl = false;
        for (_, child) in self.owned_live() {
            if !self.owned_same(&child, meta.owner, order.symbol as usize)
                || !self.owned_managed(&child)
            {
                continue;
            }
            let eligible = child.parent_id == order.order_id
                || policy.adopt_inventory
                || self
                    .parent_outcomes
                    .lookup(child.parent_id)
                    .is_some_and(|p| p.ever_filled);
            if eligible {
                if self.owned_meta(child.command_index).unwrap().role
                    == OwnedOrderRoleV1::TakeProfit
                {
                    tp = true;
                } else {
                    sl = true;
                }
            }
        }
        (policy.take_profit_pct.is_none() || tp) && (policy.stop_loss_pct.is_none() || sl)
    }

    pub(in crate::session) fn owned_entries_stop(
        &mut self,
        order: &OrderState,
        sink: &mut DetailSink<'_>,
    ) -> Result<i64, String> {
        let owner = self.owned_actor(order.command_index);
        let symbol = order.symbol as usize;
        let Some(state) = &mut self.owned_execution else {
            return Ok(0);
        };
        let Some(lease) = state
            .cycles
            .iter_mut()
            .find(|c| c.owner == owner && c.symbol == symbol)
        else {
            return Ok(0);
        };
        lease.closing = true;
        let mut canceled = 0;
        for (handle, other) in self.owned_live() {
            if !other.reduce_only() && self.owned_same(&other, owner, symbol) {
                canceled += self.owned_cancel_handle(handle, sink)?;
            }
        }
        Ok(canceled)
    }

    fn continuing_reversal(
        &self,
        lease: &OwnedCycleV1,
        filled: Option<&OrderState>,
    ) -> Option<OrderState> {
        let fill = filled?;
        if !lease.policy.allow_reversal
            || lease.closing
            || lease.groups.len() < 2
            || !self.owned_same(fill, lease.owner, lease.symbol)
            || fill.reduce_only()
            || fill.side == lease.sign
            || !matches!(i64::from(fill.tif), TIF_GTC | TIF_GTD)
            || self.owned_meta(fill.command_index)?.protection.is_none()
        {
            return None;
        }
        let live = self.orders.get(self.find_pending(fill.order_id)?)?;
        if live.qty <= 0.0 || live.command_index != fill.command_index {
            return None;
        }
        let mut legs = 0;
        for (_, child) in self.owned_live() {
            if child.group_id == fill.group_id
                && self.owned_same(&child, lease.owner, lease.symbol)
                && self.owned_managed(&child)
            {
                if child.parent_id != fill.order_id {
                    return None;
                }
                legs += 1;
            }
        }
        (legs == 2).then_some(*live)
    }

    pub(in crate::session) fn owned_synchronize(
        &mut self,
        sink: &mut DetailSink<'_>,
    ) -> Result<i64, String> {
        self.owned_sync_after(sink, None)
    }

    fn owned_sync_after(
        &mut self,
        sink: &mut DetailSink<'_>,
        filled: Option<&OrderState>,
    ) -> Result<i64, String> {
        if self.owned_execution.is_none() {
            return Ok(0);
        }
        let mut canceled = 0;
        loop {
            let mut changed = false;
            for (handle, order) in self.owned_live() {
                if order.waiting_parent
                    && self
                        .owned_meta(order.command_index)
                        .is_some_and(|m| m.protection.is_some())
                    && self
                        .parent_outcomes
                        .lookup(order.parent_id)
                        .is_some_and(|p| p.terminal && !p.ever_filled)
                {
                    canceled += self.owned_cancel_handle(handle, sink)?;
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
        let leases = self.owned_execution.as_ref().unwrap().cycles.clone();
        for mut lease in leases {
            let quantity = self
                .owned_execution
                .as_ref()
                .unwrap()
                .book
                .quantity(lease.owner, lease.symbol);
            if quantity == 0.0 {
                if lease.entered {
                    // A partial reversal can close the old book exactly.
                    // Preserve only that live parent and its own two legs.
                    let next = self.continuing_reversal(&lease, filled);
                    for (handle, order) in self.owned_live() {
                        if self.owned_same(&order, lease.owner, lease.symbol) {
                            if let Some(parent) = next {
                                if order.order_id == parent.order_id {
                                    continue;
                                }
                                if order.parent_id == parent.order_id && self.owned_managed(&order)
                                {
                                    let child = self.orders.get_mut(handle).unwrap();
                                    child.active = false;
                                    child.policy_disabled = true;
                                    self.lifecycle_indexes.set_activation(handle, false, false);
                                    continue;
                                }
                            }
                            if !lease.groups.contains(&order.group_id) {
                                lease.groups.push(order.group_id);
                            }
                            canceled += self.owned_cancel_handle(handle, sink)?;
                        }
                    }
                    let state = self.owned_execution.as_mut().unwrap();
                    for group in &lease.groups {
                        if next.is_some_and(|parent| parent.group_id == *group) {
                            continue;
                        }
                        state.close_group(lease.symbol, lease.owner, *group)?;
                    }
                    state
                        .cycles
                        .retain(|c| c.owner != lease.owner || c.symbol != lease.symbol);
                    if let Some(parent) = next {
                        lease.groups = vec![parent.group_id];
                        lease.entered = false;
                        lease.sign = parent.side;
                        state.cycles.push(lease);
                    }
                } else {
                    let mut pending = false;
                    for (handle, order) in self.owned_live() {
                        if !self.owned_same(&order, lease.owner, lease.symbol) {
                            continue;
                        }
                        if !order.reduce_only() {
                            pending = true;
                        } else if (order.policy_disabled || order.waiting_parent)
                            && self.owned_managed(&order)
                            && self.find_pending(order.parent_id).is_none()
                        {
                            canceled += self.owned_cancel_handle(handle, sink)?;
                        }
                    }
                    if !pending {
                        self.owned_execution
                            .as_mut()
                            .unwrap()
                            .cycles
                            .retain(|c| c.owner != lease.owner || c.symbol != lease.symbol);
                    }
                }
                continue;
            }
            let sign = quantity.signum() as i8;
            if sign != lease.sign {
                for (handle, order) in self.owned_live() {
                    if self.owned_same(&order, lease.owner, lease.symbol)
                        && !order.reduce_only()
                        && order.side != sign
                        && self
                            .owned_meta(order.command_index)
                            .is_some_and(|m| m.protection.is_some())
                    {
                        canceled += self.owned_cancel_handle(handle, sink)?;
                    }
                }
            }
            if let Some(actual) = self
                .owned_execution
                .as_mut()
                .unwrap()
                .cycles
                .iter_mut()
                .find(|c| c.owner == lease.owner && c.symbol == lease.symbol)
            {
                actual.entered = true;
                actual.sign = sign;
            }
            let basis = self
                .owned_execution
                .as_ref()
                .unwrap()
                .book
                .basis(lease.owner, lease.symbol);
            // A triggered market stop owns the remaining lots through a
            // rebound. Keep the TP handle for whole-policy amendments.
            let stop_armed = self.owned_stop_armed(lease.owner, lease.symbol);
            for (handle, order) in self.owned_live() {
                if !self.owned_same(&order, lease.owner, lease.symbol)
                    || !self.owned_managed(&order)
                {
                    continue;
                }
                let eligible = lease.policy.adopt_inventory
                    || self
                        .parent_outcomes
                        .lookup(order.parent_id)
                        .is_some_and(|p| p.ever_filled);
                let tp = self.owned_meta(order.command_index).unwrap().role
                    == OwnedOrderRoleV1::TakeProfit;
                let pct = if tp {
                    lease.policy.take_profit_pct.filter(|_| !stop_armed)
                } else {
                    lease.policy.stop_loss_pct
                };
                let price = if let Some(pct) = pct {
                    let direction = if tp { sign } else { -sign };
                    let price = offset_price(basis, f64::from(direction) * pct, true);
                    if !price.is_finite() || price <= 0.0 {
                        return Err("native owned protection price arithmetic overflow".to_owned());
                    }
                    price
                } else {
                    if tp { order.price } else { order.trigger }
                };
                let old = (
                    order.qty,
                    order.price,
                    order.trigger,
                    order.active,
                    order.waiting_parent,
                    order.policy_disabled,
                    order.side,
                );
                let actual = self.orders.get_mut(handle).unwrap();
                actual.qty = quantity.abs();
                actual.waiting_parent = !eligible;
                actual.policy_disabled = eligible && pct.is_none();
                actual.active = eligible && pct.is_some();
                actual.side = -sign;
                if pct.is_some() {
                    if tp {
                        actual.price = price;
                    } else {
                        actual.trigger = price;
                    }
                }
                let new = (
                    actual.qty,
                    actual.price,
                    actual.trigger,
                    actual.active,
                    actual.waiting_parent,
                    actual.policy_disabled,
                    actual.side,
                );
                self.lifecycle_indexes
                    .set_activation(handle, eligible && pct.is_some(), !eligible);
                if old != new {
                    self.record_chronological_order_handle(
                        handle,
                        chronology::counts(sink),
                        EVENT_AMEND,
                    );
                    Self::add_event(
                        sink,
                        EVENT_AMEND,
                        STATUS_PENDING,
                        order.order_id,
                        -1,
                        i64::from(order.symbol),
                    );
                }
            }
        }
        Ok(canceled)
    }

    pub(in crate::session) fn owned_after_fill(
        &mut self,
        order: &OrderState,
        sink: &mut DetailSink<'_>,
    ) -> Result<i64, String> {
        let mut canceled = 0;
        if self.owned_managed(order) {
            let owner = self.owned_actor(order.command_index);
            let stop =
                self.owned_meta(order.command_index).unwrap().role == OwnedOrderRoleV1::StopLoss;
            let close = stop
                || self
                    .owned_execution
                    .as_ref()
                    .unwrap()
                    .cycles
                    .iter()
                    .find(|c| c.owner == owner && c.symbol == order.symbol as usize)
                    .is_some_and(|c| !c.policy.refill_after_partial_tp);
            if close {
                canceled += self.owned_entries_stop(order, sink)?;
            }
        }
        if self
            .owned_meta(order.command_index)
            .is_some_and(|m| m.close_group_on_flat)
        {
            let owner = self.owned_actor(order.command_index);
            let symbol = order.symbol as usize;
            if self.owned_reduction_position(order, self.positions[symbol]) == 0.0 {
                for (handle, other) in self.owned_live() {
                    if other.group_id == order.group_id && self.owned_same(&other, owner, symbol) {
                        canceled += self.owned_cancel_handle(handle, sink)?;
                    }
                }
                self.owned_execution.as_mut().unwrap().close_group(
                    symbol,
                    owner,
                    order.group_id,
                )?;
            }
        }
        canceled += self.owned_sync_after(sink, Some(order))?;
        Ok(canceled)
    }

    pub(in crate::session) fn owned_keep_oco_after_partial(&self, order: &OrderState) -> bool {
        self.owned_managed(order)
            && self.owned_reduction_position(order, self.positions[order.symbol as usize]) != 0.0
    }

    pub(in crate::session) fn owned_resolve_target(
        &mut self,
        bar: usize,
        handle: OrderHandle,
        sink: &mut DetailSink<'_>,
    ) -> Result<bool, String> {
        let order = *self
            .orders
            .get(handle)
            .ok_or_else(|| "native target handle missing".to_owned())?;
        let Some(meta) = self.owned_meta(order.command_index) else {
            return Ok(true);
        };
        let Some(target) = meta.target else {
            return Ok(true);
        };
        let symbol = order.symbol as usize;
        let price = self.valuation_price(bar, symbol);
        let state = self.owned_execution.as_ref().unwrap();
        let current = state.book.quantity(meta.owner, symbol);
        let step = state.quantity_steps()[symbol];
        let closing = state
            .cycles
            .iter()
            .any(|c| c.owner == meta.owner && c.symbol == symbol && c.closing);
        let first = order.target_units.is_none();
        let desired = if let Some(value) = order.target_units {
            value
        } else {
            self.owned_target_units(&target, symbol, bar)?
        };
        if closing && !Self::owned_target_reduces(desired, current) {
            self.owned_cancel_handle(handle, sink)?;
            return Ok(false);
        }
        if first {
            self.owned_execution
                .as_mut()
                .unwrap()
                .record_target(OwnedTargetResolutionV1 {
                    source_index: order.command_index,
                    bar,
                    owner: meta.owner,
                    symbol,
                    desired_units: desired,
                    valuation_price: price,
                    account_equity: self.equity,
                    actual_owner_units: current,
                })?;
            self.orders.get_mut(handle).unwrap().target_units = Some(desired);
        }
        // Opposite owner targets must first net all opposing lots. Zero
        // targets and same-side reductions only address this owner's book.
        let physical = self.positions[symbol];
        let origin = if (physical > 0.0 && desired < 0.0) || (physical < 0.0 && desired > 0.0) {
            physical
        } else {
            current
        };
        // Both endpoints are already on the lot grid. Subtracting raw
        // floats can leave the journal request smaller than its own fill.
        let delta = if step > 0.0 {
            let lots = (desired / step).round_ties_even() - (origin / step).round_ties_even();
            if lots.abs() > 9_007_199_254_740_991.0 {
                return Err("target delta exceeds exact lot count".to_owned());
            }
            lots * step
        } else {
            desired - origin
        };
        if !delta.is_finite() {
            return Err("native target delta overflow".to_owned());
        }
        if delta == 0.0 {
            self.owned_cancel_handle(handle, sink)?;
            return Ok(false);
        }
        let actual = self.orders.get_mut(handle).unwrap();
        actual.qty = delta.abs();
        actual.side = if delta > 0.0 { 1 } else { -1 };
        if closing {
            actual.flags |= FLAG_REDUCE_ONLY;
        }
        if first && let Some(offset) = target.limit_offset_pct {
            actual.price = target_limit_price_v1(price, actual.side, offset)?;
        }
        self.record_chronological_order_handle(handle, chronology::counts(sink), EVENT_AMEND);
        Self::add_event(
            sink,
            EVENT_AMEND,
            STATUS_PENDING,
            order.order_id,
            -1,
            i64::from(order.symbol),
        );
        Ok(true)
    }
}
