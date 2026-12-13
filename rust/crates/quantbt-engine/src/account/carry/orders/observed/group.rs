//! One recorded source receipt owns the cumulative and financial correction.
use super::*;
use quantbt_domain::ids::{InstrumentId, OrderHandle};
use std::collections::{BTreeMap, BTreeSet};

type ExecutionLink = ((u64, u64), Option<(u64, u64)>);

struct StagedCorrectionLeg {
    handle: OrderHandle,
    was_working: bool,
    linear: Option<InstrumentId>,
    order: NativeOrderV1,
    report: OrderReportV1,
}

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("invalid recorded correction group")
}

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn order_observed_correction_group(
        &mut self,
        event: &CarryEventV1,
        group: &RecordedCorrectionGroupV1,
    ) -> FinancialResult<()> {
        if group.members.len() < 2 {
            return Err(invalid());
        }
        self.apply_recorded_correction_packet(event, std::slice::from_ref(group))
    }

    pub(in crate::account::carry::orders) fn order_observed_correction_batch(
        &mut self,
        event: &CarryEventV1,
        legs: &[RecordedCorrectionGroupV1],
    ) -> FinancialResult<()> {
        if legs.len() < 2 {
            return Err(invalid());
        }
        self.apply_recorded_correction_packet(event, legs)
    }

    fn apply_recorded_correction_packet(
        &mut self,
        event: &CarryEventV1,
        legs: &[RecordedCorrectionGroupV1],
    ) -> FinancialResult<()> {
        let owner = self.order_execution.as_ref().ok_or_else(invalid)?;
        if owner.business_plan.is_some()
            || !owner.fee_rules.is_empty()
            || owner.definition_history.len() != owner.bindings.len()
            || owner.liquidity.is_some()
            || !owner.algorithms.is_empty()
            || !owner.packages.is_empty()
            || !owner.close_all.is_empty()
            || ((owner.risk.is_some() || owner.risk_observations.is_some())
                && owner.risk_observations
                    != Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1))
        {
            return Err(invalid());
        }
        let count = legs
            .iter()
            .try_fold(0usize, |size, leg| size.checked_add(leg.members.len()))
            .filter(|count| (2..=4096).contains(count))
            .ok_or_else(invalid)?;
        if legs
            .iter()
            .flat_map(|leg| &leg.members)
            .map(|row| row.report.times.economic.0)
            .max()
            != Some(event.economic_at)
        {
            return Err(invalid());
        }
        let first = legs
            .first()
            .and_then(|leg| leg.members.first())
            .ok_or_else(invalid)?;
        let mut order_ids = BTreeSet::new();
        let mut staged = Vec::with_capacity(legs.len());
        let mut operations = Vec::with_capacity(count);
        let mut links = Vec::with_capacity(count);
        for leg in legs {
            let member = leg.members.first().ok_or_else(invalid)?;
            if !order_ids.insert(member.report.order)
                || leg.members.len() > owner.profile.maximum_reports_per_order
            {
                return Err(invalid());
            }
            if let Some(value) =
                self.stage_recorded_correction_leg(event, leg, &mut operations, &mut links)?
            {
                staged.push(value);
            }
        }
        if staged.is_empty() {
            let key = (first.report.order.0, first.report.id.0);
            let cause = owner
                .execution_operations
                .get(&key)
                .copied()
                .flatten()
                .and_then(|(operation, _)| self.account.applied.get(&operation))
                .and_then(|operation| operation.causation_id)
                .ok_or_else(invalid)?;
            let actual = &self.economic.get(&cause).ok_or_else(invalid)?.action;
            return match (actual, &event.action) {
                (CarryActionV1::Order(left), CarryActionV1::Order(right)) if left == right => {
                    Ok(())
                }
                _ => Err(FinancialErrorV1::DuplicateConflict),
            };
        }
        if staged.len() != legs.len() {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if owner
            .execution_operations
            .len()
            .checked_add(count)
            .is_none_or(|n| {
                n > owner.profile.maximum_orders * owner.profile.maximum_reports_per_order
            })
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let batch = legs.len() > 1;
        if batch {
            operations.sort_by_key(|op| (op.economic_at, op.operation_id));
        }
        let mut packet = self.prepare_order_correction_group(&operations, &[])?;
        let balances = packet.preview.effects(&self.account)?;
        self.validate_correction_positions(&staged, &balances)?;
        let boundary = CarryEventV1 {
            economic_at: event.available_at,
            ..event.clone()
        };
        let mut adjustments = Vec::new();
        if batch {
            // All replaced holds are released in the preview before sizing
            // any successor. Untouched orders never contribute their tokens.
            for leg in staged.iter_mut().filter(|leg| leg.was_working) {
                self.release_correction_reserve(
                    &boundary,
                    &leg.order,
                    &packet.preview,
                    &mut adjustments,
                )?;
                leg.order.reservation_id = None;
            }
        } else if staged[0].was_working {
            self.release_correction_reserve(
                &boundary,
                &staged[0].order,
                &packet.preview,
                &mut adjustments,
            )?;
        }
        for leg in staged.iter_mut().filter(|leg| leg.was_working) {
            if leg.order.lifecycle.lifecycle().is_working() {
                let prior = batch.then_some(adjustments.as_slice());
                let remaining = self.order_required_resources_after_group(
                    &leg.order,
                    &boundary,
                    &operations,
                    prior,
                )?;
                leg.order.reservation_id = self.fund_correction_reserve(
                    &boundary,
                    &leg.order,
                    remaining,
                    &mut adjustments,
                )?;
            } else {
                leg.order.reservation_id = None;
            }
        }
        if !adjustments.is_empty() {
            packet = self.prepare_order_correction_group(&operations, &adjustments)?;
        }
        let reports: Vec<_> = staged.iter().map(|leg| leg.report.clone()).collect();
        let effects =
            Self::allocate_correction_effects(&reports, packet.preview.effects(&self.account)?)?;
        self.preflight_order_install(reports.len() * 2, adjustments.len())?;
        self.preflight_order_reports(event.event_id, &reports)?;

        self.commit_order_financial(packet)?;
        self.consume_order_operations(adjustments.len())?;
        for leg in staged {
            self.install_order(leg.handle, leg.order)?;
        }
        self.order_execution
            .as_mut()
            .expect("order owner")
            .execution_operations
            .extend(links);
        for (report, effect) in reports.into_iter().zip(effects) {
            self.publish_order_report(event.event_id, report, effect)?;
        }
        Ok(())
    }

    fn stage_recorded_correction_leg(
        &self,
        event: &CarryEventV1,
        group: &RecordedCorrectionGroupV1,
        operations: &mut Vec<FinancialOperationV1>,
        links: &mut Vec<ExecutionLink>,
    ) -> FinancialResult<Option<StagedCorrectionLeg>> {
        let first = group.members.first().ok_or_else(invalid)?;
        let (handle, old) = self.order_snapshot(first.report.order.0)?;
        if old.quote_budget.is_some() {
            return Err(invalid());
        }
        let linear = match self.order_binding(&old)?.kind {
            OrderInstrumentKindV1::Spot { .. } => None,
            OrderInstrumentKindV1::Position { instrument }
                if old.place.reduce_only
                    && self.account.plan.instruments[instrument.0 as usize].product
                        == FinancialProductV1::Linear =>
            {
                Some(instrument)
            }
            _ => return Err(invalid()),
        };
        let mut members = Vec::with_capacity(group.members.len());
        for member in &group.members {
            let mut report = member.report;
            let authored = member.operation.causation_id.is_some();
            if report.economic_ordinal.is_some()
                || (authored
                    && (!matches!(
                        event.action,
                        CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(_))
                    ) || self
                        .modeled_correction_authority_v3(&member.operation)?
                        .is_none()))
                || (report.times.available.0, report.times.received.0)
                    != (event.available_at, event.received_at)
            {
                return Err(invalid());
            }
            report.economic_ordinal = old
                .lifecycle
                .report_history()
                .iter()
                .find(|row| row.report.id == member.previous)
                .ok_or_else(invalid)?
                .report
                .economic_ordinal;
            validate_recorded_revision_frontier(&old, &report)?;
            members.push((report, member.previous));
        }
        let mut next = old.clone();
        let (effect, deltas) = next
            .lifecycle
            .apply_cumulative_correction_leg(&members, group.frontier)
            .map_err(order_error)?;
        if !effect.applied {
            return Ok(None);
        }
        let from = old.lifecycle.report_history().len();
        let accepted = &next.lifecycle.report_history()[from..];
        let mut fees = BTreeMap::<_, i64>::new();
        for ((member, row), delta) in group.members.iter().zip(accepted).zip(deltas) {
            let delta = i64::try_from(delta).map_err(|_| FinancialErrorV1::Overflow)?;
            let (_, rows, root) = self.bind_recorded_execution(
                &old,
                &row.report,
                row.admission,
                delta,
                &member.operation,
            )?;
            for (currency, count) in rows {
                let total = fees.entry(currency).or_default();
                *total = total.checked_add(count).ok_or(FinancialErrorV1::Overflow)?;
            }
            let mut operation = member.operation.clone();
            operation.causation_id = Some(event.event_id);
            links.push((
                (row.report.order.0, row.report.id.0),
                Some((operation.operation_id, root)),
            ));
            operations.push(operation);
        }
        next.actual_fill_lots =
            i64::try_from(effect.after.filled).map_err(|_| FinancialErrorV1::Overflow)?;
        // A homogeneous leg corrects one revision. A multi-revision leg
        // publishes an aggregate snapshot of the current accepted terms.
        let first_revision = first.report.order_revision;
        let revision_id = if group
            .members
            .iter()
            .all(|m| m.report.order_revision == first_revision)
        {
            first_revision.0
        } else {
            next.place.revision_id
        };
        let mut report = self.execution_report(
            event,
            &next,
            revision_id,
            OrderReportKindV1::Corrected,
            Some(RECORDED_CORRECTION_GROUP_REASON),
        )?;
        report.received_at = event.received_at;
        report.fees = fees.into_iter().filter(|(_, count)| *count != 0).collect();
        Ok(Some(StagedCorrectionLeg {
            handle,
            was_working: old.lifecycle.lifecycle().is_working(),
            linear,
            order: next,
            report,
        }))
    }

    fn validate_correction_positions(
        &self,
        legs: &[StagedCorrectionLeg],
        effects: &FinancialEffectsV1,
    ) -> FinancialResult<()> {
        let mut remainder = BTreeMap::new();
        for leg in legs.iter().filter(|leg| leg.was_working) {
            let Some(instrument) = leg.linear else {
                continue;
            };
            let order = &leg.order;
            let key = (order.place.account, instrument);
            let position = effects
                .positions
                .iter()
                .find(|effect| effect.key == key)
                .map(|effect| effect.after)
                .or_else(|| self.account.state().positions.get(&key).copied())
                .unwrap_or_default();
            let total = remainder.entry(key).or_insert(0u64);
            *total = total
                .checked_add(order.lifecycle.quantities().working)
                .ok_or(FinancialErrorV1::Overflow)?;
            if (position.lots != 0 && position.lots.signum() == i64::from(order.place.side))
                || position.lots.unsigned_abs() < *total
            {
                return Err(invalid());
            }
        }
        Ok(())
    }

    fn release_correction_reserve(
        &self,
        boundary: &CarryEventV1,
        order: &NativeOrderV1,
        preview: &FinancialPreviewV1,
        adjustments: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<()> {
        if let Some(id) = order.reservation_id
            && preview.projected_reservation(&self.account, id)?.is_some()
        {
            adjustments.push(self.order_operation(
                adjustments.len() as u64,
                boundary,
                FinancialOperationKindV1::Release { id },
            )?);
        }
        Ok(())
    }

    fn fund_correction_reserve(
        &self,
        boundary: &CarryEventV1,
        order: &NativeOrderV1,
        remaining: Vec<ResourceAmountV1>,
        adjustments: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<Option<u64>> {
        if remaining.is_empty() {
            return Ok(None);
        }
        let mut operation = self.order_operation(
            adjustments.len() as u64,
            boundary,
            FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                id: 0,
                account: order.place.account,
                parent_id: order.place.task_id,
                package_id: 0,
                remaining,
            }),
        )?;
        let FinancialOperationKindV1::Reserve(reservation) = &mut operation.kind else {
            unreachable!()
        };
        let id = operation.operation_id;
        reservation.id = id;
        adjustments.push(operation);
        Ok(Some(id))
    }

    fn allocate_correction_effects(
        reports: &[OrderReportV1],
        effects: FinancialEffectsV1,
    ) -> FinancialResult<Vec<FinancialEffectsV1>> {
        // A shared physical account publishes its journal delta exactly once.
        // The first order receipt carries it. All legs retain their own fees.
        let mut accounts = BTreeMap::new();
        for (index, report) in reports.iter().enumerate() {
            accounts
                .entry(report.account.ok_or_else(invalid)?)
                .or_insert(index);
        }
        let mut allocated = vec![super::super::emission::empty_effects(); reports.len()];
        for row in effects.balances {
            let index = accounts.get(&row.key.0).ok_or_else(invalid)?;
            allocated[*index].balances.push(row);
        }
        for row in effects.positions {
            let index = accounts.get(&row.key.0).ok_or_else(invalid)?;
            allocated[*index].positions.push(row);
        }
        Ok(allocated)
    }
}
