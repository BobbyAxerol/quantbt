//! Recorded executions remain native financial facts, not risk proposals or
//! reconstructed fills. Source quantity notices alone cannot invent cash.
mod binding;
mod checkpoint;
mod group;
use super::metadata::order_error;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
};

impl CarrySessionV1 {
    fn validate_recorded_replacement(
        &self,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        let FinancialOperationKindV1::Correction {
            target,
            replacement,
        } = &operation.kind
        else {
            return Ok(());
        };
        // Replaying a correction keeps the original reservation and journals
        // any new working hold separately.
        if replacement.reservation.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded replacement cannot supply a reservation",
            ));
        }
        // The source frontier advances on the outer operation, while the
        // restatement advances on the nested fill. They must name the same
        // vintage. Correlation is a label, not a financial root identifier.
        if operation.source_event_id != replacement.source_event_id
            || operation.revision != replacement.revision
            || operation.definition_revision != replacement.definition_revision
        {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded correction lineage differs from replacement",
            ));
        }
        // A correction may have its own authorization. A cause supplied on
        // the historical fill can only repeat that fill's original cause.
        if let Some(cause) = replacement.causation_id
            && self
                .account
                .applied
                .get(target)
                .or_else(|| self.imported_correction()?.journal.operation(*target))
                .and_then(|root| root.causation_id)
                != Some(cause)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded replacement cause differs from original fill lineage",
            ));
        }
        Ok(())
    }

    pub(super) fn order_observed_report(
        &mut self,
        event: &CarryEventV1,
        report: &ExecutionReportV1,
        admission: ReportAdmissionV1,
        operation: Option<&FinancialOperationV1>,
    ) -> FinancialResult<()> {
        if self
            .order_execution
            .as_ref()
            .is_some_and(|state| state.business_plan.is_some())
        {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded reports cannot mix with declared business responses",
            ));
        }
        if self.order_execution.as_ref().is_some_and(|state| {
            !state.fee_rules.is_empty() || state.definition_history.len() != state.bindings.len()
        }) {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded executions require explicit fee-volume/definition revision reconciliation",
            ));
        }
        if (
            report.times.economic.0,
            report.times.available.0,
            report.times.received.0,
        ) != (event.economic_at, event.available_at, event.received_at)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "execution report/event clocks differ",
            ));
        }
        let (handle, old) = self.order_snapshot(report.order.0)?;
        if matches!(old.lifecycle.lifecycle(), LifecycleV1::Terminal(terminal)
            if terminal.reason == TerminalReasonV1::Rejected)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded execution refers to a rejected order",
            ));
        }
        if old.quote_budget.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "recorded quote-budget executions require a qualified source unit contract",
            ));
        }
        if report.economic_ordinal.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "external source cannot assign native economic ordinal",
            ));
        }
        if admission == ReportAdmissionV1::CumulativeConfirmation {
            return Err(FinancialErrorV1::InvalidInput(
                "source cannot assign cumulative confirmation authority",
            ));
        }
        let mut native_report = *report;
        let ordinal_source = admission.correction_target().unwrap_or(report.id);
        let previous = old
            .lifecycle
            .report_history()
            .iter()
            .find(|row| row.report.id == ordinal_source);
        native_report.economic_ordinal = match previous {
            Some(old) => old.report.economic_ordinal,
            None if event.economic_at == event.available_at => Some(self.order_ordinal()?),
            None => None,
        };
        let admission = if admission == ReportAdmissionV1::Original
            && operation.is_none()
            && previous.map_or_else(
                || old.lifecycle.confirms_cumulative_total(&native_report),
                |row| row.admission == ReportAdmissionV1::CumulativeConfirmation,
            ) {
            ReportAdmissionV1::CumulativeConfirmation
        } else {
            validate_recorded_revision_frontier(&old, &native_report)?;
            if admission == ReportAdmissionV1::Original && previous.is_none() {
                validate_recorded_filled_frontier(&old, &native_report)?;
            }
            admission
        };
        let mut next = old.clone();
        let effect = next
            .lifecycle
            .apply_report(native_report, admission)
            .map_err(order_error)?;
        let key = (report.order.0, report.id.0);
        if !effect.quantities.applied {
            return self.validate_execution_retry(key, operation);
        }
        if self
            .order_execution
            .as_ref()
            .expect("order owner")
            .execution_operations
            .len()
            >= self
                .order_execution
                .as_ref()
                .expect("order owner")
                .profile
                .maximum_orders
                * self
                    .order_execution
                    .as_ref()
                    .expect("order owner")
                    .profile
                    .maximum_reports_per_order
        {
            return Err(FinancialErrorV1::Capacity);
        }
        let correction = admission.correction_target().is_some();
        let working_correction = correction && old.lifecycle.lifecycle().is_working();
        let delta = i64::try_from(effect.quantities.filled_delta)
            .map_err(|_| FinancialErrorV1::Overflow)?;
        let linear_reduction = if working_correction {
            match self.order_binding(&old)?.kind {
                OrderInstrumentKindV1::Spot { .. } => None,
                OrderInstrumentKindV1::Position { instrument }
                    if old.place.reduce_only
                        && self.account.plan.instruments[instrument.0 as usize].product
                            == FinancialProductV1::Linear =>
                {
                    Some(instrument)
                }
                _ => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "working-order correction requires qualified reserve/action reconciliation",
                    ));
                }
            }
        } else {
            None
        };
        let spot_reduction =
            working_correction && old.place.reduce_only && linear_reduction.is_none();
        next.actual_fill_lots = old
            .actual_fill_lots
            .checked_add(delta)
            .filter(|lots| *lots >= 0)
            .ok_or(FinancialErrorV1::Overflow)?;
        let mut public = self.execution_report(
            event,
            &next,
            report.order_revision.0,
            if correction {
                OrderReportKindV1::Corrected
            } else if delta == 0 {
                OrderReportKindV1::Reconciled
            } else {
                OrderReportKindV1::Filled
            },
            correction.then_some("AUTHORIZED_EXECUTION_CORRECTION"),
        )?;
        public.received_at = report.times.received.0;
        if admission == ReportAdmissionV1::CumulativeConfirmation {
            self.preflight_order_install(1, 0)?;
            self.preflight_order_report(event.event_id, &public)?;
            self.install_order(handle, next)?;
            self.order_execution
                .as_mut()
                .expect("order owner")
                .execution_operations
                .insert(key, None);
            return self.publish_order_report(
                event.event_id,
                public,
                super::emission::empty_effects(),
            );
        }
        let mut operations = Vec::new();
        let mut link = None;
        if let Some(operation) = operation {
            let (price_ticks, fees, root) =
                self.bind_recorded_execution(&old, report, admission, delta, operation)?;
            let mut actual = operation.clone();
            if !correction {
                self.validate_recorded_fill_cutoff(&actual)?;
                self.attach_recorded_remainder(&old, &next, event, &mut actual)?;
            }
            public.fill_price_ticks = Some(price_ticks);
            public.fees = fees;
            // Actual source role is absent, not guessed from fee sign or price.
            link = Some((actual.operation_id, root));
            operations.push(actual);
        } else if delta != 0 || correction {
            return Err(FinancialErrorV1::InvalidInput(
                "quantity-changing execution requires an actual financial fact",
            ));
        }
        let mut packet =
            self.prepare_order_financial(&operations, FinancialAdmissionV1::RecordedFact)?;
        let held = if working_correction {
            let reservation = old
                .reservation_id
                .map(|id| {
                    self.account
                        .state()
                        .reservations
                        .get(&id)
                        .ok_or(FinancialErrorV1::InvalidReservation)
                })
                .transpose()?;
            if reservation.is_none() && linear_reduction.is_none() {
                return Err(FinancialErrorV1::InvalidReservation);
            }
            reservation
        } else {
            None
        };
        let projected_hold = held
            .map(|row| packet.preview.projected_reservation(&self.account, row.id))
            .transpose()?
            .flatten();
        // Restating an older price or fee can change a token even when the
        // final fill quantity is constant. Recheck the current obligation.
        let resize_reserve =
            working_correction && (delta != 0 || held != projected_hold.as_ref() || held.is_none());
        if (resize_reserve || linear_reduction.is_some())
            && self.order_execution.as_ref().is_some_and(|state| {
                let recorded_risk = linear_reduction.is_some()
                    && state.risk_observations
                        == Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1);
                state.liquidity.is_some()
                    || !state.algorithms.is_empty()
                    || !state.packages.is_empty()
                    || (spot_reduction && !state.close_all.is_empty())
                    || (!recorded_risk
                        && (state.risk.is_some() || state.risk_observations.is_some()))
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                if linear_reduction.is_some() {
                    "working linear correction requires ordinary recorded position reserve authority"
                } else {
                    "working-order quantity correction requires ordinary spot reserve authority"
                },
            ));
        }
        if let Some(instrument) = linear_reduction {
            let key = (old.place.account, instrument);
            let effects = packet.preview.effects(&self.account)?;
            let position = effects
                .positions
                .iter()
                .find(|effect| effect.key == key)
                .map(|effect| effect.after)
                .or_else(|| self.account.state().positions.get(&key).copied())
                .unwrap_or_default();
            let leaves = next.lifecycle.quantities().leaves;
            if (position.lots != 0 && position.lots.signum() == i64::from(old.place.side))
                || position.lots.unsigned_abs() < leaves
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "working linear correction would reverse or over-reserve owned position",
                ));
            }
        }
        let mut generated = 0;
        if resize_reserve {
            let boundary = CarryEventV1 {
                economic_at: event.available_at,
                ..event.clone()
            };
            if let Some(projected) = projected_hold {
                operations.push(self.order_operation(
                    generated,
                    &boundary,
                    FinancialOperationKindV1::Release { id: projected.id },
                )?);
                generated += 1;
            }
            let remaining = if !next.lifecycle.lifecycle().is_working() {
                vec![]
            } else if spot_reduction {
                self.order_required_resources_after_spot_reduction_correction(
                    &next,
                    &boundary,
                    &operations[0],
                )?
            } else if linear_reduction.is_some() {
                self.order_required_resources_after(&next, &boundary, &operations[..1])?
            } else {
                self.order_required_resources(&next, &boundary)?
            };
            next.reservation_id = None;
            if !remaining.is_empty() {
                let reserve = FinancialReservationV1 {
                    id: 0,
                    account: held.map_or(next.place.account, |reservation| reservation.account),
                    parent_id: held.map_or(next.place.task_id, |reservation| reservation.parent_id),
                    package_id: held.map_or(0, |reservation| reservation.package_id),
                    remaining,
                };
                let mut op = self.order_operation(
                    generated,
                    &boundary,
                    FinancialOperationKindV1::Reserve(reserve),
                )?;
                let FinancialOperationKindV1::Reserve(reservation) = &mut op.kind else {
                    unreachable!("reserve operation variant")
                };
                reservation.id = op.operation_id;
                next.reservation_id = Some(reservation.id);
                operations.push(op);
                generated += 1;
            }
            // A hold change must satisfy model spendability. When an ordinary
            // correction still requires zero resources, retain its fact preview.
            if generated != 0 || held.is_some() {
                if self
                    .modeled_correction_authority_v3(&operations[0])?
                    .is_some()
                {
                    packet.preview = self
                        .account
                        .extend_modeled_order_reservations_v3(packet.preview, &operations[1..])?;
                } else {
                    packet = self.prepare_order_financial(
                        &operations,
                        FinancialAdmissionV1::ModelProposal,
                    )?;
                }
            }
        }
        if correction {
            super::reports::validate_effect_account(
                &public,
                &packet.preview.effects(&self.account)?,
            )?;
        }
        self.preflight_order_install(1, generated as usize)?;
        self.preflight_order_report(event.event_id, &public)?;
        let reduction = link
            .filter(|_| old.place.reduce_only && !correction)
            .map(|(_, root)| root);
        let effects = self.commit_recorded_financial(packet, reduction)?;
        if generated != 0 {
            self.consume_order_operations(generated as usize)?;
        }
        if next
            .reservation_id
            .is_some_and(|id| !self.account.state().reservations.contains_key(&id))
        {
            next.reservation_id = None;
        }
        self.install_order(handle, next)?;
        self.order_execution
            .as_mut()
            .expect("order owner")
            .execution_operations
            .insert(key, link);
        self.publish_order_report(event.event_id, public, effects)
    }

    fn recorded_financial_link(&self, key: (u64, u64)) -> Option<(u64, u64)> {
        self.order_execution
            .as_ref()?
            .execution_operations
            .get(&key)
            .copied()
            .flatten()
            .or_else(|| self.imported_correction()?.links.get(&key).copied())
    }

    fn validate_execution_retry(
        &self,
        key: (u64, u64),
        operation: Option<&FinancialOperationV1>,
    ) -> FinancialResult<()> {
        match (
            self.order_execution
                .as_ref()
                .expect("order owner")
                .execution_operations
                .get(&key),
            operation,
        ) {
            (Some(None), None) => Ok(()),
            (Some(Some((id, _))), Some(operation)) => {
                self.validate_recorded_replacement(operation)?;
                if operation.reservation.is_some() {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                let mut original = self
                    .account
                    .applied
                    .get(id)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "execution lost financial identity",
                    ))?
                    .clone();
                // Reservation usage is native-owned metadata, not part of the
                // external immutable source fact. All money/source fields match.
                original.reservation = None;
                if original == *operation {
                    Ok(())
                } else {
                    Err(FinancialErrorV1::DuplicateConflict)
                }
            }
            _ => Err(FinancialErrorV1::DuplicateConflict),
        }
    }

    fn attach_recorded_remainder(
        &self,
        old: &NativeOrderV1,
        next: &NativeOrderV1,
        event: &CarryEventV1,
        operation: &mut FinancialOperationV1,
    ) -> FinancialResult<()> {
        if operation.reservation.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "source execution cannot assign a native order reserve",
            ));
        }
        let Some(id) = old.reservation_id else {
            return Ok(());
        };
        let reservation = self
            .account
            .state()
            .reservations
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidReservation)?;
        operation.reservation = Some(ReservationUseV1 {
            id,
            required_remainder: reservation.remaining.clone(),
        });
        // Probe the authoritative journal to observe spending from this token;
        // this provisional calculation is never committed or reported.
        let preview = self.account.preview_batch(
            std::slice::from_ref(operation),
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )?;
        let funded = preview
            .projected_reservation(&self.account, id)?
            .map_or(vec![], |row| row.remaining);
        operation
            .reservation
            .as_mut()
            .expect("native reserve")
            .required_remainder = funded;
        let required = if next.lifecycle.lifecycle().is_working() {
            self.order_required_resources_after(next, event, std::slice::from_ref(operation))?
        } else {
            vec![]
        };
        operation
            .reservation
            .as_mut()
            .expect("native reserve")
            .required_remainder = required;
        Ok(())
    }
}

fn validate_recorded_revision_frontier(
    order: &NativeOrderV1,
    report: &ExecutionReportV1,
) -> FinancialResult<()> {
    // A delayed source report cannot use its receipt edge as an execution edge.
    let revision = order
        .lifecycle
        .revision_history()
        .iter()
        .find(|row| row.id == report.order_revision);
    if let Some(revision) = revision
        && report.times.economic == revision.effective_at
        && !matches!((revision.economic_ordinal, report.economic_ordinal),
            (Some(accepted), Some(executed)) if accepted < executed)
    {
        return Err(FinancialErrorV1::InvalidInput(
            "recorded execution lacks order within the accepted revision timestamp",
        ));
    }
    Ok(())
}

fn validate_recorded_filled_frontier(
    order: &NativeOrderV1,
    report: &ExecutionReportV1,
) -> FinancialResult<()> {
    if let LifecycleV1::Terminal(terminal) = order.lifecycle.lifecycle()
        && terminal.reason == TerminalReasonV1::Filled
        && report.times.economic == terminal.times.economic
        && !matches!((report.economic_ordinal, terminal.economic_ordinal),
            (Some(executed), Some(filled)) if executed < filled)
    {
        return Err(FinancialErrorV1::InvalidInput(
            "recorded execution lacks order within the filled terminal timestamp",
        ));
    }
    Ok(())
}
