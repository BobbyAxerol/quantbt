//! Source reports enter the existing lifecycle normalizer, never the matcher.
use super::{guards, parse::*};
use pyo3::prelude::*;
use quantbt_domain::ids::TimestampNs;
use quantbt_engine::{
    account::native_currency::FinancialOperationKindV1,
    orders::{
        execution_v1::{OrderActionV1, RecordedCorrectionGroupV1, RecordedCorrectionMemberV1},
        lifecycle_v1::*,
    },
    session::causal_clock::EventTimesV1,
};

pub(super) fn action(row: &Bound<'_, PyAny>, mode: ReportModeV1) -> PyResult<OrderActionV1> {
    if optional_attr(row, "legs")?.is_some() {
        let times = correction_clocks(row, mode)?;
        let mut legs = Vec::new();
        let mut remaining = 4096;
        for leg in rows(row, "legs", 4096)? {
            let leg = correction_leg(&leg, times, remaining)?;
            remaining -= leg.members.len();
            legs.push(leg);
        }
        if legs.len() < 2 {
            return Err(error(
                "recorded correction batch requires several order legs",
            ));
        }
        return Ok(OrderActionV1::ObservedCorrectionBatch(legs));
    }
    if optional_attr(row, "members")?.is_some() {
        let group = correction_leg(row, correction_clocks(row, mode)?, 4096)?;
        if group.members.len() < 2 {
            return Err(error("recorded correction group requires several members"));
        }
        return Ok(OrderActionV1::ObservedCorrectionGroup(group));
    }
    let schema = unsigned(row, "schema_version")?;
    if !matches!(schema, 1 | 2) {
        return Err(error("unsupported recorded report schema_version"));
    }
    let revision = small(row, "report_revision")?;
    let quantity = bounded(row, "quantity_lots", 0, i64::MAX as u64)?;
    let value = match text(row, "mode")?.as_str() {
        "incremental" if mode == ReportModeV1::Incremental => {
            absent(row, &["cumulative_sequence"])?;
            if revision == 0 && quantity == 0 {
                return Err(error(
                    "original incremental report quantity must be positive",
                ));
            }
            ExecutionValueV1::Incremental {
                fill: FillIdV1(unsigned(row, "fill_id")?),
                quantity,
                price_count: count(row, "price_ticks", 1)?,
            }
        }
        "cumulative" if mode == ReportModeV1::Cumulative => {
            absent(row, &["fill_id", "price_ticks"])?;
            ExecutionValueV1::Cumulative {
                sequence: unsigned(row, "cumulative_sequence")?,
                quantity,
            }
        }
        _ => return Err(error("recorded report mode must match profile.report_mode")),
    };
    if schema == 2 && (mode != ReportModeV1::Cumulative || revision == 0) {
        return Err(error(
            "restatement requires an authorized cumulative correction",
        ));
    }
    let raw = row.getattr("operation")?;
    let operation = if raw.is_none() {
        None
    } else {
        let op = crate::financial_request::operation(&raw, 0)?;
        guards::operation(&op, 0)?;
        if op.reservation.is_some() {
            return Err(error("recorded operation reservation is native-owned"));
        }
        Some(op)
    };
    let admission = if revision == 0 {
        absent(row, &["previous_report_id"])?;
        if operation.as_ref().is_some_and(|op| {
            !matches!(
                op.kind,
                FinancialOperationKindV1::SpotFill { .. }
                    | FinancialOperationKindV1::PositionFill { .. }
            )
        }) {
            return Err(error("original report requires actual fill operation"));
        }
        ReportAdmissionV1::Original
    } else {
        if !operation
            .as_ref()
            .is_some_and(|op| matches!(op.kind, FinancialOperationKindV1::Correction { .. }))
        {
            return Err(error(
                "report correction requires explicit financial correction",
            ));
        }
        let previous = ReportIdV1(unsigned(row, "previous_report_id")?);
        if schema == 2 {
            ReportAdmissionV1::AuthorizedCumulativeRestatement {
                previous,
                through: ReportIdV1(unsigned(row, "through_report_id")?),
                through_quantity: bounded(row, "through_quantity_lots", 0, i64::MAX as u64)?,
            }
        } else {
            ReportAdmissionV1::AuthorizedCorrection { previous }
        }
    };
    Ok(OrderActionV1::ObservedReport {
        report: ExecutionReportV1 {
            order: OrderIdV1(bounded(row, "order_id", 0, i64::MAX as u64)?),
            id: ReportIdV1(unsigned(row, "report_id")?),
            revision: ReportRevisionV1(revision),
            order_revision: OrderRevisionIdV1(unsigned(row, "order_revision_id")?),
            times: EventTimesV1 {
                economic: TimestampNs(signed(row, "economic_at")?),
                available: TimestampNs(signed(row, "available_at")?),
                received: TimestampNs(signed(row, "received_at")?),
            },
            economic_ordinal: None,
            value,
        },
        admission,
        operation,
    })
}

fn correction_clocks(
    row: &Bound<'_, PyAny>,
    mode: ReportModeV1,
) -> PyResult<(TimestampNs, TimestampNs)> {
    if unsigned(row, "schema_version")? != 1
        || mode != ReportModeV1::Cumulative
        || text(row, "mode")? != "cumulative"
    {
        return Err(error(
            "recorded correction group requires cumulative source schema",
        ));
    }
    Ok((
        TimestampNs(signed(row, "available_at")?),
        TimestampNs(signed(row, "received_at")?),
    ))
}

fn correction_leg(
    row: &Bound<'_, PyAny>,
    (available, received): (TimestampNs, TimestampNs),
    maximum: usize,
) -> PyResult<RecordedCorrectionGroupV1> {
    let mut members = Vec::new();
    for member in rows(row, "members", maximum)? {
        let value = ExecutionValueV1::Cumulative {
            sequence: unsigned(&member, "cumulative_sequence")?,
            quantity: bounded(&member, "quantity_lots", 0, i64::MAX as u64)?,
        };
        let operation = crate::financial_request::operation(&member.getattr("operation")?, 0)?;
        guards::operation(&operation, 0)?;
        members.push(RecordedCorrectionMemberV1 {
            previous: ReportIdV1(unsigned(&member, "previous_report_id")?),
            report: ExecutionReportV1 {
                order: OrderIdV1(bounded(&member, "order_id", 0, i64::MAX as u64)?),
                id: ReportIdV1(unsigned(&member, "report_id")?),
                revision: ReportRevisionV1(small(&member, "report_revision")?),
                order_revision: OrderRevisionIdV1(unsigned(&member, "order_revision_id")?),
                times: EventTimesV1 {
                    economic: TimestampNs(signed(&member, "economic_at")?),
                    available,
                    received,
                },
                economic_ordinal: None,
                value,
            },
            operation,
        });
    }
    Ok(RecordedCorrectionGroupV1 {
        frontier: CumulativeCorrectionFrontierV1 {
            through: ReportIdV1(unsigned(row, "through_report_id")?),
            quantity: bounded(row, "through_quantity_lots", 0, i64::MAX as u64)?,
        },
        members,
    })
}
