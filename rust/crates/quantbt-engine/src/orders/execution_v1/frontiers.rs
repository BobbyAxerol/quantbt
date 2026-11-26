//! Owned audit snapshots, never exposed as a strategy's observation context.
use super::*;
use crate::{account::native_currency::*, orders::algorithms_v1::*};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum OrderFrontierPhaseV1 {
    NativeReportApplied,
    ClientReportApplied,
    CorrectiveDispatchCompleted,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderReportFrontierV1 {
    pub event_id: u64,
    pub report_id: Option<u64>,
    pub at: i64,
    pub microstep: u32,
    pub phase: OrderFrontierPhaseV1,
    pub actor: AlgorithmLocusV1,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub dispatch_clocks: [i64; 3],
    pub committed_operation_id: Option<u64>,
    pub balances: Vec<(BalanceKeyV1, [i64; 7])>,
    pub known_balances: Vec<(BalanceKeyV1, [i128; 7])>,
    pub positions: Vec<(PositionKeyV1, i64)>,
    pub known_positions: Vec<(PositionKeyV1, i128)>,
    pub orders: Vec<OrderFinalObservationV1>,
    pub algorithms: Vec<AlgorithmOutputV1>,
}

impl OrderExecutionStateV1 {
    pub(crate) fn frontier_orders(
        &self,
        account: &FinancialAccountV1,
    ) -> Vec<OrderFinalObservationV1> {
        self.orders
            .iter()
            .map(|(_, row)| OrderFinalObservationV1 {
                current_request: row.place.clone(),
                lifecycle: row.lifecycle.lifecycle(),
                pending_action: row.lifecycle.pending_action(),
                quantities: row.lifecycle.quantities(),
                actual_fill_lots: row.actual_fill_lots,
                reservation_id: row.reservation_id,
                reserved_resources: row
                    .reservation_id
                    .and_then(|id| account.state().reservations.get(&id))
                    .map_or_else(Vec::new, |reserve| reserve.remaining.clone()),
            })
            .collect()
    }
}
