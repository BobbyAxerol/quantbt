use crate::orders::bar_controller_v1::*;

#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub(super) struct OpenState {
    pub input: BarOpenV1,
    pub at: i64,
    pub cause: u64,
    pub remaining: i64,
    pub close_attempted: bool,
    pub entry_attempted: bool,
    pub range: Option<BarRangeV1>,
    pub range_finished: bool,
}

#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub(super) struct Pending {
    pub id: u64,
    pub at: i64,
    pub price: i64,
    pub side: i8,
    pub requested: i64,
    pub capacity: i64,
    pub reason: BarOrderReasonV1,
    pub source: u64,
    pub source_economic_at: i64,
    pub ambiguous: bool,
}

#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub(in crate::account::carry) struct BarControllerStateV1 {
    pub config: BarControllerConfigV1,
    pub id_limit: u64,
    pub next_id: u64,
    pub(super) bar: Option<OpenState>,
    pub(super) pending: Option<Pending>,
    pub levels: Option<BarLevelsV1>,
    pub exit_latched: bool,
    pub audit: Vec<BarControllerAuditV1>,
    pub audit_dropped: usize,
    pub audit_budget: Option<BarControllerAuditBudgetV2>,
}

impl BarControllerStateV1 {
    pub fn audit_limit(&self) -> usize {
        self.audit_budget
            .as_ref()
            .map_or(BAR_AUDIT_LIMIT_V1, |budget| budget.maximum_rows)
    }
}
