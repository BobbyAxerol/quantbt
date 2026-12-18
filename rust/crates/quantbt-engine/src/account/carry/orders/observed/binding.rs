use super::super::quantities::reduction_fits;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::*},
};
use quantbt_domain::{ids::CurrencyId, quantity_contract::RoundingMode};
use std::collections::BTreeMap;

type RecordedExecutionBinding = (i64, Vec<(CurrencyId, i64)>, u64);

impl CarrySessionV1 {
    // A detached account has a fresh local index, but the trade namespace
    // spans the cut. Only a linked revision may reuse the original source.
    // Exact retries have already taken the idempotent lifecycle path.
    pub(super) fn validate_inherited_trade_identity(
        &self,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        let Some(prior) = self.imported_correction() else {
            return Ok(());
        };
        if prior.journal.operation(operation.operation_id).is_some() {
            return invalid("recorded execution financial identity/clock");
        }
        if !matches!(operation.kind, FinancialOperationKindV1::Correction { .. })
            && prior.journal.contains_source(operation.source_event_id)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        Ok(())
    }

    pub(super) fn bind_recorded_execution(
        &self,
        order: &NativeOrderV1,
        report: &ExecutionReportV1,
        admission: ReportAdmissionV1,
        delta: i64,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<RecordedExecutionBinding> {
        self.validate_inherited_trade_identity(operation)?;
        if operation.economic_at != report.times.economic.0
            || operation.available_at != report.times.available.0
            || operation.operation_id >= (1 << 56)
            || self.account.applied.contains_key(&operation.operation_id)
            || operation.reservation.is_some()
        {
            return invalid("recorded execution financial identity/clock");
        }
        self.validate_recorded_replacement(operation)?;
        let binding = self.order_binding(order)?;
        if admission.correction_target().is_none()
            && operation.definition_revision != binding.definition_revision
        {
            return invalid("recorded execution definition revision mismatch");
        }
        let (fact, root, expected, fees) = match admission {
            ReportAdmissionV1::CumulativeConfirmation => {
                return invalid("cumulative confirmation cannot carry a financial fact");
            }
            ReportAdmissionV1::Original => {
                if matches!(operation.kind, FinancialOperationKindV1::Correction { .. }) {
                    return invalid("original execution cannot carry a correction");
                }
                let confirmation = order
                    .lifecycle
                    .report_history()
                    .iter()
                    .rev()
                    .find(|row| row.admission == ReportAdmissionV1::CumulativeConfirmation)
                    .map(|row| &row.report);
                validate_recorded_after_confirmation(report, confirmation)?;
                (
                    operation,
                    operation.operation_id,
                    delta,
                    fee_totals(&operation.fees)?,
                )
            }
            ReportAdmissionV1::AuthorizedCorrection { previous }
            | ReportAdmissionV1::AuthorizedCumulativeRestatement { previous, .. }
            | ReportAdmissionV1::AuthorizedCumulativeGroup { previous, .. } => {
                let key = (order.place.order_id, previous.0);
                let inherited = self.imported_correction();
                let Some((_, root)) = self.recorded_financial_link(key) else {
                    return invalid("correction lacks financial execution identity");
                };
                let FinancialOperationKindV1::Correction {
                    target,
                    replacement,
                } = &operation.kind
                else {
                    return invalid("execution correction requires a financial correction");
                };
                if *target != root {
                    return invalid("execution and financial correction targets differ");
                }
                let original = self
                    .account
                    .applied
                    .get(&root)
                    .or_else(|| inherited.and_then(|handoff| handoff.journal.operation(root)))
                    .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
                let old = self
                    .account
                    .history
                    .iter()
                    .rev()
                    .find_map(|row| match &row.kind {
                        FinancialOperationKindV1::Correction {
                            target,
                            replacement,
                        } if *target == root => Some(replacement.as_ref()),
                        _ => None,
                    })
                    .or_else(|| inherited.and_then(|handoff| handoff.journal.replacement(root)))
                    .unwrap_or(original);
                let old_lots = self.recorded_lots(binding, order, old)?.0;
                let expected = old_lots
                    .checked_add(delta)
                    .ok_or(FinancialErrorV1::Overflow)?;
                if expected < 0 {
                    return invalid("correction would create a negative execution magnitude");
                }
                if order.lifecycle.report_mode() == ReportModeV1::Cumulative
                    && matches!(admission, ReportAdmissionV1::AuthorizedCorrection { .. })
                {
                    let previous = order
                        .lifecycle
                        .report_history()
                        .iter()
                        .find(|row| row.report.id == previous)
                        .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
                    let sequence = match previous.report.value {
                        ExecutionValueV1::Cumulative { sequence, .. } => sequence,
                        _ => return invalid("cumulative correction source mode"),
                    };
                    let has_later_total = order.lifecycle.report_history().iter().any(|row| {
                        row.admission != ReportAdmissionV1::CumulativeConfirmation
                            && matches!(row.report.value,
                        ExecutionValueV1::Cumulative {sequence: later, ..} if later > sequence)
                    });
                    // Later economic snapshots fix the total. An earlier fact
                    // can only be repriced with its original quantity intact.
                    if has_later_total
                        && (order.lifecycle.effective_cumulative_quantity(sequence).ok()
                            != Some(report.value.quantity())
                            || self.recorded_lots(binding, order, replacement)?.0 != old_lots)
                    {
                        return invalid(
                            "nonlatest cumulative correction requires an execution-detail reconciliation contract",
                        );
                    }
                }
                let mut fees = fee_totals(&replacement.fees)?;
                for (currency, count) in fee_totals(&old.fees)? {
                    let value = fees.entry(currency).or_insert(0);
                    *value = value.checked_sub(count).ok_or(FinancialErrorV1::Overflow)?;
                }
                (replacement.as_ref(), root, expected, fees)
            }
        };
        let (lots, price_ticks) = self.recorded_lots(binding, order, fact)?;
        if lots != expected {
            return invalid("execution quantity and actual financial lots differ");
        }
        if let ExecutionValueV1::Incremental {
            quantity,
            price_count,
            ..
        } = report.value
            && (quantity != lots as u64 || price_count != price_ticks)
        {
            return invalid("incremental execution and financial price/quantity differ");
        }
        if lots > 0 {
            validate_recorded_limit(order, report, price_ticks)?;
            if order.place.reduce_only && matches!(admission, ReportAdmissionV1::Original) {
                self.validate_recorded_reduction(order, fact)?;
            }
        }
        Ok((
            price_ticks,
            fees.into_iter().filter(|(_, count)| *count != 0).collect(),
            root,
        ))
    }

    fn validate_recorded_reduction(
        &self,
        order: &NativeOrderV1,
        fact: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        match fact.kind {
            FinancialOperationKindV1::PositionFill {
                account,
                instrument,
                lots,
                ..
            } => {
                // Publication may lag the economic terminal boundary. The original
                // reduce-only fill still needs owned inventory at the commit frontier.
                let position = self
                    .account
                    .state()
                    .positions
                    .get(&(account, instrument))
                    .map_or(0, |position| position.lots);
                if !reduction_fits(position, lots) {
                    return invalid(
                        "recorded reduce-only execution exceeds the current owned position",
                    );
                }
            }
            FinancialOperationKindV1::SpotFill { .. } => {
                if !self
                    .account
                    .spot_reduction_funded(fact, order.reservation_id)
                {
                    return invalid(
                        "recorded spot reduce-only execution exceeds owned base and its reservation",
                    );
                }
            }
            _ => return invalid("recorded reduce-only execution requires an inventory fill"),
        }
        Ok(())
    }

    pub(super) fn recorded_lots(
        &self,
        binding: &OrderInstrumentBindingV1,
        order: &NativeOrderV1,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<(i64, i64)> {
        let (account, signed_lots, price) = match (binding.kind, &operation.kind) {
            (
                OrderInstrumentKindV1::Spot { base, quote },
                FinancialOperationKindV1::SpotFill {
                    account,
                    base: b,
                    quote: q,
                    base_count,
                    price,
                },
            ) if base == *b && quote == *q => {
                let quantity = self.account.plan.currencies[base.0 as usize]
                    .quantum
                    .amount(*base_count)?;
                (
                    *account,
                    binding
                        .quantity_quantum
                        .count(quantity, RoundingMode::Exact)?,
                    *price,
                )
            }
            (
                OrderInstrumentKindV1::Position { instrument },
                FinancialOperationKindV1::PositionFill {
                    account,
                    instrument: i,
                    lots,
                    price,
                },
            ) if instrument == *i => (*account, *lots, *price),
            _ => return invalid("financial execution does not bind the declared order instrument"),
        };
        if account != order.place.account
            || (signed_lots != 0 && signed_lots.signum() != i64::from(order.place.side))
        {
            return invalid("financial execution account/side mismatch");
        }
        let ticks = binding.price_quantum.count(price, RoundingMode::Exact)?;
        if ticks <= 0 {
            return invalid("financial execution price must be positive ticks");
        }
        Ok((
            signed_lots
                .checked_abs()
                .ok_or(FinancialErrorV1::Overflow)?,
            ticks,
        ))
    }
}

pub(super) fn validate_recorded_after_confirmation(
    report: &ExecutionReportV1,
    confirmation: Option<&ExecutionReportV1>,
) -> FinancialResult<()> {
    if let Some(prior) = confirmation
        && let (
            ExecutionValueV1::Cumulative { sequence, .. },
            ExecutionValueV1::Cumulative {
                sequence: confirmed,
                ..
            },
        ) = (report.value, prior.value)
        && (sequence <= confirmed || report.times.economic < prior.times.economic)
    {
        return invalid("recorded fill precedes a committed cumulative confirmation");
    }
    Ok(())
}

pub(super) fn validate_recorded_limit(
    order: &NativeOrderV1,
    report: &ExecutionReportV1,
    price_ticks: i64,
) -> FinancialResult<()> {
    let revision = order
        .lifecycle
        .revision_history()
        .iter()
        .find(|revision| revision.id == report.order_revision)
        .ok_or(FinancialErrorV1::InvalidInput(
            "recorded execution lacks its accepted order revision",
        ))?;
    if revision.terms.price_count.is_some_and(|limit| {
        if order.place.side > 0 {
            price_ticks > limit
        } else {
            price_ticks < limit
        }
    }) {
        return invalid("recorded execution price violates accepted order limit");
    }
    Ok(())
}

fn fee_totals(fees: &[FinancialFeeV1]) -> FinancialResult<BTreeMap<CurrencyId, i64>> {
    let mut result = BTreeMap::new();
    for fee in fees {
        let value = result.entry(fee.currency).or_insert(0i64);
        *value = value
            .checked_add(fee.count)
            .ok_or(FinancialErrorV1::Overflow)?;
    }
    Ok(result)
}

fn invalid<T>(message: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(message))
}
