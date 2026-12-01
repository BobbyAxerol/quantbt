//! Native order authority owned by the predecessor at a detached cut.
use crate::{
    account::{carry::*, native_currency::*},
    checkpoint_codec,
    orders::{IndexOrderState, execution_v1::*, lifecycle_v1::{LifecycleV1, PendingActionV1, ReportModeV1}},
    session::causal_clock::EventTimesV1,
};
use quantbt_domain::ids::{ExternalOrderId, SymbolId, TimestampNs};
use std::collections::{BTreeMap, BTreeSet};

const MAX_BYTES: usize = 2 * 1024 * 1024;

pub(super) fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("working orders differ from the sealed predecessor")
}

fn command_order(command: &OrderCommandV1) -> u64 {
    match &command.kind {
        OrderCommandKindV1::Place(place) => place.order_id,
        OrderCommandKindV1::Cancel { order_id } | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
    }
}

fn future_order(event: &CarryEventV1) -> Option<u64> {
    match &event.action {
        CarryActionV1::Order(OrderActionV1::CommandArrival(command)) => Some(command_order(command)),
        CarryActionV1::Order(OrderActionV1::Expire { order_id }) => Some(*order_id),
        _ => None,
    }
}

impl WorkingOrderHandoffV1 {
    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        Self::decode_history(bytes, false)
    }

    pub fn decode_history(bytes: &[u8], permit_terminal: bool) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES { return Err(FinancialErrorV1::Capacity); }
        let value: Self = checkpoint_codec::decode(bytes).map_err(|_| invalid())?;
        value.validate()?;
        if !permit_terminal && value.working_ids().next().is_none() {
            return Err(invalid());
        }
        Ok(value)
    }

    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = checkpoint_codec::encode(self).ok()?;
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn working_ids(&self) -> impl Iterator<Item = u64> + '_ {
        self.orders.iter().filter(|row| can_own_arrival(row.lifecycle.lifecycle())).map(|row| row.place.order_id)
    }

    pub fn report_mode(&self) -> Option<ReportModeV1> {
        self.orders.first().map(|row| row.lifecycle.report_mode())
    }

    pub fn matches_opening_reservations(&self, opening: &FinancialStateV1) -> bool {
        self.reservations.iter().eq(opening.reservations.values())
    }

    pub fn scheduled_owners(&self) -> Vec<(u64, u64, u32)> {
        let owners: BTreeMap<_, _> = self.orders.iter().map(|row| (row.place.order_id, row.place.account.0)).collect();
        self.scheduled.iter().filter_map(|row| {
            let order = future_order(row)?;
            Some((row.event_id, order, *owners.get(&order)?))
        }).collect()
    }

    pub(super) fn validate(&self) -> FinancialResult<()> {
        self.validate_book(None)
    }

    pub(super) fn validate_book(&self, modeled_pending: Option<&BTreeSet<u64>>) -> FinancialResult<()> {
        let working: BTreeSet<_> = self.orders.iter().filter(|row| row.lifecycle.lifecycle().is_working())
            .map(|row| row.place.order_id).collect();
        let modeled = modeled_pending.is_some();
        if self.orders.is_empty() || self.orders.len() > 4096 || self.commands.len() > 4096 || self.scheduled.len() > 4096
            || !(1 << 61..1 << 62).contains(&self.next_operation) {
            return Err(invalid());
        }
        let awaiting_first_feedback = self.orders.iter().all(|row| row.lifecycle.lifecycle() == LifecycleV1::Submitted);
        self.feedback.validate_context(&working, awaiting_first_feedback)?;
        let mut order_ids = BTreeSet::new();
        let mut commands = BTreeMap::new();
        for row in &self.commands {
            if row.requested_at > self.feedback.observed_at || commands.insert(row.command.command_id, row).is_some() {
                return Err(invalid());
            }
        }
        let reservations: BTreeMap<_, _> = self.reservations.iter().map(|row| (row.id, row)).collect();
        let mut reserve_ids = BTreeSet::new();
        let mut actions = BTreeMap::new();
        for row in &self.orders {
            row.lifecycle.validate_checkpoint().map_err(|_| invalid())?;
            row.lifecycle.validate_cumulative_restatements().map_err(|_| invalid())?;
            let lifecycle = row.lifecycle.lifecycle();
            let pending_place = lifecycle == LifecycleV1::Submitted && row.actual_fill_lots == 0
                && row.reservation_id.is_none()
                && matches!(row.lifecycle.pending_action(), Some(PendingActionV1::Submit(id))
                    if row.last_command_id == id.0
                        && commands.get(&id.0).is_some_and(|submission|
                            submission.early_rejection.is_none()
                            && matches!(&submission.command.kind, OrderCommandKindV1::Place(place) if place == &row.place)));
            if !order_ids.insert(row.place.order_id) || row.place.order_id > i64::MAX as u64
                || Some(row.lifecycle.report_mode()) != self.report_mode()
                || (!modeled && !row.place.reduce_only) || !matches!(row.place.demand, OrderDemandV1::Lots(_))
                || row.quote_budget.is_some() || row.sequence >= self.next_priority
                || row.lifecycle.order_id().0 != row.place.order_id || row.lifecycle.task_id().0 != row.place.task_id
                || !(lifecycle.is_working() || matches!(lifecycle, LifecycleV1::Terminal(_)) || pending_place) {
                return Err(invalid());
            }
            if let Some(reserve) = row.reservation_id {
                let value = reservations.get(&reserve).ok_or_else(invalid)?;
                if !row.lifecycle.lifecycle().is_working() || !reserve_ids.insert(reserve)
                    || value.account != row.place.account || value.parent_id != row.place.task_id || value.package_id != 0 {
                    return Err(invalid());
                }
            }
            if let Some(command) = row.lifecycle.pending_command() {
                if actions.insert(command.id.0, row.place.order_id).is_some() { return Err(invalid()); }
            }
        }
        if reserve_ids.len() != self.reservations.len() || reservations.len() != self.reservations.len() {
            return Err(invalid());
        }
        let mut events = BTreeSet::new();
        let live: BTreeSet<_> = self.working_ids().collect();
        for row in &self.scheduled {
            if !events.insert(row.event_id) || row.available_at <= self.feedback.observed_at
                || !row.fees.is_empty() {
                return Err(invalid());
            }
            match &row.action {
                CarryActionV1::Order(OrderActionV1::CommandArrival(command))
                    if live.contains(&command_order(command))
                        && actions.remove(&command.command_id) == Some(command_order(command))
                        && commands.get(&command.command_id).is_some_and(|row|
                            row.command == *command && row.early_rejection.is_none()) => {}
                CarryActionV1::Order(OrderActionV1::Expire { order_id }) if working.contains(order_id) => {}
                _ => return Err(invalid()),
            }
        }
        if !actions.keys().copied().eq(modeled_pending.into_iter().flatten().copied()) { return Err(invalid()); }
        Ok(())
    }

    pub(super) fn stage(&self, account: &FinancialAccountV1, empty: &OrderExecutionStateV1)
        -> FinancialResult<OrderExecutionStateV1> {
        self.stage_book(account, empty, None)
    }

    pub(super) fn stage_book(&self, account: &FinancialAccountV1, empty: &OrderExecutionStateV1,
        modeled_pending: Option<&BTreeSet<u64>>) -> FinancialResult<OrderExecutionStateV1> {
        self.validate_book(modeled_pending)?;
        if !self.matches_opening_reservations(&account.opening) || self.report_mode() != Some(empty.profile.report_mode)
            || self.orders.len() > empty.profile.maximum_orders {
            return Err(invalid());
        }
        let mut staged = empty.clone();
        for order in &self.orders {
            let binding = staged.bindings.get(&order.place.symbol).ok_or_else(invalid)?;
            if (modeled_pending.is_none() && !matches!(binding.kind, OrderInstrumentKindV1::Position { .. }))
                || order.place.revision_id == 0 {
                return Err(invalid());
            }
            let handle = staged.orders.insert(order.clone()).map_err(|_| FinancialErrorV1::Capacity)?;
            staged.aliases.bind_all(handle, &[order.place.order_id as i64]);
            staged.indexes.insert(handle, IndexOrderState { symbol: SymbolId(order.place.symbol),
                active: order.lifecycle.lifecycle().is_working(), waiting_parent: false, sequence: order.sequence,
                parent_id: ExternalOrderId(-1), oco_id: -1, expire_bar: None });
        }
        staged.commands.extend(self.commands.iter().map(|row| (row.command.command_id, row.clone())));
        staged.next_priority = self.next_priority;
        staged.next_operation = self.next_operation;
        staged.validate_durable_checkpoint(account)?;
        Ok(staged)
    }

    pub(super) fn scheduled_order_actions(&self) -> Vec<(OrderActionV1, EventTimesV1)> {
        self.scheduled.iter().filter_map(|row| {
            let CarryActionV1::Order(action) = &row.action else { return None; };
            Some((action.clone(), EventTimesV1 { economic: TimestampNs(row.economic_at),
                available: TimestampNs(row.available_at), received: TimestampNs(row.received_at) }))
        }).collect()
    }
}

fn can_own_arrival(lifecycle: LifecycleV1) -> bool {
    lifecycle.is_working() || lifecycle == LifecycleV1::Submitted
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn imported_working_orders(&self) -> Option<&WorkingOrderHandoffV1> {
        match &self.economic.get(&IMPORTED_RECEIPT_SETUP_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ImportWorkingOrdersV1 { handoff, .. }) => Some(handoff),
            CarryActionV1::Order(OrderActionV1::ImportModeledWorkingOrdersV1 { handoff, .. }) => Some(&handoff.book),
            CarryActionV1::Order(OrderActionV1::ImportAccountReceiptsV2 { working, .. }) => working.as_deref(),
            _ => None,
        }
    }

    pub(in crate::account::carry) fn capture_order_handoff(&self, observed_at: i64, budget: usize, terminal: bool)
        -> Option<WorkingOrderHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        if owner.liquidity.is_some() || owner.business_plan.is_some()
            || !owner.algorithms.is_empty() || !owner.packages.is_empty() || !owner.close_all.is_empty()
            || terminal == owner.orders.iter().any(|(_, order)| can_own_arrival(order.lifecycle.lifecycle())) {
            return None;
        }
        let handoff = self.capture_working_book(observed_at, budget)?;
        handoff.validate().ok()?;
        Some(handoff)
    }

    pub(super) fn capture_working_book(&self, observed_at: i64, budget: usize) -> Option<WorkingOrderHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        let scheduled: Vec<_> = self.economic.values().filter(|event| future_order(event).is_some()
            && self.clock.registered_dispatch_v1(event.event_id).is_some_and(|(_, dispatch)| dispatch.is_none()))
            .cloned().collect();
        let budget = budget.checked_sub(owner.orders.len() + owner.commands.len() + scheduled.len())?;
        let feedback = self.capture_order_feedback_context(observed_at, budget)?;
        Some(WorkingOrderHandoffV1 {
            feedback, orders: owner.orders.iter().map(|(_, order)| order.clone()).collect(),
            commands: owner.commands.values().cloned().collect(), scheduled,
            reservations: self.account.state().reservations.values().cloned().collect(),
            next_priority: owner.next_priority, next_operation: owner.next_operation,
            ordinal_offset: self.imported_working_orders().map_or(0, |value| value.ordinal_offset)
                .checked_add(u64::try_from(self.clock.dispatched_count()).ok()?)?,
        })
    }
}
