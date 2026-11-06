use super::*;
use crate::session::causal_clock::EventTimesV1;
use quantbt_domain::ids::TimestampNs;

pub(super) const ORDER: OrderIdV1 = OrderIdV1(41);
pub(super) const TASK: TaskIdV1 = TaskIdV1(17);
pub(super) const REVISION: OrderRevisionIdV1 = OrderRevisionIdV1(101);

pub(super) fn times(economic: i64, available: i64, received: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(economic),
        available: TimestampNs(available),
        received: TimestampNs(received),
    }
}

pub(super) fn terms(total: u64, price_count: i64) -> OrderTermsV1 {
    OrderTermsV1 {
        total,
        price_count: Some(price_count),
    }
}

pub(super) fn created(mode: ReportModeV1) -> SingleOrderV1 {
    SingleOrderV1::new(
        ORDER,
        TASK,
        mode,
        HistoryLimitsV1 {
            commands: 32,
            accepted_revisions: 16,
            reports: 64,
        },
    )
    .unwrap()
}

pub(super) fn request(id: u64, at: i64, kind: CommandKindV1) -> CommandRequestV1 {
    CommandRequestV1 {
        order: ORDER,
        id: CommandIdV1(id),
        requested_at: TimestampNs(at),
        kind,
    }
}

pub(super) fn accept(command: u64, at: i64) -> CommandResolutionV1 {
    CommandResolutionV1 {
        command: CommandIdV1(command),
        times: times(at, at, at),
        economic_ordinal: None,
        decision: CommandDecisionV1::Accept,
    }
}

pub(super) fn working(mode: ReportModeV1, total: u64) -> SingleOrderV1 {
    let mut order = created(mode);
    order
        .request(request(
            1,
            0,
            CommandKindV1::Submit {
                revision: REVISION,
                terms: terms(total, 10),
            },
        ))
        .unwrap();
    order.resolve(accept(1, 1)).unwrap();
    order
}

pub(super) fn incremental(id: u64, fill: u64, quantity: u64, economic: i64) -> ExecutionReportV1 {
    ExecutionReportV1 {
        order: ORDER,
        id: ReportIdV1(id),
        revision: ReportRevisionV1(0),
        order_revision: REVISION,
        times: times(economic, economic, economic),
        economic_ordinal: None,
        value: ExecutionValueV1::Incremental {
            fill: FillIdV1(fill),
            quantity,
            price_count: 10,
        },
    }
}

pub(super) fn cumulative(
    id: u64,
    sequence: u64,
    quantity: u64,
    economic: i64,
) -> ExecutionReportV1 {
    ExecutionReportV1 {
        value: ExecutionValueV1::Cumulative { sequence, quantity },
        ..incremental(id, 0, quantity, economic)
    }
}

pub(super) fn original(order: &mut SingleOrderV1, report: ExecutionReportV1) -> ReportEffectV1 {
    order
        .apply_report(report, ReportAdmissionV1::Original)
        .unwrap()
}

pub(super) fn correction(previous: u64) -> ReportAdmissionV1 {
    ReportAdmissionV1::AuthorizedCorrection {
        previous: ReportIdV1(previous),
    }
}
