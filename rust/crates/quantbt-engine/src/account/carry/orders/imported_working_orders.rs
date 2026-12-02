//! Native order authority owned by the predecessor at a detached cut.
use crate::{
    account::{carry::*, native_currency::*, products::ProductActionV1},
    checkpoint_codec,
    orders::{
        IndexOrderState,
        execution_v1::*,
        lifecycle_v1::{
            ExecutionReportV1, ExecutionValueV1, LifecycleV1, PendingActionV1, ReportAdmissionV1,
            ReportModeV1,
        },
    },
    session::causal_clock::EventTimesV1,
};
use quantbt_domain::ids::{AccountId, ExternalOrderId, SymbolId, TimestampNs};
use std::collections::{BTreeMap, BTreeSet};

const MAX_BYTES: usize = 2 * 1024 * 1024;

pub(super) fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("working orders differ from the sealed predecessor")
}

pub(super) fn command_order(command: &OrderCommandV1) -> u64 {
    match &command.kind {
        OrderCommandKindV1::Place(place) => place.order_id,
        OrderCommandKindV1::Cancel { order_id } | OrderCommandKindV1::Amend { order_id, .. } => {
            *order_id
        }
    }
}

fn future_order(event: &CarryEventV1) -> Option<u64> {
    match &event.action {
        CarryActionV1::Order(
            OrderActionV1::Submit(command) | OrderActionV1::CommandArrival(command),
        ) => Some(command_order(command)),
        CarryActionV1::Order(OrderActionV1::ObservedReport { report, .. }) => Some(report.order.0),
        CarryActionV1::Order(OrderActionV1::Expire { order_id }) => Some(*order_id),
        _ => None,
    }
}

fn scheduled_input(event: &CarryEventV1) -> bool {
    matches!(
        event.action,
        CarryActionV1::Order(
            OrderActionV1::Submit(_)
                | OrderActionV1::Opportunity(_)
                | OrderActionV1::ObservedReport { .. }
                | OrderActionV1::ObservedCorrectionGroup(_)
                | OrderActionV1::ObservedCorrectionBatch(_)
        )
    ) || authorization_operation(event).is_some()
}

fn correction_legs(event: &CarryEventV1) -> &[RecordedCorrectionGroupV1] {
    match &event.action {
        CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(group)) => {
            std::slice::from_ref(group)
        }
        CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs)) => legs,
        _ => &[],
    }
}

fn scheduled_orders(event: &CarryEventV1) -> impl Iterator<Item = u64> + '_ {
    future_order(event).into_iter().chain(
        correction_legs(event)
            .iter()
            .filter_map(|leg| leg.members.first().map(|row| row.report.order.0)),
    )
}

fn recorded_facts(
    event: &CarryEventV1,
) -> impl Iterator<Item = (&ExecutionReportV1, Option<&FinancialOperationV1>)> {
    let single = match &event.action {
        CarryActionV1::Order(OrderActionV1::ObservedReport {
            report, operation, ..
        }) => Some((report, operation.as_ref())),
        _ => None,
    };
    single.into_iter().chain(
        correction_legs(event)
            .iter()
            .flat_map(|leg| &leg.members)
            .map(|row| (&row.report, Some(&row.operation))),
    )
}

fn authorization_operation(event: &CarryEventV1) -> Option<u64> {
    match event.action {
        CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 {
            correction_operation_id,
        }) => Some(correction_operation_id),
        _ => None,
    }
}

fn batch_authority(events: &[CarryEventV1]) -> BTreeMap<u64, (u64, u64, i64)> {
    events
        .iter()
        .filter(|row| {
            matches!(
                row.action,
                CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(_))
            )
        })
        .flat_map(recorded_facts)
        .filter_map(|(report, operation)| {
            let op = operation?;
            Some((
                op.operation_id,
                (op.causation_id?, report.order.0, op.available_at),
            ))
        })
        .collect()
}

fn correction_slot(operation: &FinancialOperationV1) -> Option<(u64, u32)> {
    match operation.kind {
        FinancialOperationKindV1::Correction { target, .. } => Some((target, operation.revision)),
        _ => None,
    }
}

fn valid_scheduled_groups(
    row: &CarryEventV1,
    mode: Option<ReportModeV1>,
    owners: &BTreeMap<u64, AccountId>,
) -> bool {
    let legs = correction_legs(row);
    let mut orders = BTreeSet::new();
    let mut reports = BTreeSet::new();
    let mut money = BTreeSet::new();
    let group = matches!(
        row.action,
        CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(_))
    );
    if mode != Some(ReportModeV1::Cumulative)
        || (group && legs[0].members.len() < 2)
        || (!group && legs.len() < 2)
        || !(2..=4096).contains(&legs.iter().map(|leg| leg.members.len()).sum::<usize>())
        || recorded_facts(row)
            .map(|(report, _)| report.times.economic.0)
            .max()
            != Some(row.economic_at)
    {
        return false;
    }
    legs.iter().all(|leg| {
        let Some(first) = leg.members.first() else { return false; };
        let order = first.report.order;
        orders.insert(order) && leg.members.iter().all(|member| {
            let report = &member.report;
            let op = &member.operation;
            report.order == order && report.revision.0 > 0 && report.economic_ordinal.is_none()
                && matches!(report.value, ExecutionValueV1::Cumulative { .. })
                && (report.times.available.0, report.times.received.0) == (row.available_at, row.received_at)
                && (op.economic_at, op.available_at) == (report.times.economic.0, row.available_at)
                && (!group || op.causation_id.is_none())
                && matches!(&op.kind, FinancialOperationKindV1::Correction { replacement, .. }
                    if matches!(&replacement.kind, FinancialOperationKindV1::PositionFill { account, .. }
                        if owners.get(&order.0) == Some(account)))
                && reports.insert((order.0, report.id.0)) && money.insert(op.operation_id)
        })
    })
}

fn valid_scheduled_report(
    row: &CarryEventV1,
    report: &ExecutionReportV1,
    admission: ReportAdmissionV1,
    op: Option<&FinancialOperationV1>,
    mode: Option<ReportModeV1>,
    account: AccountId,
) -> bool {
    if report.economic_ordinal.is_some()
        || (row.economic_at, row.available_at, row.received_at)
            != (
                report.times.economic.0,
                report.times.available.0,
                report.times.received.0,
            )
        || op.is_some_and(|op| {
            (op.economic_at, op.available_at) != (row.economic_at, row.available_at)
        })
    {
        return false;
    }
    let value_mode = match report.value {
        ExecutionValueV1::Incremental { .. } => ReportModeV1::Incremental,
        ExecutionValueV1::Cumulative { .. } => ReportModeV1::Cumulative,
    };
    if mode != Some(value_mode) {
        return false;
    }
    match (admission, op.map(|op| &op.kind)) {
        (
            ReportAdmissionV1::Original,
            Some(FinancialOperationKindV1::PositionFill { account: owner, .. }),
        ) => report.revision.0 == 0 && report.value.quantity() > 0 && *owner == account,
        (ReportAdmissionV1::Original, None) => {
            report.revision.0 == 0 && value_mode == ReportModeV1::Cumulative
        }
        (
            ReportAdmissionV1::AuthorizedCorrection { .. }
            | ReportAdmissionV1::AuthorizedCumulativeRestatement { .. },
            Some(FinancialOperationKindV1::Correction { replacement, .. }),
        ) => {
            report.revision.0 > 0
                && matches!(replacement.kind,
                FinancialOperationKindV1::PositionFill { account: owner, .. } if owner == account)
        }
        _ => false,
    }
}

impl WorkingOrderHandoffV1 {
    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        Self::decode_history(bytes, false)
    }

    pub fn decode_history(bytes: &[u8], permit_terminal: bool) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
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
        self.orders
            .iter()
            .filter(|row| can_own_arrival(row.lifecycle.lifecycle()))
            .map(|row| row.place.order_id)
            .chain(
                self.scheduled
                    .iter()
                    .filter(|event| scheduled_input(event))
                    .flat_map(scheduled_orders),
            )
            .collect::<BTreeSet<_>>()
            .into_iter()
    }

    pub fn report_mode(&self) -> Option<ReportModeV1> {
        self.orders
            .first()
            .map(|row| row.lifecycle.report_mode())
            .or_else(|| {
                self.has_scheduled_inputs()
                    .then_some(ReportModeV1::Incremental)
            })
    }

    pub fn matches_opening_reservations(&self, opening: &FinancialStateV1) -> bool {
        self.reservations.iter().eq(opening.reservations.values())
    }

    pub fn scheduled_owners(&self) -> Vec<(u64, Option<u64>, Option<u32>)> {
        let owners = self.order_owners();
        let authorities = batch_authority(&self.scheduled);
        let mut rows = Vec::new();
        for row in &self.scheduled {
            if matches!(
                row.action,
                CarryActionV1::Order(OrderActionV1::Opportunity(_))
            ) {
                rows.push((row.event_id, None, None));
            }
            let authority_order = authorization_operation(row)
                .and_then(|op| authorities.get(&op))
                .map(|&(_, order, _)| order);
            rows.extend(
                scheduled_orders(row)
                    .chain(authority_order)
                    .filter_map(|order| {
                        Some((row.event_id, Some(order), Some(owners.get(&order)?.0)))
                    }),
            );
        }
        rows
    }

    pub(super) fn has_scheduled_inputs(&self) -> bool {
        self.scheduled.iter().any(scheduled_input)
    }

    pub(super) fn pending_submissions(&self) -> impl Iterator<Item = &CarryEventV1> {
        self.scheduled
            .iter()
            .filter(|event| matches!(event.action, CarryActionV1::Order(OrderActionV1::Submit(_))))
    }

    pub(super) fn order_owners(&self) -> BTreeMap<u64, quantbt_domain::ids::AccountId> {
        self.orders
            .iter()
            .map(|row| (row.place.order_id, row.place.account))
            .chain(
                self.pending_submissions()
                    .filter_map(|event| match &event.action {
                        CarryActionV1::Order(OrderActionV1::Submit(OrderCommandV1 {
                            kind: OrderCommandKindV1::Place(place),
                            ..
                        })) => Some((place.order_id, place.account)),
                        _ => None,
                    }),
            )
            .collect()
    }

    pub fn inherited_inputs(&self) -> impl Iterator<Item = CarryEventV1> + '_ {
        self.scheduled
            .iter()
            .filter(|event| scheduled_input(event))
            .map(|event| {
                let mut event = event.clone();
                if !event.causes.contains(&IMPORTED_RECEIPT_SETUP_ID) {
                    event.causes.push(IMPORTED_RECEIPT_SETUP_ID);
                }
                event
            })
    }

    pub fn validate_new_market_and_reports(
        &self,
        events: &[CarryEventV1],
        operations: &[FinancialOperationV1],
    ) -> FinancialResult<()> {
        let mut ids = BTreeSet::new();
        let mut slots = BTreeSet::new();
        let mut liquidity = BTreeSet::new();
        let mut reports = BTreeSet::new();
        let mut money = BTreeSet::new();
        let mut revisions = BTreeSet::new();
        let mut authorities = BTreeSet::new();
        for event in &self.scheduled {
            match &event.action {
                CarryActionV1::Order(OrderActionV1::Opportunity(row)) => {
                    liquidity.insert(row.liquidity_id);
                }
                CarryActionV1::Order(
                    OrderActionV1::ObservedReport { .. }
                    | OrderActionV1::ObservedCorrectionGroup(_)
                    | OrderActionV1::ObservedCorrectionBatch(_),
                ) => {
                    for (report, operation) in recorded_facts(event) {
                        reports.insert((report.order.0, report.id.0));
                        if let Some(op) = operation {
                            money.insert(op.operation_id);
                            revisions.extend(correction_slot(op));
                        }
                    }
                }
                CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 {
                    correction_operation_id,
                }) => {
                    authorities.insert(*correction_operation_id);
                }
                _ => continue,
            }
            ids.insert(event.event_id);
            slots.insert((event.source_id, event.source_sequence));
        }
        let pending_money = |op: &FinancialOperationV1| {
            money.contains(&op.operation_id)
                || correction_slot(op).is_some_and(|slot| revisions.contains(&slot))
        };
        if operations.iter().any(pending_money)
            || events.iter().any(|event| {
                ids.contains(&event.event_id)
                    || slots.contains(&(event.source_id, event.source_sequence))
                    || matches!(&event.action, CarryActionV1::Order(OrderActionV1::Opportunity(row))
                    if liquidity.contains(&row.liquidity_id))
                    || authorization_operation(event).is_some_and(|op| authorities.contains(&op))
                    || recorded_facts(event).any(|(report, operation)| {
                        reports.contains(&(report.order.0, report.id.0))
                            || operation.is_some_and(pending_money)
                    })
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "pending market or recorded input is already owned by the predecessor",
            ));
        }
        Ok(())
    }

    pub fn validate_new_submissions(&self, events: &[CarryEventV1]) -> FinancialResult<()> {
        let mut identities = BTreeSet::new();
        let mut source_slots = BTreeSet::new();
        let mut commands = BTreeSet::new();
        let mut placements = BTreeSet::new();
        for event in self.pending_submissions() {
            let CarryActionV1::Order(OrderActionV1::Submit(command)) = &event.action else {
                unreachable!();
            };
            identities.insert(event.event_id);
            source_slots.insert((event.source_id, event.source_sequence));
            commands.insert(command.command_id);
            if let OrderCommandKindV1::Place(place) = &command.kind {
                placements.insert(place.order_id);
            }
        }
        if events.iter().any(|event| identities.contains(&event.event_id)
            || source_slots.contains(&(event.source_id, event.source_sequence))
            || matches!(&event.action, CarryActionV1::Order(OrderActionV1::Submit(command))
                if commands.contains(&command.command_id)
                    || matches!(&command.kind, OrderCommandKindV1::Place(place) if placements.contains(&place.order_id))))
        {
            return Err(FinancialErrorV1::InvalidInput("pending submission is already owned by the predecessor"));
        }
        Ok(())
    }

    pub(super) fn validate(&self) -> FinancialResult<()> {
        self.validate_book(None)
    }

    pub(super) fn validate_book(
        &self,
        modeled_pending: Option<&BTreeSet<u64>>,
    ) -> FinancialResult<()> {
        let working: BTreeSet<_> = self
            .orders
            .iter()
            .filter(|row| row.lifecycle.lifecycle().is_working())
            .map(|row| row.place.order_id)
            .collect();
        let modeled = modeled_pending.is_some();
        if (self.orders.is_empty() && !self.has_scheduled_inputs())
            || self.orders.len() > 4096
            || self.commands.len() > 4096
            || self.scheduled.len() > 4096
            || !(1 << 61..1 << 62).contains(&self.next_operation)
        {
            return Err(invalid());
        }
        let awaiting_first_feedback = self
            .orders
            .iter()
            .all(|row| row.lifecycle.lifecycle() == LifecycleV1::Submitted);
        self.feedback
            .validate_context(&working, awaiting_first_feedback)?;
        let mut order_ids = BTreeSet::new();
        let mut commands = BTreeMap::new();
        for row in &self.commands {
            if row.requested_at > self.feedback.observed_at
                || commands.insert(row.command.command_id, row).is_some()
            {
                return Err(invalid());
            }
        }
        let reservations: BTreeMap<_, _> =
            self.reservations.iter().map(|row| (row.id, row)).collect();
        let mut reserve_ids = BTreeSet::new();
        let mut actions = BTreeMap::new();
        for row in &self.orders {
            row.lifecycle.validate_checkpoint().map_err(|_| invalid())?;
            row.lifecycle
                .validate_cumulative_restatements()
                .map_err(|_| invalid())?;
            let lifecycle = row.lifecycle.lifecycle();
            let pending_place = lifecycle == LifecycleV1::Submitted
                && row.actual_fill_lots == 0
                && row.reservation_id.is_none()
                && matches!(row.lifecycle.pending_action(), Some(PendingActionV1::Submit(id))
                    if row.last_command_id == id.0
                        && commands.get(&id.0).is_some_and(|submission|
                            submission.early_rejection.is_none()
                            && matches!(&submission.command.kind, OrderCommandKindV1::Place(place) if place == &row.place)));
            if !order_ids.insert(row.place.order_id)
                || row.place.order_id > i64::MAX as u64
                || Some(row.lifecycle.report_mode()) != self.report_mode()
                || (!modeled && !row.place.reduce_only)
                || !matches!(row.place.demand, OrderDemandV1::Lots(_))
                || row.quote_budget.is_some()
                || row.sequence >= self.next_priority
                || row.lifecycle.order_id().0 != row.place.order_id
                || row.lifecycle.task_id().0 != row.place.task_id
                || !(lifecycle.is_working()
                    || matches!(lifecycle, LifecycleV1::Terminal(_))
                    || pending_place)
            {
                return Err(invalid());
            }
            if let Some(reserve) = row.reservation_id {
                let value = reservations.get(&reserve).ok_or_else(invalid)?;
                if !row.lifecycle.lifecycle().is_working()
                    || !reserve_ids.insert(reserve)
                    || value.account != row.place.account
                    || value.parent_id != row.place.task_id
                    || value.package_id != 0
                {
                    return Err(invalid());
                }
            }
            if let Some(command) = row.lifecycle.pending_command() {
                if actions.insert(command.id.0, row.place.order_id).is_some() {
                    return Err(invalid());
                }
            }
        }
        if reserve_ids.len() != self.reservations.len()
            || reservations.len() != self.reservations.len()
        {
            return Err(invalid());
        }
        let mut events = BTreeSet::new();
        let live: BTreeSet<_> = self.working_ids().collect();
        let owners = self.order_owners();
        let mut future_commands = BTreeSet::new();
        let mut future_slots = BTreeSet::new();
        let mut future_reports = BTreeMap::new();
        let mut future_money = BTreeMap::new();
        let mut future_revisions = BTreeMap::new();
        let authorities = batch_authority(&self.scheduled);
        let mut seen_authorities = BTreeSet::new();
        if self
            .scheduled
            .iter()
            .map(|event| scheduled_orders(event).count().max(1))
            .sum::<usize>()
            > 4096
        {
            return Err(invalid());
        }
        for row in &self.scheduled {
            if !events.insert(row.event_id) || !row.fees.is_empty() {
                return Err(invalid());
            }
            if scheduled_input(row) {
                let at = if matches!(row.action, CarryActionV1::Order(OrderActionV1::Submit(_))) {
                    row.received_at
                } else {
                    row.available_at
                };
                if row.event_id >= 1 << 56
                    || !(1..1 << 63).contains(&row.source_id)
                    || row.economic_at > row.available_at
                    || row.available_at > row.received_at
                    || at <= self.feedback.observed_at
                    || row.revision != 0
                    || (row.causes.is_empty() && authorization_operation(row).is_none())
                    || !future_slots.insert((row.source_id, row.source_sequence))
                {
                    return Err(invalid());
                }
                match &row.action {
                    CarryActionV1::Order(OrderActionV1::Submit(command)) => {
                        if commands.contains_key(&command.command_id)
                            || !future_commands.insert(command.command_id)
                            || !owners.contains_key(&command_order(command))
                        {
                            return Err(invalid());
                        }
                        match &command.kind {
                            OrderCommandKindV1::Place(place)
                                if !order_ids.insert(place.order_id)
                                    || place.order_id > i64::MAX as u64
                                    || (!modeled && !place.reduce_only)
                                    || !matches!(place.demand, OrderDemandV1::Lots(lots) if lots > 0)
                                    || place.revision_id == 0 =>
                            {
                                return Err(invalid());
                            }
                            OrderCommandKindV1::Amend { total, .. } if !matches!(total, OrderDemandV1::Lots(lots) if *lots > 0) =>
                            {
                                return Err(invalid());
                            }
                            _ => {}
                        }
                    }
                    CarryActionV1::Order(OrderActionV1::Opportunity(quote))
                        if modeled
                            && matches!(quote.side, -1 | 1)
                            && quote.lots >= 0
                            && quote.price_ticks > 0
                            && quote.maximum_age_ns >= 0 => {}
                    CarryActionV1::Order(OrderActionV1::ObservedReport {
                        report,
                        admission,
                        operation,
                    }) if !modeled => {
                        let account = owners.get(&report.order.0).copied().ok_or_else(invalid)?;
                        if !valid_scheduled_report(
                            row,
                            report,
                            *admission,
                            operation.as_ref(),
                            self.report_mode(),
                            account,
                        ) {
                            return Err(invalid());
                        }
                    }
                    CarryActionV1::Order(
                        OrderActionV1::ObservedCorrectionGroup(_)
                        | OrderActionV1::ObservedCorrectionBatch(_),
                    ) if !modeled && valid_scheduled_groups(row, self.report_mode(), &owners) => {}
                    CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 {
                        correction_operation_id,
                    }) if !modeled
                        && authorities.get(correction_operation_id).is_some_and(
                            |&(event, _, available)| {
                                (event, available) == (row.event_id, row.available_at)
                            },
                        )
                        && seen_authorities.insert(*correction_operation_id) => {}
                    _ => return Err(invalid()),
                }
                for (report, operation) in recorded_facts(row) {
                    let key = (report.order.0, report.id.0);
                    if future_reports
                        .insert(key, &row.action)
                        .is_some_and(|previous| previous != &row.action)
                        || operation.is_some_and(|op| {
                            future_money
                                .insert(op.operation_id, key)
                                .is_some_and(|previous| previous != key)
                                || correction_slot(op).is_some_and(|slot| {
                                    future_revisions
                                        .insert(slot, key)
                                        .is_some_and(|previous| previous != key)
                                })
                        })
                    {
                        return Err(invalid());
                    }
                }
                continue;
            }
            if row.available_at <= self.feedback.observed_at {
                return Err(invalid());
            }
            match &row.action {
                CarryActionV1::Order(OrderActionV1::CommandArrival(command))
                    if live.contains(&command_order(command))
                        && actions.remove(&command.command_id) == Some(command_order(command))
                        && commands.get(&command.command_id).is_some_and(|row| {
                            row.command == *command && row.early_rejection.is_none()
                        }) => {}
                CarryActionV1::Order(OrderActionV1::Expire { order_id })
                    if working.contains(order_id) => {}
                _ => return Err(invalid()),
            }
        }
        if !actions
            .keys()
            .copied()
            .eq(modeled_pending.into_iter().flatten().copied())
            || seen_authorities.len() != authorities.len()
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
        self.stage_book(account, empty, None)
    }

    pub(super) fn stage_book(
        &self,
        account: &FinancialAccountV1,
        empty: &OrderExecutionStateV1,
        modeled_pending: Option<&BTreeSet<u64>>,
    ) -> FinancialResult<OrderExecutionStateV1> {
        self.validate_book(modeled_pending)?;
        if !self.matches_opening_reservations(&account.opening)
            || self.report_mode() != Some(empty.profile.report_mode)
            || self.orders.len() > empty.profile.maximum_orders
        {
            return Err(invalid());
        }
        let mut staged = empty.clone();
        for order in &self.orders {
            let binding = staged
                .bindings
                .get(&order.place.symbol)
                .ok_or_else(invalid)?;
            if (modeled_pending.is_none()
                && !matches!(binding.kind, OrderInstrumentKindV1::Position { .. }))
                || order.place.revision_id == 0
            {
                return Err(invalid());
            }
            let handle = staged
                .orders
                .insert(order.clone())
                .map_err(|_| FinancialErrorV1::Capacity)?;
            staged
                .aliases
                .bind_all(handle, &[order.place.order_id as i64]);
            staged.indexes.insert(
                handle,
                IndexOrderState {
                    symbol: SymbolId(order.place.symbol),
                    active: order.lifecycle.lifecycle().is_working(),
                    waiting_parent: false,
                    sequence: order.sequence,
                    parent_id: ExternalOrderId(-1),
                    oco_id: -1,
                    expire_bar: None,
                },
            );
        }
        staged.commands.extend(
            self.commands
                .iter()
                .map(|row| (row.command.command_id, row.clone())),
        );
        staged.next_priority = self.next_priority;
        staged.next_operation = self.next_operation;
        staged.validate_durable_checkpoint(account)?;
        Ok(staged)
    }

    pub(super) fn scheduled_order_actions(&self) -> Vec<(OrderActionV1, EventTimesV1)> {
        self.scheduled
            .iter()
            .filter_map(|row| {
                let CarryActionV1::Order(
                    action @ (OrderActionV1::CommandArrival(_) | OrderActionV1::Expire { .. }),
                ) = &row.action
                else {
                    return None;
                };
                Some((
                    action.clone(),
                    EventTimesV1 {
                        economic: TimestampNs(row.economic_at),
                        available: TimestampNs(row.available_at),
                        received: TimestampNs(row.received_at),
                    },
                ))
            })
            .collect()
    }
}

fn can_own_arrival(lifecycle: LifecycleV1) -> bool {
    lifecycle.is_working() || lifecycle == LifecycleV1::Submitted
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn imported_working_orders(
        &self,
    ) -> Option<&WorkingOrderHandoffV1> {
        match &self.economic.get(&IMPORTED_RECEIPT_SETUP_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ImportWorkingOrdersV1 { handoff, .. }) => {
                Some(handoff)
            }
            CarryActionV1::Order(OrderActionV1::ImportModeledWorkingOrdersV1 {
                handoff, ..
            }) => Some(&handoff.book),
            CarryActionV1::Order(OrderActionV1::ImportAccountReceiptsV2 { working, .. }) => {
                working.as_deref()
            }
            _ => None,
        }
    }

    pub(in crate::account::carry) fn capture_order_handoff(
        &self,
        observed_at: i64,
        budget: usize,
        terminal: bool,
        include_pending_exchange: bool,
    ) -> Option<WorkingOrderHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        if owner.liquidity.is_some()
            || owner.business_plan.is_some()
            || !owner.algorithms.is_empty()
            || !owner.packages.is_empty()
            || !owner.close_all.is_empty()
        {
            return None;
        }
        let handoff = self.capture_working_book(observed_at, budget, include_pending_exchange)?;
        if terminal == handoff.working_ids().next().is_some() {
            return None;
        }
        handoff.validate().ok()?;
        Some(handoff)
    }

    pub(super) fn capture_working_book(
        &self,
        observed_at: i64,
        budget: usize,
        include_pending_exchange: bool,
    ) -> Option<WorkingOrderHandoffV1> {
        let owner = self.order_execution.as_ref()?;
        let undispatched = |event: &CarryEventV1| {
            self.clock
                .registered_dispatch_v1(event.event_id)
                .is_some_and(|(_, dispatch)| dispatch.is_none())
        };
        let mut scheduled: Vec<_> = self
            .economic
            .values()
            .filter(|event| {
                ((include_pending_exchange
                    && scheduled_input(event)
                    && authorization_operation(event).is_none())
                    || matches!(
                        event.action,
                        CarryActionV1::Order(
                            OrderActionV1::Submit(_)
                                | OrderActionV1::CommandArrival(_)
                                | OrderActionV1::Expire { .. }
                        )
                    ))
                    && undispatched(event)
            })
            .cloned()
            .collect();
        let authorities = batch_authority(&scheduled);
        if !authorities.is_empty() {
            scheduled.extend(
                self.economic
                    .values()
                    .filter(|event| {
                        authorization_operation(event)
                            .is_some_and(|op| authorities.contains_key(&op))
                            && undispatched(event)
                    })
                    .cloned(),
            );
            scheduled.sort_by_key(|event| event.event_id);
        }
        if scheduled
            .iter()
            .filter(|event| scheduled_input(event))
            .any(|event| {
                event.causes.iter().any(|id| {
                    self.economic.get(id).is_none_or(|cause| {
                        !matches!(
                            &cause.action,
                            CarryActionV1::Order(
                                OrderActionV1::Configure { .. }
                                    | OrderActionV1::ConfigureRiskObservations(_)
                                    | OrderActionV1::ConfigureRiskObservationsV2(_)
                                    | OrderActionV1::ConfigureBusinessResponses(_)
                                    | OrderActionV1::ImportWorkingOrdersV1 { .. }
                                    | OrderActionV1::ImportModeledWorkingOrdersV1 { .. }
                                    | OrderActionV1::ImportAccountReceiptsV2 { .. }
                            )
                        )
                    })
                })
            })
            || owner.orders.is_empty() && owner.profile.report_mode != ReportModeV1::Incremental
        {
            return None;
        }
        for event in scheduled.iter_mut().filter(|event| scheduled_input(event)) {
            // The import seed loads the already configured response plan.
            // No new ConfigureBusinessResponses runs in the successor.
            event.causes.retain(|id| {
                !self.economic.get(id).is_some_and(|cause| {
                    matches!(
                        cause.action,
                        CarryActionV1::Order(OrderActionV1::ConfigureBusinessResponses(_))
                    )
                })
            });
        }
        let scheduled_rows = scheduled
            .iter()
            .map(|event| scheduled_orders(event).count().max(1))
            .sum::<usize>();
        let budget =
            budget.checked_sub(owner.orders.len() + owner.commands.len() + scheduled_rows)?;
        let feedback = self.capture_order_feedback_context(observed_at, budget)?;
        Some(WorkingOrderHandoffV1 {
            feedback,
            orders: owner
                .orders
                .iter()
                .map(|(_, order)| order.clone())
                .collect(),
            commands: owner.commands.values().cloned().collect(),
            scheduled,
            reservations: self
                .account
                .state()
                .reservations
                .values()
                .cloned()
                .collect(),
            next_priority: owner.next_priority,
            next_operation: owner.next_operation,
            ordinal_offset: self
                .imported_working_orders()
                .map_or(0, |value| value.ordinal_offset)
                .checked_add(u64::try_from(self.clock.dispatched_count()).ok()?)?,
        })
    }
}
