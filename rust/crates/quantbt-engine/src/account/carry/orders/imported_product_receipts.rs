//! Import already-booked account effects into the normal delayed client projection.
use super::reports::report_times;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        execution_v1::*,
        received_v1::{ReceivedFinancialFactV1, ReceivedProjectionV1},
    },
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;
use std::{
    borrow::Cow,
    collections::{BTreeMap, BTreeSet},
};

#[derive(Clone, Copy)]
pub(super) enum WorkingReceiptHandoff<'a> {
    Recorded(&'a WorkingOrderHandoffV1),
    Modeled(&'a ModeledWorkingOrderHandoffV1),
}

impl<'a> WorkingReceiptHandoff<'a> {
    fn book(self) -> &'a WorkingOrderHandoffV1 {
        match self {
            Self::Recorded(row) => row,
            Self::Modeled(row) => &row.book,
        }
    }
}

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("imported account receipt differs from sealed predecessor")
}

pub(super) fn legacy_product_receipts(
    rows: &[ImportedProductReceiptV1],
) -> Vec<ImportedCashReceiptV1> {
    rows.iter()
        .map(|row| ImportedCashReceiptV1 {
            predecessor_event: row.predecessor_event,
            original_event: row.original_event,
            source_event: row.source_event,
            kind: ImportedCashReceiptKindV1::Product,
            account: Some(row.account),
            affected: vec![row.account],
            economic_at: row.economic_at,
            available_at: row.available_at,
            received_at: row.received_at,
            operation_ids: row.operation_ids.clone(),
            effects: row.effects.clone(),
        })
        .collect()
}

fn times(receipt: &ImportedCashReceiptV1) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(receipt.economic_at),
        available: TimestampNs(receipt.available_at),
        received: TimestampNs(receipt.received_at),
    }
}

fn report(receipt: &ImportedCashReceiptV1, cause: u64, report_id: u64) -> ReceivedAccountReportV1 {
    ReceivedAccountReportV1 {
        report_id,
        source_event_id: cause,
        operation_ids: receipt.operation_ids.clone(),
        economic_at: receipt.economic_at,
        available_at: receipt.available_at,
        received_at: receipt.received_at,
    }
}

fn effects(
    receipt: &ImportedCashReceiptV1,
    positions: &BTreeMap<u64, FinancialPositionEffectV1>,
) -> FinancialEffectsV1 {
    FinancialEffectsV1 {
        balances: receipt.effects.clone(),
        positions: positions
            .get(&receipt.predecessor_event)
            .copied()
            .into_iter()
            .collect(),
    }
}

impl CarrySessionV1 {
    fn imported_received_opening(
        &self,
        opening_at: i64,
        receipts: &[ImportedCashReceiptV1],
        positions: &BTreeMap<u64, FinancialPositionEffectV1>,
        terminal: Option<&TerminalOrderFeedbackV1>,
        working: Option<WorkingReceiptHandoff<'_>>,
    ) -> FinancialResult<FinancialStateV1> {
        if (receipts.is_empty() && terminal.is_none()) || receipts.len() > 4096 {
            return Err(invalid());
        }
        let mut known = self.account.opening.clone();
        let mut unseen = BTreeMap::<BalanceKeyV1, [i128; 7]>::new();
        let mut unseen_positions = BTreeMap::<PositionKeyV1, i128>::new();
        let mut position_count = 0;
        let mut seen = BTreeSet::new();
        let mut prev = None;
        for row in receipts {
            let sequence = (row.received_at, row.predecessor_event);
            if prev.is_some_and(|previous| previous >= sequence)
                || !seen.insert(row.predecessor_event)
                || row.economic_at > row.available_at
                || row.available_at > opening_at
                || row.received_at <= opening_at
                || row.source_event >= CARRY_OPERATION_BASE / 16
            {
                return Err(invalid());
            }
            prev = Some(sequence);
            let root_id = CARRY_OPERATION_BASE + row.source_event * 16;
            use ImportedCashReceiptKindV1 as Kind;
            let shape = match row.kind {
                Kind::Product => {
                    row.operation_ids == [root_id] || row.operation_ids == [root_id, root_id + 14]
                }
                Kind::Funding => {
                    row.operation_ids == [root_id]
                        || row.operation_ids == [root_id + 14]
                        || row.operation_ids == [root_id, root_id + 14]
                }
                Kind::Transfer | Kind::Position | Kind::PositionCorrection => {
                    row.operation_ids == [row.source_event]
                }
                Kind::ProductExpiry => match row.operation_ids.as_slice() {
                    [root, tail @ ..] if *root == root_id => {
                        let releases = tail.strip_prefix(&[root_id + 14]).unwrap_or(tail);
                        releases
                            .iter()
                            .all(|id| ((1 << 61)..CARRY_OPERATION_BASE).contains(id))
                            && releases.windows(2).all(|pair| pair[0] < pair[1])
                    }
                    _ => false,
                },
                Kind::PositionClaimCorrection => match row.operation_ids.as_slice() {
                    [source, tail @ ..]
                        if *source == row.source_event
                            && !tail.is_empty()
                            && tail.len() <= 4095 =>
                    {
                        tail.iter().all(|&id| {
                            (CARRY_OPERATION_BASE..1 << 63).contains(&id) && id % 16 == 15
                        }) && tail.windows(2).all(|pair| pair[0] < pair[1])
                    }
                    _ => false,
                },
            };
            let mut owners = row.effects.iter().map(|effect| effect.key.0);
            let net_zero_funding = row.effects.is_empty()
                && row.kind == Kind::Funding
                && row.operation_ids == [root_id, root_id + 14];
            let position = positions.get(&row.predecessor_event);
            if !matches!(
                row.kind,
                Kind::PositionCorrection | Kind::PositionClaimCorrection
            ) && matches!(row.kind, Kind::Position | Kind::ProductExpiry) != position.is_some()
            {
                return Err(invalid());
            }
            let account = if let Some(cell) = position {
                self.account.validate_position(cell.key.0, cell.key.1)?;
                if cell.before == cell.after
                    || (row.kind == Kind::Position && cell.before.lots == cell.after.lots)
                    || (row.kind == Kind::ProductExpiry
                        && (cell.before.lots == 0 || cell.after.lots != 0))
                    || !cell.before.average_entry.is_finite()
                    || !cell.after.average_entry.is_finite()
                {
                    return Err(invalid());
                }
                position_count += 1;
                *unseen_positions.entry(cell.key).or_default() +=
                    i128::from(cell.after.lots) - i128::from(cell.before.lots);
                Some(cell.key.0)
            } else if net_zero_funding {
                row.account
            } else {
                owners
                    .next()
                    .filter(|first| owners.all(|owner| owner == *first))
            };
            if !shape
                || (row.effects.is_empty() && !net_zero_funding && position.is_none())
                || row.account != account
                || match row.kind {
                    Kind::Product
                    | Kind::Funding
                    | Kind::Position
                    | Kind::PositionCorrection
                    | Kind::PositionClaimCorrection
                    | Kind::ProductExpiry => {
                        row.affected.as_slice() != [account.ok_or_else(invalid)?]
                    }
                    Kind::Transfer => row.affected.len() != 2 || row.affected[0] >= row.affected[1],
                }
                || row
                    .affected
                    .iter()
                    .any(|owner| !self.account.plan.accounts.contains(owner))
            {
                return Err(invalid());
            }
            let mut keys = BTreeSet::new();
            let mut settled = 0;
            for effect in &row.effects {
                self.account.validate_key(effect.key)?;
                let delta = effect.after.fields();
                if !row.affected.contains(&effect.key.0)
                    || !keys.insert(effect.key)
                    || effect.before != NativeBalanceV1::default()
                    || delta[2..5] != [0; 3]
                    || (row.kind != Kind::ProductExpiry && delta[1] != 0)
                    || delta.iter().all(|value| *value == 0)
                    || match row.kind {
                        Kind::Product => delta[5] > 0 || delta[6] > 0,
                        Kind::Funding | Kind::Position | Kind::PositionCorrection => {
                            delta[5] != 0 || delta[6] != 0
                        }
                        Kind::Transfer => delta[6] != 0,
                        Kind::PositionClaimCorrection => false,
                        Kind::ProductExpiry => delta[1] > 0 || delta[5] < 0 || delta[6] < 0,
                    }
                {
                    return Err(invalid());
                }
                settled += usize::from(delta[5] != 0) + usize::from(delta[6] != 0);
                let cells = unseen.entry(effect.key).or_default();
                for (sum, value) in cells.iter_mut().zip(delta) {
                    *sum += i128::from(value);
                }
            }
            if match row.kind {
                Kind::PositionClaimCorrection => false,
                Kind::ProductExpiry => settled > 1,
                _ => settled != usize::from(matches!(row.kind, Kind::Product | Kind::Transfer)),
            } {
                return Err(invalid());
            }
        }
        if position_count != positions.len() {
            return Err(invalid());
        }
        if let Some(terminal) = terminal {
            match working {
                Some(WorkingReceiptHandoff::Recorded(row)) => row.validate()?,
                Some(WorkingReceiptHandoff::Modeled(row)) => row.validate()?,
                None => terminal.validate()?,
            }
            if terminal.observed_at != opening_at {
                return Err(invalid());
            }
            let order = self.order_execution.as_ref().ok_or_else(invalid)?;
            for row in &terminal.rows {
                if row
                    .report
                    .account
                    .is_none_or(|owner| !self.account.plan.accounts.contains(&owner))
                    || row
                        .report
                        .symbol
                        .is_none_or(|symbol| !order.bindings.contains_key(&symbol))
                {
                    return Err(invalid());
                }
            }
            for row in terminal.pending_rows() {
                if !seen.insert(row.predecessor_event) {
                    return Err(invalid());
                }
                let mut keys = BTreeSet::new();
                for cell in &row.effects.balances {
                    self.account.validate_key(cell.key)?;
                    if !keys.insert(cell.key) {
                        return Err(invalid());
                    }
                    let values = unseen.entry(cell.key).or_default();
                    for ((sum, before), after) in values
                        .iter_mut()
                        .zip(cell.before.fields())
                        .zip(cell.after.fields())
                    {
                        *sum += i128::from(after) - i128::from(before);
                    }
                }
                let mut keys = BTreeSet::new();
                for cell in &row.effects.positions {
                    if !keys.insert(cell.key)
                        || self
                            .account
                            .plan
                            .instruments
                            .get(cell.key.1.0 as usize)
                            .is_none()
                    {
                        return Err(invalid());
                    }
                    *unseen_positions.entry(cell.key).or_default() +=
                        i128::from(cell.after.lots) - i128::from(cell.before.lots);
                }
            }
        }
        for (key, deltas) in unseen {
            let actual = known
                .balances
                .get(&key)
                .copied()
                .unwrap_or_default()
                .fields();
            let mut counts = [0i64; 7];
            for ((known, actual), delta) in counts.iter_mut().zip(actual).zip(deltas) {
                *known = i64::try_from(i128::from(actual) - delta)
                    .map_err(|_| FinancialErrorV1::Overflow)?;
            }
            let [
                available,
                reserved,
                locked,
                principal,
                interest,
                receivable,
                payable,
            ] = counts;
            known.balances.insert(
                key,
                NativeBalanceV1 {
                    available,
                    reserved,
                    locked,
                    principal,
                    interest,
                    receivable,
                    payable,
                },
            );
        }
        for (key, delta) in unseen_positions {
            let row = known.positions.entry(key).or_default();
            row.lots = i64::try_from(i128::from(row.lots) - delta)
                .map_err(|_| FinancialErrorV1::Overflow)?;
        }
        Ok(known)
    }

    pub(super) fn import_cash_receipts(
        &mut self,
        event: &CarryEventV1,
        receipts: &[ImportedCashReceiptV1],
    ) -> FinancialResult<()> {
        self.import_received_receipts(event, receipts, &BTreeMap::new(), None, None)
    }

    pub(super) fn import_terminal_order_receipts(
        &mut self,
        event: &CarryEventV1,
        terminal: &TerminalOrderFeedbackV1,
        receipts: &[ImportedCashReceiptV1],
    ) -> FinancialResult<()> {
        self.import_received_receipts(event, receipts, &BTreeMap::new(), Some(terminal), None)
    }

    pub(super) fn import_working_orders(
        &mut self,
        event: &CarryEventV1,
        working: &WorkingOrderHandoffV1,
        receipts: &[ImportedCashReceiptV1],
    ) -> FinancialResult<()> {
        self.import_received_receipts(
            event,
            receipts,
            &BTreeMap::new(),
            Some(&working.feedback),
            Some(WorkingReceiptHandoff::Recorded(working)),
        )
    }

    pub(super) fn import_modeled_working_orders(
        &mut self,
        event: &CarryEventV1,
        working: &ModeledWorkingOrderHandoffV1,
        receipts: &[ImportedCashReceiptV1],
    ) -> FinancialResult<()> {
        if self.mode != FinancialAdmissionV1::ModelProposal {
            return Err(invalid());
        }
        self.import_received_receipts(
            event,
            receipts,
            &BTreeMap::new(),
            Some(&working.book.feedback),
            Some(WorkingReceiptHandoff::Modeled(working)),
        )
    }

    pub(super) fn import_received_receipts(
        &mut self,
        event: &CarryEventV1,
        receipts: &[ImportedCashReceiptV1],
        positions: &BTreeMap<u64, FinancialPositionEffectV1>,
        terminal: Option<&TerminalOrderFeedbackV1>,
        working: Option<WorkingReceiptHandoff<'_>>,
    ) -> FinancialResult<()> {
        let opening = self.imported_received_opening(
            event.available_at,
            receipts,
            positions,
            terminal,
            working,
        )?;
        let order = self.order_execution.as_ref().ok_or_else(invalid)?;
        let limit = order.profile.maximum_orders * order.profile.maximum_reports_per_order;
        let all_rows = receipts.len() + terminal.map_or(0, |packet| packet.rows.len());
        let pending_count =
            receipts.len() + terminal.map_or(0, |packet| packet.pending_rows().count());
        if !order.reports.is_empty()
            || !order.account_reports.is_empty()
            || self.account.operation_count() != 0
            || order.received.delivered_count() != 0
            || all_rows > limit.min(4096)
            || !order.orders.is_empty()
        {
            return Err(invalid());
        }
        let staged = working
            .map(|working| match working {
                WorkingReceiptHandoff::Recorded(row) => row.stage(&self.account, order),
                WorkingReceiptHandoff::Modeled(row) => row.stage(&self.account, order),
            })
            .transpose()?;
        let received = ReceivedProjectionV1::new(&opening, event.available_at, limit)?;
        let start = order.next_account_report;
        let next_report = start
            .checked_add(receipts.len() as u64)
            .ok_or(FinancialErrorV1::Overflow)?;
        let generation = order
            .generation
            .checked_add(pending_count as u64)
            .ok_or(FinancialErrorV1::Overflow)?;
        let mut chronology = Vec::with_capacity(pending_count);
        for (index, receipt) in receipts.iter().enumerate() {
            chronology.push((
                receipt.received_at,
                receipt.predecessor_event,
                start + index as u64,
                times(receipt),
            ));
        }
        if let Some(terminal) = terminal {
            chronology.extend(terminal.pending_rows().map(|row| {
                (
                    row.report.received_at,
                    row.predecessor_event,
                    row.report.report_id,
                    report_times(&row.report),
                )
            }));
        }
        chronology.sort_unstable_by_key(|row| (row.0, row.1));
        let mut feedback = BTreeMap::new();
        let mut actions: Vec<_> = chronology
            .into_iter()
            .enumerate()
            .map(|(index, (_, _, report_id, times))| {
                feedback.insert(report_id, order.next_event + index as u64);
                let action = if report_id >= 1 << 63 {
                    OrderActionV1::AccountFeedback { report_id }
                } else {
                    OrderActionV1::Feedback { report_id }
                };
                (action, times)
            })
            .collect();
        if let Some(working) = working {
            actions.extend(working.book().scheduled_order_actions());
        }
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        let order = self
            .order_execution
            .as_mut()
            .expect("validated order owner");
        if let Some(staged) = staged {
            order.orders = staged.orders;
            order.aliases = staged.aliases;
            order.indexes = staged.indexes;
            order.commands = staged.commands;
            order.next_priority = staged.next_priority;
            order.next_operation = staged.next_operation;
            order.current_liquidity = staged.current_liquidity;
            order.business_plan = staged.business_plan;
            order.business_pending = staged.business_pending;
            order.business_resolved = staged.business_resolved;
        }
        order.received_opening = opening;
        order.received = received;
        for (index, receipt) in receipts.iter().enumerate() {
            let local = start + index as u64;
            order.account_reports.insert(
                local,
                PendingAccountReportV1 {
                    report: report(receipt, event.event_id, local),
                    effects: effects(receipt, positions),
                    feedback_event_id: feedback[&local],
                    delivered: false,
                },
            );
        }
        if let Some(terminal) = terminal {
            if let Some(last) = terminal.rows.last() {
                order.next_report = last.report.report_id + 1;
            }
            for row in terminal.pending_rows() {
                let id = row.report.report_id;
                order
                    .report_ids_by_order
                    .entry(row.report.order_id)
                    .or_default()
                    .push(id);
                if let Some(binding) = row
                    .report
                    .symbol
                    .and_then(|symbol| order.bindings.get(&symbol))
                {
                    order
                        .report_definitions
                        .insert(id, binding.definition_revision);
                }
                order.reports.insert(
                    id,
                    PendingOrderReportV1 {
                        report: row.report.clone(),
                        effects: row.effects.clone(),
                        cause: event.event_id,
                        feedback_event_id: feedback[&id],
                        delivered: false,
                    },
                );
            }
        }
        order.next_account_report = next_report;
        order.generation = generation;
        Ok(())
    }

    pub(in crate::account::carry) fn validate_imported_product_receipt_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let empty = BTreeMap::new();
        let mut seeds = self
            .economic
            .values()
            .filter_map(|event| match &event.action {
                CarryActionV1::Order(OrderActionV1::ImportProductReceiptsV1(receipts)) => Some((
                    event,
                    Cow::Owned(legacy_product_receipts(receipts)),
                    &empty,
                    None,
                    None,
                )),
                CarryActionV1::Order(OrderActionV1::ImportCashReceiptsV1(receipts)) => Some((
                    event,
                    Cow::Borrowed(receipts.as_slice()),
                    &empty,
                    None,
                    None,
                )),
                CarryActionV1::Order(OrderActionV1::ImportTerminalOrderReceiptsV1 {
                    order_reports,
                    cash,
                }) => Some((
                    event,
                    Cow::Borrowed(cash.as_slice()),
                    &empty,
                    Some(order_reports),
                    None,
                )),
                CarryActionV1::Order(OrderActionV1::ImportWorkingOrdersV1 { handoff, cash }) => {
                    Some((
                        event,
                        Cow::Borrowed(cash.as_slice()),
                        &empty,
                        Some(&handoff.feedback),
                        Some(WorkingReceiptHandoff::Recorded(handoff)),
                    ))
                }
                CarryActionV1::Order(OrderActionV1::ImportModeledWorkingOrdersV1 {
                    handoff,
                    cash,
                }) => Some((
                    event,
                    Cow::Borrowed(cash.as_slice()),
                    &empty,
                    Some(&handoff.book.feedback),
                    Some(WorkingReceiptHandoff::Modeled(handoff)),
                )),
                CarryActionV1::Order(OrderActionV1::ImportAccountReceiptsV2 {
                    cash,
                    positions,
                    terminal,
                    working,
                }) => Some((
                    event,
                    Cow::Borrowed(cash.as_slice()),
                    positions,
                    terminal
                        .as_ref()
                        .or_else(|| working.as_ref().map(|handoff| &handoff.feedback)),
                    working.as_deref().map(WorkingReceiptHandoff::Recorded),
                )),
                _ => None,
            });
        let Some((seed, receipts, positions, terminal, working)) = seeds.next() else {
            return Ok(());
        };
        if seeds.next().is_some() {
            return Err(invalid());
        }
        let (_, seed_dispatch) = self
            .clock
            .registered_dispatch_v1(seed.event_id)
            .ok_or_else(invalid)?;
        if seed_dispatch.is_none() {
            return Ok(());
        }
        let order = self.order_execution.as_ref().ok_or_else(invalid)?;
        let opening = self.imported_received_opening(
            seed.available_at,
            &receipts,
            positions,
            terminal,
            working,
        )?;
        let entries: Vec<_> = order
            .account_reports
            .values()
            .filter(|entry| entry.report.source_event_id == seed.event_id)
            .collect();
        if entries.len() != receipts.len() || opening != order.received_opening {
            return Err(invalid());
        }
        for (entry, receipt) in entries.into_iter().zip(receipts.iter()) {
            let (node, dispatch) = self
                .clock
                .registered_dispatch_v1(entry.feedback_event_id)
                .ok_or_else(invalid)?;
            if entry.report != report(receipt, seed.event_id, entry.report.report_id)
                || entry.effects != effects(receipt, positions)
                || node.actor != ActorV1::Client
                || node.phase != ClockPhaseV1::Feedback
                || node.times != times(receipt)
                || node.causes != [EventIdV1(seed.event_id)]
                || entry.delivered != dispatch.is_some()
            {
                return Err(invalid());
            }
        }
        if let Some(terminal) = terminal {
            let entries = order
                .reports
                .values()
                .filter(|entry| entry.cause == seed.event_id);
            if entries.clone().count() != terminal.pending_rows().count() {
                return Err(invalid());
            }
            for (entry, row) in entries.zip(terminal.pending_rows()) {
                let (node, dispatch) = self
                    .clock
                    .registered_dispatch_v1(entry.feedback_event_id)
                    .ok_or_else(invalid)?;
                if entry.report != row.report
                    || entry.effects != row.effects
                    || node.actor != ActorV1::Client
                    || node.phase != ClockPhaseV1::Feedback
                    || node.times != report_times(&row.report)
                    || node.causes != [EventIdV1(seed.event_id)]
                    || entry.delivered != dispatch.is_some()
                {
                    return Err(invalid());
                }
            }
        }
        if let Some(working) = working {
            let active: Vec<_> = self
                .economic
                .values()
                .filter(|event| {
                    event.causes == [seed.event_id]
                        && matches!(
                            event.action,
                            CarryActionV1::Order(
                                OrderActionV1::CommandArrival(_) | OrderActionV1::Expire { .. }
                            )
                        )
                })
                .collect();
            let scheduled = working.book().scheduled_order_actions();
            if active.len() != scheduled.len()
                || active
                    .iter()
                    .zip(scheduled)
                    .any(|(event, (action, times))| {
                        event.action != CarryActionV1::Order(action)
                            || (event.economic_at, event.available_at, event.received_at)
                                != (times.economic.0, times.available.0, times.received.0)
                    })
            {
                return Err(invalid());
            }
            if working
                .book()
                .inherited_inputs()
                .any(|event| self.economic.get(&event.event_id) != Some(&event))
            {
                return Err(invalid());
            }
            if let WorkingReceiptHandoff::Modeled(row) = working {
                if row
                    .inherited_business_events()
                    .any(|event| self.economic.get(&event.event_id) != Some(&event))
                    || order.business_plan != row.business_plan
                {
                    return Err(invalid());
                }
            }
        }
        let mut delivered = BTreeMap::new();
        for (id, fact) in order
            .reports
            .values()
            .filter(|row| row.delivered)
            .map(|row| {
                let report = &row.report;
                (
                    row.feedback_event_id,
                    ReceivedFinancialFactV1 {
                        report_id: report.report_id,
                        economic_at: report.economic_at,
                        available_at: report.available_at,
                        received_at: report.received_at,
                        effects: row.effects.clone(),
                    },
                )
            })
            .chain(
                order
                    .account_reports
                    .values()
                    .filter(|row| row.delivered)
                    .map(|row| {
                        let report = &row.report;
                        (
                            row.feedback_event_id,
                            ReceivedFinancialFactV1 {
                                report_id: report.report_id,
                                economic_at: report.economic_at,
                                available_at: report.available_at,
                                received_at: report.received_at,
                                effects: row.effects.clone(),
                            },
                        )
                    }),
            )
        {
            let (_, dispatch) = self.clock.registered_dispatch_v1(id).ok_or_else(invalid)?;
            if delivered
                .insert(dispatch.ok_or_else(invalid)?, fact)
                .is_some()
            {
                return Err(invalid());
            }
        }
        let mut received = ReceivedProjectionV1::new(
            &opening,
            seed.available_at,
            order.profile.maximum_orders * order.profile.maximum_reports_per_order,
        )?;
        for fact in delivered.into_values() {
            let at = fact.received_at;
            if !received.deliver(fact, at)? {
                return Err(invalid());
            }
        }
        if received != order.received {
            return Err(invalid());
        }
        Ok(())
    }
}
