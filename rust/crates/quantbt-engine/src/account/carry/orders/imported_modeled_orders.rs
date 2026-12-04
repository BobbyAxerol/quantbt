//! Live modeled state that cannot be reconstructed from terminal money and receipts.
use super::imported_working_orders::invalid;
use crate::{
    account::{carry::*, native_currency::*},
    checkpoint_codec,
    orders::{execution_v1::*, lifecycle_v1::ReportModeV1},
};
use std::collections::{BTreeMap, BTreeSet};

const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_LIQUIDITY_IDS: usize = 4096;
const MAX_EXTERNAL_IDENTITIES: usize = 16_384;

impl ModeledWorkingOrderHandoffV1 {
    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        let row: Self = checkpoint_codec::decode(bytes).map_err(|_| invalid())?;
        row.validate()?;
        Ok(row)
    }

    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = checkpoint_codec::encode(self).ok()?;
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn working_ids(&self) -> impl Iterator<Item = u64> + '_ {
        self.book
            .working_ids()
            .chain(
                self.book
                    .orders
                    .iter()
                    .filter(|row| {
                        !row.lifecycle.lifecycle().is_working()
                            && row.lifecycle.pending_action().is_some()
                    })
                    .map(|row| row.place.order_id),
            )
            .collect::<BTreeSet<_>>()
            .into_iter()
    }

    pub fn scheduled_owners(&self) -> Vec<(u64, Option<u64>, Option<u32>)> {
        let mut rows = self.book.scheduled_owners();
        let owners = self.book.order_owners();
        if let Some(plan) = &self.business_plan {
            let responses: BTreeMap<_, _> = plan
                .responses
                .iter()
                .map(|row| (row.event_id, row.order_id))
                .collect();
            rows.extend(self.business_events.iter().filter_map(|event| {
                let order = *responses.get(&event.event_id)?;
                Some((event.event_id, Some(order), Some(owners.get(&order)?.0)))
            }));
        }
        rows.sort_unstable();
        rows
    }

    pub fn inherited_business_events(&self) -> impl Iterator<Item = CarryEventV1> + '_ {
        self.business_events.iter().cloned()
    }

    pub fn validate_new_inputs(&self, events: &[CarryEventV1]) -> FinancialResult<()> {
        if events.iter().any(|event| matches!(&event.action,
            CarryActionV1::Order(OrderActionV1::Opportunity(row)) if self.used_liquidity_ids.contains(&row.liquidity_id)))
        {
            return Err(FinancialErrorV1::InvalidInput("modeled liquidity ID is already owned by the predecessor"));
        }
        if events.iter().any(|event| {
            self.used_external_event_ids.contains(&event.event_id)
                || self
                    .used_external_source_slots
                    .contains(&(event.source_id, event.source_sequence))
        }) {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled event or source sequence is already owned by the predecessor",
            ));
        }
        Ok(())
    }

    pub(super) fn validate(&self) -> FinancialResult<()> {
        self.book.validate_book(Some(&self.business_pending))?;
        if self.book.report_mode() != Some(ReportModeV1::Incremental)
            || (self.working_ids().next().is_none() && !self.book.has_scheduled_inputs())
            || self.used_liquidity_ids.len() > MAX_LIQUIDITY_IDS
            || self.opportunities.len() > 512
            || self.used_external_event_ids.len() > MAX_EXTERNAL_IDENTITIES
            || self.used_external_event_ids.len() != self.used_external_source_slots.len()
            || self.used_external_event_ids.iter().any(|&id| id >= 1 << 56)
            || self
                .used_external_source_slots
                .iter()
                .any(|&(source, _)| source == 0 || source >= 1 << 63)
            || !self.business_pending.is_disjoint(&self.business_resolved)
            || self.opportunities.iter().any(|(&(symbol, side), state)| {
                let row = &state.opportunity;
                (symbol, side) != (row.symbol, row.side)
                    || !matches!(side, -1 | 1)
                    || state.available_at > self.book.feedback.observed_at
                    || row.maximum_age_ns < 0
                    || row.price_ticks <= 0
                    || state.remaining_lots < 0
                    || state.remaining_lots > row.lots
                    || !self.used_liquidity_ids.contains(&row.liquidity_id)
            })
        {
            return Err(invalid());
        }
        let Some(plan) = &self.business_plan else {
            return if self.business_pending.is_empty()
                && self.business_resolved.is_empty()
                && self.business_events.is_empty()
            {
                Ok(())
            } else {
                Err(invalid())
            };
        };
        plan.validate()?;
        let responses: BTreeMap<_, _> = plan
            .responses
            .iter()
            .map(|row| (row.event_id, row))
            .collect();
        let resolved: BTreeSet<_> = plan
            .responses
            .iter()
            .filter(|row| row.available_at <= self.book.feedback.observed_at)
            .map(|row| row.command_id)
            .collect();
        let pending_orders: BTreeMap<_, _> = self
            .book
            .orders
            .iter()
            .filter_map(|order| {
                order
                    .lifecycle
                    .pending_command()
                    .map(|command| (command.id.0, order.place.order_id))
            })
            .collect();
        let planned: BTreeMap<_, _> = self
            .book
            .pending_submissions()
            .filter_map(|event| {
                let CarryActionV1::Order(OrderActionV1::Submit(command)) = &event.action else {
                    return None;
                };
                Some((
                    command.command_id,
                    (
                        super::imported_working_orders::command_order(command),
                        event.received_at,
                    ),
                ))
            })
            .collect();
        let mut pending = BTreeSet::new();
        for event in &self.business_events {
            let row = responses.get(&event.event_id).ok_or_else(invalid)?;
            let active = pending_orders.get(&row.command_id) == Some(&row.order_id);
            let future = planned.get(&row.command_id).is_some_and(|&(order, at)| {
                order == row.order_id && at <= row.economic_at && at < row.effective_at
            });
            if !matches!(event.action, CarryActionV1::Order(OrderActionV1::BusinessResponse { response_event_id })
                    if response_event_id == row.event_id)
                || event.available_at <= self.book.feedback.observed_at
                || (
                    event.source_id,
                    event.source_sequence,
                    event.economic_at,
                    event.available_at,
                    event.received_at,
                    event.microstep,
                ) != (
                    row.source_id,
                    row.source_sequence,
                    row.economic_at,
                    row.available_at,
                    row.received_at,
                    row.microstep,
                )
                || event.causes != [IMPORTED_RECEIPT_SETUP_ID]
                || !event.fees.is_empty()
                || !(active || future)
                || active && !pending.insert(row.command_id)
            {
                return Err(invalid());
            }
        }
        if pending != self.business_pending
            || !self.business_resolved.is_subset(&resolved)
            || self.scheduled_owners().len()
                != self.book.scheduled.len() + self.business_events.len()
        {
            return Err(invalid());
        }
        Ok(())
    }

    pub(super) fn stage(
        &self,
        account: &FinancialAccountV1,
        empty: &OrderExecutionStateV1,
    ) -> FinancialResult<OrderExecutionStateV1> {
        self.validate()?;
        if self.opportunities.values().any(|state| {
            let row = &state.opportunity;
            empty.bindings.get(&row.symbol).is_none_or(|binding| {
                row.price_ticks % empty.price_tick_multiples[&row.symbol] != 0
                    || binding
                        .lower_price_ticks
                        .is_some_and(|price| row.price_ticks < price)
                    || binding
                        .upper_price_ticks
                        .is_some_and(|price| row.price_ticks > price)
            })
        }) {
            return Err(invalid());
        }
        let mut staged = self
            .book
            .stage_book(account, empty, Some(&self.business_pending))?;
        staged.current_liquidity.clone_from(&self.opportunities);
        staged.business_plan.clone_from(&self.business_plan);
        staged.business_pending.clone_from(&self.business_pending);
        staged.business_resolved.clone_from(&self.business_resolved);
        Ok(staged)
    }
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn imported_modeled_working_orders(
        &self,
    ) -> Option<&ModeledWorkingOrderHandoffV1> {
        match &self.economic.get(&IMPORTED_RECEIPT_SETUP_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ImportModeledWorkingOrdersV1 {
                handoff, ..
            }) => Some(handoff),
            _ => None,
        }
    }

    pub(in crate::account::carry) fn capture_modeled_working_orders(
        &self,
        observed_at: i64,
        budget: usize,
    ) -> Option<ModeledWorkingOrderHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        if owner.liquidity.is_some()
            || !owner.fee_rules.is_empty()
            || owner.definition_history.len() != owner.bindings.len()
            || !owner.algorithms.is_empty()
            || !owner.packages.is_empty()
            || !owner.close_all.is_empty()
        {
            return None;
        }
        let mut used_liquidity_ids = self
            .imported_modeled_working_orders()
            .map(|row| row.used_liquidity_ids.clone())
            .unwrap_or_default();
        let (mut used_external_event_ids, mut used_external_source_slots) = self
            .imported_modeled_working_orders()
            .map(|row| {
                (
                    row.used_external_event_ids.clone(),
                    row.used_external_source_slots.clone(),
                )
            })
            .unwrap_or_default();
        let mut business_events = Vec::new();
        for event in self.economic.values() {
            let Some((_, dispatch)) = self.clock.registered_dispatch_v1(event.event_id) else {
                continue;
            };
            if event.event_id < 1 << 56 && event.source_id < 1 << 63 {
                used_external_event_ids.insert(event.event_id);
                used_external_source_slots.insert((event.source_id, event.source_sequence));
            }
            match &event.action {
                CarryActionV1::Order(OrderActionV1::Opportunity(row)) if dispatch.is_some() => {
                    used_liquidity_ids.insert(row.liquidity_id);
                }
                CarryActionV1::Order(OrderActionV1::BusinessResponse { .. })
                    if dispatch.is_none() =>
                {
                    if event.causes.is_empty()
                        || event.causes.iter().any(|id| {
                            self.economic.get(id).is_none_or(|cause| {
                                !matches!(
                                    &cause.action,
                                    CarryActionV1::Order(
                                        OrderActionV1::Configure { .. }
                                            | OrderActionV1::ConfigureBusinessResponses(_)
                                            | OrderActionV1::ImportModeledWorkingOrdersV1 { .. }
                                    )
                                )
                            })
                        })
                    {
                        return None;
                    }
                    let mut inherited = event.clone();
                    inherited.causes = vec![IMPORTED_RECEIPT_SETUP_ID];
                    business_events.push(inherited);
                }
                _ => {}
            }
        }
        let budget = budget.checked_sub(
            used_liquidity_ids.len()
                + used_external_event_ids.len()
                + used_external_source_slots.len()
                + owner.current_liquidity.len()
                + business_events.len()
                + owner
                    .business_plan
                    .as_ref()
                    .map_or(0, |row| row.responses.len()),
        )?;
        let row = ModeledWorkingOrderHandoffV1 {
            book: self.capture_working_book(observed_at, budget, true)?,
            opportunities: owner.current_liquidity.clone(),
            used_liquidity_ids,
            used_external_event_ids,
            used_external_source_slots,
            business_plan: owner.business_plan.clone(),
            business_pending: owner.business_pending.clone(),
            business_resolved: owner.business_resolved.clone(),
            business_events,
        };
        row.validate().ok()?;
        Some(row)
    }
}
