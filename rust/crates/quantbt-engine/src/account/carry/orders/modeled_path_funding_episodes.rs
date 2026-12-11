//! Episode custody for actual BAR1M funding. No position or cash is replayed.

use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::{
        ModeledBarPathSuffixStepV1, ModeledBarProtectionActionV1, OrderActionV1,
    },
};
use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

const CUSTODY: FinancialErrorV1 = FinancialErrorV1::CommittedOutputIncomplete;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ModeledBarFundingVisitV1 {
    pub source_event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub source_economic_at: i64,
    pub source_available_at: i64,
    pub source_received_at: i64,
    pub visit_event_id: u64,
    pub visit_dispatch: usize,
    pub booked_at: i64,
    pub received_at: i64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ModeledBarFundingEpisodeV1 {
    pub payment_event_id: u64,
    pub revision: u32,
    pub account: AccountId,
    pub instrument: InstrumentId,
    pub position_side: PositionSideV1,
    pub settlement_currency: CurrencyId,
    pub opening_operation_id: Option<u64>,
    pub eligible_lots: i64,
    pub requested_lots: i64,
    pub amount_count: i64,
    pub cash_operation_id: Option<u64>,
    pub account_report_id: Option<u64>,
    pub fixing: ModeledBarFundingVisitV1,
    pub settlement: ModeledBarFundingVisitV1,
}

#[derive(Clone, Copy, Default)]
struct EpisodePosition {
    lots: i64,
    opening: Option<u64>,
}

#[derive(Default)]
struct PaymentTotal {
    revision: u32,
    amount: i64,
    published: bool,
}

impl CarrySessionV1 {
    /// Project exact, received funding facts from retained modeled visits, the
    /// position journal and native cash/account-feedback records. None denotes
    /// no funded modeled owner yet. Financial execution does not depend on this
    /// optional projection.
    pub fn modeled_bar_funding_episodes_v1(
        &self,
        horizon: i64,
    ) -> FinancialResult<Option<Vec<ModeledBarFundingEpisodeV1>>> {
        if !self.modeled_maintenance_enabled() || self.state.entitlements.is_empty() {
            return Ok(None);
        }
        if self.retention != FinancialRetentionV1::Audit {
            return Err(CUSTODY);
        }

        let visits = self.modeled_funding_visits()?;
        let traces = self.modeled_funding_traces(&visits)?;
        let openings = self.modeled_funding_openings(&visits, &traces)?;
        let mut receipts = BTreeMap::new();
        let orders = self.order_execution.as_ref().ok_or(CUSTODY)?;
        for pending in orders.account_reports.values() {
            if visits.contains_key(&pending.report.source_event_id)
                && receipts
                    .insert(pending.report.source_event_id, pending)
                    .is_some()
            {
                return Err(CUSTODY);
            }
        }
        let mut cash = BTreeMap::new();
        let mut cash_operations = BTreeMap::new();
        for entry in self.account.history.iter().filter(|op| {
            matches!(
                op.kind,
                FinancialOperationKindV1::SettledCashflow {
                    channel: SettledCashflowChannelV1::Funding,
                    ..
                }
            )
        }) {
            if !visits.contains_key(&entry.correlation_id)
                || cash_operations
                    .insert(entry.correlation_id, entry)
                    .is_some()
            {
                return Err(CUSTODY);
            }
            cash.insert(entry.operation_id, None);
        }
        for posting in self.account.postings() {
            if let Some(known) = cash.get_mut(&posting.operation_id)
                && known.replace(posting).is_some()
            {
                return Err(CUSTODY);
            }
        }

        let mut totals = BTreeMap::<u64, PaymentTotal>::new();
        let mut rows = Vec::new();
        let mut consumed_cash = 0;
        let mut ordered: Vec<_> = visits.values().collect();
        ordered.sort_unstable_by_key(|visit| visit.visit_dispatch);
        for &settlement in ordered {
            let event = &self.economic[&settlement.source_event_id];
            let (payment_event_id, entitlement_id) = match event.action {
                CarryActionV1::FundingPayment { entitlement, .. } if event.revision == 0 => {
                    (event.event_id, entitlement)
                }
                CarryActionV1::FundingCorrection { payment, .. } if event.revision > 0 => {
                    let paid = self.state.funding_payments.get(&payment).ok_or(CUSTODY)?;
                    (payment, paid.entitlement)
                }
                CarryActionV1::FundingEntitlement { .. }
                | CarryActionV1::FundingEntitlementBySide { .. } => continue,
                _ => return Err(CUSTODY),
            };
            let (key, opening_operation_id) = *openings.get(&entitlement_id).ok_or(CUSTODY)?;
            let fixing = visits[&entitlement_id];
            let entitlement = &self.state.entitlements[&entitlement_id];
            let trace = traces[&event.event_id];
            let (account, instrument, position_side) = split_position_key_v1(key)?;
            let currency = self.account.plan.instruments[instrument.0 as usize].settlement;
            if !entitlement.paid
                || fixing.visit_dispatch >= settlement.visit_dispatch
                || trace.account != Some(account)
                || trace.currency != Some(currency)
                || trace.eligible_count != entitlement.lots
                || trace.requested_count != entitlement.requested_lots
            {
                return Err(CUSTODY);
            }

            let mut received = settlement.received_at <= horizon;
            let (cash_operation_id, account_report_id) = if trace.amount_count == 0 {
                if cash_operations.contains_key(&event.event_id)
                    || receipts.contains_key(&event.event_id)
                {
                    return Err(CUSTODY);
                }
                (None, None)
            } else {
                let operation = cash_operations.get(&event.event_id).ok_or(CUSTODY)?;
                let posting = cash
                    .get(&operation.operation_id)
                    .and_then(|entry| *entry)
                    .ok_or(CUSTODY)?;
                let pending = receipts.get(&event.event_id).ok_or(CUSTODY)?;
                let report = &pending.report;
                let (feedback, dispatched) = self
                    .clock
                    .registered_dispatch_v1(pending.feedback_event_id)
                    .ok_or(CUSTODY)?;
                if !matches!(operation.kind, FinancialOperationKindV1::SettledCashflow {
                    account: owner,
                    amount,
                    channel: SettledCashflowChannelV1::Funding,
                } if owner == account && amount.currency == currency && amount.count == trace.amount_count)
                    || operation.economic_at != settlement.booked_at
                    || operation.available_at != settlement.booked_at
                    || operation.revision != event.revision
                    || posting.source_event_id != operation.source_event_id
                    || posting.economic_at != settlement.booked_at
                    || posting.available_at != settlement.booked_at
                    || posting.account != account
                    || posting.currency != currency
                    || posting.bucket != BalanceBucketV1::Available
                    || posting.before_count.checked_add(trace.amount_count)
                        != Some(posting.after_count)
                    || report.operation_ids.as_slice() != [operation.operation_id]
                    || report.economic_at != settlement.booked_at
                    || report.available_at != settlement.booked_at
                    || report.received_at != settlement.received_at
                    || feedback.times.received.0 != settlement.received_at
                    || pending.delivered != dispatched.is_some()
                    || dispatched.is_some_and(|order| order <= settlement.visit_dispatch)
                {
                    return Err(CUSTODY);
                }
                consumed_cash += 1;
                received &= pending.delivered;
                (Some(operation.operation_id), Some(report.report_id))
            };

            let total = if event.revision == 0 {
                if totals
                    .insert(payment_event_id, PaymentTotal::default())
                    .is_some()
                {
                    return Err(CUSTODY);
                }
                totals.get_mut(&payment_event_id).ok_or(CUSTODY)?
            } else {
                let prior = totals.get_mut(&payment_event_id).ok_or(CUSTODY)?;
                if prior.revision.checked_add(1) != Some(event.revision)
                    || (received && !prior.published)
                {
                    return Err(CUSTODY);
                }
                prior
            };
            total.revision = event.revision;
            total.amount = total
                .amount
                .checked_add(trace.amount_count)
                .ok_or(FinancialErrorV1::Overflow)?;
            total.published = received;
            if !received {
                continue;
            }
            if fixing.received_at > horizon {
                return Err(CUSTODY);
            }
            rows.push(ModeledBarFundingEpisodeV1 {
                payment_event_id,
                revision: event.revision,
                account,
                instrument,
                position_side,
                settlement_currency: currency,
                opening_operation_id,
                eligible_lots: entitlement.lots,
                requested_lots: entitlement.requested_lots,
                amount_count: trace.amount_count,
                cash_operation_id,
                account_report_id,
                fixing,
                settlement,
            });
        }

        if consumed_cash != cash_operations.len()
            || receipts.len() != cash_operations.len()
            || totals.len() != self.state.funding_payments.len()
            || self.state.funding_payments.iter().any(|(id, payment)| {
                totals.get(id).is_none_or(|total| {
                    total.revision != payment.revision || total.amount != payment.amount
                })
            })
        {
            return Err(CUSTODY);
        }
        Ok(Some(rows))
    }

    fn modeled_funding_visits(&self) -> FinancialResult<BTreeMap<u64, ModeledBarFundingVisitV1>> {
        let mut visits = BTreeMap::new();
        for row in self.economic.values() {
            let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                symbol,
                agenda,
                next,
                cursor,
                action:
                    ModeledBarProtectionActionV1::Plain(
                        step @ ModeledBarPathSuffixStepV1::Funding { source_event },
                    ),
                failed: false,
            }) = &row.action
            else {
                continue;
            };
            let (_, Some(visit_dispatch)) = self
                .clock
                .registered_dispatch_v1(row.event_id)
                .ok_or(CUSTODY)?
            else {
                continue;
            };
            let agenda = self.economic.get(agenda).ok_or(CUSTODY)?;
            let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionAgendaV1 {
                symbol: owner,
                steps,
                failed: false,
            }) = &agenda.action
            else {
                return Err(CUSTODY);
            };
            let source = self.modeled_suffix_source(agenda, *symbol)?;
            let bar = self.economic.get(&source.event_id).ok_or(CUSTODY)?;
            let raw = self.modeled_risk_input(&source, *source_event)?;
            if *owner != *symbol
                || row.causes.as_slice() != [source.event_id]
                || row.available_at != source.close_at
                || source.arrival_boundary(raw.available_at)?.start != *cursor
                || next
                    .checked_sub(1)
                    .and_then(|index| steps.get(index as usize))
                    .is_none_or(|(at, bound)| at != cursor || bound != step)
            {
                return Err(CUSTODY);
            }
            let received_at = raw.received_at.max(self.nominal_model_receipt(bar)?);
            let visit = ModeledBarFundingVisitV1 {
                source_event_id: raw.event_id,
                source_id: raw.source_id,
                source_sequence: raw.source_sequence,
                source_economic_at: raw.economic_at,
                source_available_at: raw.available_at,
                source_received_at: raw.received_at,
                visit_event_id: row.event_id,
                visit_dispatch,
                booked_at: source.close_at,
                received_at,
            };
            if visits.insert(*source_event, visit).is_some() {
                return Err(CUSTODY);
            }
        }
        Ok(visits)
    }

    fn modeled_funding_traces<'a>(
        &'a self,
        visits: &BTreeMap<u64, ModeledBarFundingVisitV1>,
    ) -> FinancialResult<BTreeMap<u64, &'a CarryTraceV1>> {
        let mut traces = BTreeMap::new();
        for trace in &self.report.trace {
            if let Some(visit) = visits.get(&trace.event_id)
                && (trace.disposition != CarryDispositionV1::Applied
                    || trace.economic_at != visit.booked_at
                    || trace.available_at != visit.booked_at
                    || traces.insert(trace.event_id, trace).is_some())
            {
                return Err(CUSTODY);
            }
        }
        if traces.len() != visits.len() {
            return Err(CUSTODY);
        }
        Ok(traces)
    }

    fn modeled_funding_openings(
        &self,
        visits: &BTreeMap<u64, ModeledBarFundingVisitV1>,
        traces: &BTreeMap<u64, &CarryTraceV1>,
    ) -> FinancialResult<BTreeMap<u64, (PositionKeyV1, Option<u64>)>> {
        let mut fixings = Vec::new();
        let mut funded_keys = BTreeSet::new();
        for (&id, entitlement) in &self.state.entitlements {
            let key = (entitlement.account, entitlement.instrument);
            let visit = visits.get(&id).ok_or(CUSTODY)?;
            let trace = traces.get(&id).ok_or(CUSTODY)?;
            let (_, instrument, side) = split_position_key_v1(key)?;
            let currency = self
                .account
                .plan
                .instruments
                .get(instrument.0 as usize)
                .ok_or(CUSTODY)?
                .settlement;
            let raw = &self.economic[&id];
            let (source_account, source_instrument, source_side, requested, reference) =
                match raw.action {
                    CarryActionV1::FundingEntitlement {
                        account,
                        instrument,
                        requested_lots,
                        reference,
                    } => (
                        account,
                        instrument,
                        PositionSideV1::Net,
                        requested_lots,
                        reference,
                    ),
                    CarryActionV1::FundingEntitlementBySide {
                        account,
                        instrument,
                        position_side,
                        requested_lots,
                        reference,
                    } => (
                        account,
                        instrument,
                        position_side,
                        requested_lots,
                        reference,
                    ),
                    _ => return Err(CUSTODY),
                };
            if (source_account, source_instrument, source_side) != (key.0, instrument, side)
                || requested != entitlement.requested_lots
                || reference != entitlement.reference
                || trace.account != Some(key.0)
                || trace.currency != Some(currency)
                || trace.requested_count != requested
                || trace.eligible_count != entitlement.lots
                || trace.amount_count != 0
            {
                return Err(CUSTODY);
            }
            funded_keys.insert(key);
            fixings.push((visit.visit_dispatch, id, key, entitlement.lots));
        }
        fixings.sort_unstable_by_key(|fixing| fixing.0);
        let mut inventory: BTreeMap<_, _> = funded_keys
            .iter()
            .map(|key| {
                let opening = self
                    .account
                    .opening
                    .positions
                    .get(key)
                    .copied()
                    .unwrap_or_default();
                (
                    *key,
                    EpisodePosition {
                        lots: opening.lots,
                        opening: None,
                    },
                )
            })
            .collect();
        let mut postings = Vec::new();
        for posting in self.account.position_postings() {
            if !funded_keys.contains(&posting.key) || posting.before.lots == posting.after.lots {
                continue;
            }
            let op = self
                .account
                .applied
                .get(&posting.operation_id)
                .ok_or(CUSTODY)?;
            let cause = op.causation_id.ok_or(CUSTODY)?;
            let (_, Some(dispatch)) = self.clock.registered_dispatch_v1(cause).ok_or(CUSTODY)?
            else {
                return Err(CUSTODY);
            };
            if postings.last().is_some_and(|(last, _, _)| *last > dispatch)
                || op.source_event_id != posting.source_event_id
                || op.economic_at != posting.economic_at
                || op.available_at != posting.available_at
            {
                return Err(CUSTODY);
            }
            postings.push((dispatch, posting, op));
        }
        let mut postings = postings.into_iter().peekable();
        let mut openings = BTreeMap::new();
        for (dispatch, id, key, eligible_lots) in fixings {
            while let Some((_, posting, op)) = postings.next_if(|(before, _, _)| *before < dispatch)
            {
                let position = inventory.get_mut(&posting.key).ok_or(CUSTODY)?;
                if position.lots != posting.before.lots {
                    return Err(CUSTODY);
                }
                let lots = posting.after.lots;
                match (position.lots.signum(), lots.signum()) {
                    (_, 0) => position.opening = None,
                    (prior, current) if prior != current => {
                        let (account, instrument, side, delta, _) =
                            op.kind.position_fill().ok_or(CUSTODY)?;
                        if position_key_v1(account, instrument, side)? != posting.key
                            || position.lots.checked_add(delta) != Some(lots)
                        {
                            return Err(CUSTODY);
                        }
                        position.opening = Some(op.operation_id);
                    }
                    _ => {}
                }
                position.lots = lots;
            }
            let position = inventory.get(&key).ok_or(CUSTODY)?;
            if postings.peek().is_some_and(|(at, _, _)| *at == dispatch)
                || position.lots != eligible_lots
                || (eligible_lots != 0 && position.opening.is_none())
            {
                return Err(CUSTODY);
            }
            openings.insert(id, (key, position.opening));
        }
        Ok(openings)
    }
}
