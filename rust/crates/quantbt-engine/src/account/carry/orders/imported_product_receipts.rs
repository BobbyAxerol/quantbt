//! Import already-booked account effects into the normal delayed client projection.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, received_v1::{ReceivedFinancialFactV1, ReceivedProjectionV1}},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;
use std::{borrow::Cow, collections::{BTreeMap, BTreeSet}};

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("imported account receipt differs from sealed predecessor")
}

pub(super) fn legacy_product_receipts(rows: &[ImportedProductReceiptV1]) -> Vec<ImportedCashReceiptV1> {
    rows.iter().map(|row| ImportedCashReceiptV1 {
        predecessor_event: row.predecessor_event, original_event: row.original_event, source_event: row.source_event,
        kind: ImportedCashReceiptKindV1::Product, account: Some(row.account), affected: vec![row.account],
        economic_at: row.economic_at, available_at: row.available_at, received_at: row.received_at,
        operation_ids: row.operation_ids.clone(), effects: row.effects.clone(),
    }).collect()
}

fn times(receipt: &ImportedCashReceiptV1) -> EventTimesV1 {
    EventTimesV1 { economic: TimestampNs(receipt.economic_at), available: TimestampNs(receipt.available_at),
        received: TimestampNs(receipt.received_at) }
}

fn report(receipt: &ImportedCashReceiptV1, cause: u64, report_id: u64) -> ReceivedAccountReportV1 {
    ReceivedAccountReportV1 { report_id, source_event_id: cause, operation_ids: receipt.operation_ids.clone(),
        economic_at: receipt.economic_at, available_at: receipt.available_at, received_at: receipt.received_at }
}

fn effects(receipt: &ImportedCashReceiptV1) -> FinancialEffectsV1 {
    FinancialEffectsV1 { balances: receipt.effects.clone(), positions: Vec::new() }
}

impl CarrySessionV1 {
    fn imported_received_opening(&self, opening_at: i64, receipts: &[ImportedCashReceiptV1]) -> FinancialResult<FinancialStateV1> {
        if receipts.is_empty() || receipts.len() > 4096 { return Err(invalid()); }
        let mut known = self.account.opening.clone();
        let mut unseen = BTreeMap::<BalanceKeyV1, [i128; 7]>::new();
        let mut seen = BTreeSet::new();
        let mut prev = None;
        for row in receipts {
            let sequence = (row.received_at, row.predecessor_event);
            if prev.is_some_and(|previous| previous >= sequence) || !seen.insert(row.predecessor_event)
                || row.economic_at > row.available_at || row.available_at > opening_at || row.received_at <= opening_at
                || row.source_event >= CARRY_OPERATION_BASE / 16
            { return Err(invalid()); }
            prev = Some(sequence);
            let root_id = CARRY_OPERATION_BASE + row.source_event * 16;
            use ImportedCashReceiptKindV1 as Kind;
            let shape = match row.kind {
                Kind::Product => row.operation_ids == [root_id] || row.operation_ids == [root_id, root_id + 14],
                Kind::Funding => row.operation_ids == [root_id] || row.operation_ids == [root_id + 14]
                    || row.operation_ids == [root_id, root_id + 14],
                Kind::Transfer => row.operation_ids == [row.source_event],
            };
            let mut owners = row.effects.iter().map(|effect| effect.key.0);
            let net_zero_funding = row.effects.is_empty() && row.kind == Kind::Funding
                && row.operation_ids == [root_id, root_id + 14];
            let account = if net_zero_funding { row.account }
                else { owners.next().filter(|first| owners.all(|owner| owner == *first)) };
            if !shape || (row.effects.is_empty() && !net_zero_funding) || row.account != account || match row.kind {
                Kind::Product | Kind::Funding => row.affected.as_slice() != [account.ok_or_else(invalid)?],
                Kind::Transfer => row.affected.len() != 2 || row.affected[0] >= row.affected[1],
            } || row.affected.iter().any(|owner| !self.account.plan.accounts.contains(owner)) { return Err(invalid()); }
            let mut keys = BTreeSet::new();
            let mut settled = 0;
            for effect in &row.effects {
                self.account.validate_key(effect.key)?;
                let delta = effect.after.fields();
                if !row.affected.contains(&effect.key.0) || !keys.insert(effect.key)
                    || effect.before != NativeBalanceV1::default() || delta[1..5] != [0; 4]
                    || delta.iter().all(|value| *value == 0)
                    || match row.kind {
                        Kind::Product => delta[5] > 0 || delta[6] > 0,
                        Kind::Funding => delta[5] != 0 || delta[6] != 0,
                        Kind::Transfer => delta[6] != 0,
                    }
                { return Err(invalid()); }
                settled += usize::from(delta[5] != 0) + usize::from(delta[6] != 0);
                let cells = unseen.entry(effect.key).or_default();
                for (sum, value) in cells.iter_mut().zip(delta) { *sum += i128::from(value); }
            }
            if settled != usize::from(row.kind != Kind::Funding) { return Err(invalid()); }
        }
        for (key, deltas) in unseen {
            let actual = known.balances.get(&key).copied().unwrap_or_default().fields();
            let mut counts = [0i64; 7];
            for ((known, actual), delta) in counts.iter_mut().zip(actual).zip(deltas) {
                *known = i64::try_from(i128::from(actual) - delta).map_err(|_| FinancialErrorV1::Overflow)?;
            }
            let [available, reserved, locked, principal, interest, receivable, payable] = counts;
            known.balances.insert(key, NativeBalanceV1 { available, reserved, locked, principal, interest, receivable, payable });
        }
        Ok(known)
    }

    pub(super) fn import_cash_receipts(&mut self, event: &CarryEventV1, receipts: &[ImportedCashReceiptV1]) -> FinancialResult<()> {
        let opening = self.imported_received_opening(event.available_at, receipts)?;
        let order = self.order_execution.as_ref().ok_or_else(invalid)?;
        let limit = order.profile.maximum_orders * order.profile.maximum_reports_per_order;
        if !order.reports.is_empty() || !order.account_reports.is_empty() || self.account.operation_count() != 0
            || order.received.delivered_count() != 0 || receipts.len() > limit
        { return Err(invalid()); }
        let received = ReceivedProjectionV1::new(&opening, event.available_at, limit)?;
        let start = order.next_account_report;
        let next_report = start.checked_add(receipts.len() as u64).ok_or(FinancialErrorV1::Overflow)?;
        let generation = order.generation.checked_add(receipts.len() as u64).ok_or(FinancialErrorV1::Overflow)?;
        let feedback = order.next_event;
        let actions = receipts.iter().enumerate().map(|(index, receipt)|
            (OrderActionV1::AccountFeedback { report_id: start + index as u64 }, times(receipt))).collect();
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        let order = self.order_execution.as_mut().expect("validated order owner");
        order.received_opening = opening;
        order.received = received;
        for (index, receipt) in receipts.iter().enumerate() {
            let local = start + index as u64;
            order.account_reports.insert(local, PendingAccountReportV1 {
                report: report(receipt, event.event_id, local), effects: effects(receipt),
                feedback_event_id: feedback + index as u64, delivered: false,
            });
        }
        order.next_account_report = next_report;
        order.generation = generation;
        Ok(())
    }

    pub(in crate::account::carry) fn validate_imported_product_receipt_checkpoint(&self) -> FinancialResult<()> {
        let mut seeds = self.economic.values().filter_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::ImportProductReceiptsV1(receipts)) =>
                Some((event, Cow::Owned(legacy_product_receipts(receipts)))),
            CarryActionV1::Order(OrderActionV1::ImportCashReceiptsV1(receipts)) =>
                Some((event, Cow::Borrowed(receipts.as_slice()))),
            _ => None,
        });
        let Some((seed, receipts)) = seeds.next() else { return Ok(()); };
        if seeds.next().is_some() { return Err(invalid()); }
        let (_, seed_dispatch) = self.clock.registered_dispatch_v1(seed.event_id).ok_or_else(invalid)?;
        if seed_dispatch.is_none() { return Ok(()); }
        let order = self.order_execution.as_ref().ok_or_else(invalid)?;
        let opening = self.imported_received_opening(seed.available_at, &receipts)?;
        let entries: Vec<_> = order.account_reports.values()
            .filter(|entry| entry.report.source_event_id == seed.event_id).collect();
        if entries.len() != receipts.len() || opening != order.received_opening { return Err(invalid()); }
        for (entry, receipt) in entries.into_iter().zip(receipts.iter()) {
            let (node, dispatch) = self.clock.registered_dispatch_v1(entry.feedback_event_id).ok_or_else(invalid)?;
            if entry.report != report(receipt, seed.event_id, entry.report.report_id) || entry.effects != effects(receipt)
                || node.actor != ActorV1::Client || node.phase != ClockPhaseV1::Feedback || node.times != times(receipt)
                || node.causes != [EventIdV1(seed.event_id)] || entry.delivered != dispatch.is_some()
            { return Err(invalid()); }
        }
        let mut delivered = BTreeMap::new();
        for (id, fact) in order.reports.values().filter(|row| row.delivered).map(|row| {
            let report = &row.report;
            (row.feedback_event_id, ReceivedFinancialFactV1 { report_id: report.report_id,
                economic_at: report.economic_at, available_at: report.available_at, received_at: report.received_at,
                effects: row.effects.clone() })
        }).chain(order.account_reports.values().filter(|row| row.delivered).map(|row| {
            let report = &row.report;
            (row.feedback_event_id, ReceivedFinancialFactV1 { report_id: report.report_id,
                economic_at: report.economic_at, available_at: report.available_at, received_at: report.received_at,
                effects: row.effects.clone() })
        })) {
            let (_, dispatch) = self.clock.registered_dispatch_v1(id).ok_or_else(invalid)?;
            if delivered.insert(dispatch.ok_or_else(invalid)?, fact).is_some() { return Err(invalid()); }
        }
        let mut received = ReceivedProjectionV1::new(&opening, seed.available_at,
            order.profile.maximum_orders * order.profile.maximum_reports_per_order)?;
        for fact in delivered.into_values() {
            let at = fact.received_at;
            if !received.deliver(fact, at)? { return Err(invalid()); }
        }
        if received != order.received { return Err(invalid()); }
        Ok(())
    }
}
