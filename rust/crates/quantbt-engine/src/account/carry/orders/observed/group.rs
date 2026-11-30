//! One recorded source receipt owns the cumulative and financial correction.
use super::*;
use std::collections::BTreeMap;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn order_observed_correction_group(
        &mut self, event: &CarryEventV1, group: &RecordedCorrectionGroupV1,
    ) -> FinancialResult<()> {
        let invalid = || FinancialErrorV1::InvalidInput("invalid recorded correction group");
        let [first, _, ..] = group.members.as_slice() else { return Err(invalid()); };
        let owner = self.order_execution.as_ref().ok_or_else(invalid)?;
        if owner.business_plan.is_some() || !owner.fee_rules.is_empty()
            || owner.definition_history.len() != owner.bindings.len()
            || owner.liquidity.is_some() || !owner.algorithms.is_empty()
            || !owner.packages.is_empty() || !owner.close_all.is_empty()
            || ((owner.risk.is_some() || owner.risk_observations.is_some())
                && owner.risk_observations != Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1))
        {
            return Err(invalid());
        }
        let (handle, old) = self.order_snapshot(first.report.order.0)?;
        if old.quote_budget.is_some() || group.members.len() > owner.profile.maximum_reports_per_order
            || group.members.iter().map(|row| row.report.times.economic.0).max() != Some(event.economic_at)
        {
            return Err(invalid());
        }
        let linear = match self.order_binding(&old)?.kind {
            OrderInstrumentKindV1::Spot { .. } => None,
            OrderInstrumentKindV1::Position { instrument } if old.place.reduce_only
                && self.account.plan.instruments[instrument.0 as usize].product == FinancialProductV1::Linear
                => Some(instrument),
            _ => return Err(invalid()),
        };
        let mut members = Vec::with_capacity(group.members.len());
        for member in &group.members {
            let mut report = member.report;
            if report.economic_ordinal.is_some() || member.operation.causation_id.is_some()
                || (report.times.available.0, report.times.received.0) != (event.available_at, event.received_at)
            {
                return Err(invalid());
            }
            report.economic_ordinal = old.lifecycle.report_history().iter()
                .find(|row| row.report.id == member.previous).ok_or_else(invalid)?.report.economic_ordinal;
            validate_recorded_revision_frontier(&old, &report)?;
            members.push((report, member.previous));
        }
        let mut next = old.clone();
        let (effect, deltas) = next.lifecycle.apply_cumulative_corrections(&members, group.frontier)
            .map_err(order_error)?;
        if !effect.applied {
            let key = (first.report.order.0, first.report.id.0);
            let cause = owner.execution_operations.get(&key).copied().flatten()
                .and_then(|(operation, _)| self.account.applied.get(&operation))
                .and_then(|operation| operation.causation_id).ok_or_else(invalid)?;
            if !self.economic.get(&cause).is_some_and(|original|
                matches!(&original.action, CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(packet))
                    if packet == group))
            {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            return Ok(());
        }
        if owner.execution_operations.len().checked_add(group.members.len())
            .is_none_or(|n| n > owner.profile.maximum_orders * owner.profile.maximum_reports_per_order)
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let from = old.lifecycle.report_history().len();
        let accepted = &next.lifecycle.report_history()[from..];
        let mut operations = Vec::with_capacity(accepted.len());
        let mut links = Vec::with_capacity(accepted.len());
        let mut fees = BTreeMap::<_, i64>::new();
        for ((member, row), delta) in group.members.iter().zip(accepted).zip(deltas) {
            let delta = i64::try_from(delta).map_err(|_| FinancialErrorV1::Overflow)?;
            let (_, rows, root) = self.bind_recorded_execution(
                &old, &row.report, row.admission, delta, &member.operation,
            )?;
            for (currency, count) in rows {
                let total = fees.entry(currency).or_default();
                *total = total.checked_add(count).ok_or(FinancialErrorV1::Overflow)?;
            }
            let mut operation = member.operation.clone();
            operation.causation_id = Some(event.event_id);
            links.push(((row.report.order.0, row.report.id.0), Some((operation.operation_id, root))));
            operations.push(operation);
        }
        next.actual_fill_lots = i64::try_from(effect.after.filled).map_err(|_| FinancialErrorV1::Overflow)?;
        let mut packet = self.prepare_order_correction_group(&operations, &[])?;
        let adjustments = if old.lifecycle.lifecycle().is_working() {
            if let Some(instrument) = linear {
                let key = (old.place.account, instrument);
                let effects = packet.preview.effects(&self.account)?;
                let position = effects.positions.iter().find(|row| row.key == key).map(|row| row.after)
                    .or_else(|| self.account.state().positions.get(&key).copied()).unwrap_or_default();
                if (position.lots != 0 && position.lots.signum() == i64::from(old.place.side))
                    || position.lots.unsigned_abs() < effect.after.working
                {
                    return Err(invalid());
                }
            }
            self.recorded_group_reserve(event, &old, &mut next, &operations, &packet.preview)?
        } else {
            Vec::new()
        };
        if !adjustments.is_empty() {
            packet = self.prepare_order_correction_group(&operations, &adjustments)?;
        }
        let mut report = self.base_order_report(event, Some(&next), old.place.order_id, next.last_command_id,
            OrderReportKindV1::Corrected, Some(RECORDED_CORRECTION_GROUP_REASON))?;
        report.received_at = event.received_at;
        report.fees = fees.into_iter().filter(|(_, count)| *count != 0).collect();
        super::super::reports::validate_effect_account(&report, &packet.preview.effects(&self.account)?)?;
        self.preflight_order_install(1, adjustments.len())?;
        self.preflight_order_report(event.event_id, &report)?;
        let effects = self.commit_order_financial(packet)?;
        self.consume_order_operations(adjustments.len())?;
        self.install_order(handle, next)?;
        self.order_execution.as_mut().expect("order owner").execution_operations.extend(links);
        self.publish_order_report(event.event_id, report, effects)
    }

    fn recorded_group_reserve(
        &self, event: &CarryEventV1, old: &NativeOrderV1, next: &mut NativeOrderV1,
        corrections: &[FinancialOperationV1], preview: &FinancialPreviewV1,
    ) -> FinancialResult<Vec<FinancialOperationV1>> {
        let mut adjustments = Vec::new();
        let boundary = CarryEventV1 { economic_at: event.available_at, ..event.clone() };
        if let Some(id) = old.reservation_id {
            if preview.projected_reservation(&self.account, id)?.is_some() {
                adjustments.push(self.order_operation(0, &boundary, FinancialOperationKindV1::Release { id })?);
            }
        }
        // Include only this order's projected token when sizing the remainder.
        // The adjustment journal releases it before funding the replacement.
        let remaining = if next.lifecycle.lifecycle().is_working() {
            self.order_required_resources_after_group(next, &boundary, corrections)?
        } else {
            Vec::new()
        };
        next.reservation_id = None;
        if !remaining.is_empty() {
            let mut reserve = self.order_operation(adjustments.len() as u64, &boundary,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id: 0, account: old.place.account, parent_id: old.place.task_id, package_id: 0, remaining,
                }))?;
            let FinancialOperationKindV1::Reserve(reservation) = &mut reserve.kind else { unreachable!() };
            reservation.id = reserve.operation_id;
            next.reservation_id = Some(reserve.operation_id);
            adjustments.push(reserve);
        }
        Ok(adjustments)
    }
}
