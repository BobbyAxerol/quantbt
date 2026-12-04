use super::{ArraySchema, schema};
use quantbt_engine::orders::execution_v1::ReceivedAccountReportV1;

pub(super) struct AccountReportColumns {
    pub ids: Vec<u64>,
    pub times: Vec<i64>,
    pub operation_ptr: Vec<u64>,
    pub operation_ids: Vec<u64>,
    pub delivered: Vec<bool>,
}

impl AccountReportColumns {
    pub fn adapt(rows: &[(ReceivedAccountReportV1, bool)]) -> Self {
        let mut result = Self {
            ids: Vec::new(),
            times: Vec::new(),
            operation_ptr: vec![0],
            operation_ids: Vec::new(),
            delivered: Vec::new(),
        };
        for (report, delivered) in rows {
            result
                .ids
                .extend([report.report_id, report.source_event_id]);
            result
                .times
                .extend([report.economic_at, report.available_at, report.received_at]);
            result
                .operation_ids
                .extend_from_slice(&report.operation_ids);
            result.operation_ptr.push(result.operation_ids.len() as u64);
            result.delivered.push(*delivered);
        }
        result
    }
}

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema(
            "account_report_ids",
            "uint64",
            &["report_id", "source_event_id"],
        ),
        schema(
            "account_report_times",
            "int64",
            &["economic_at", "available_at", "received_at"],
        ),
        schema("account_operation_ptr", "uint64", &["offset"]),
        schema("account_operation_ids", "uint64", &["operation_id"]),
        schema("account_report_delivered", "bool", &["delivered"]),
    ]
}
