//! Exact owned frontier records. Getters copy containers; no mutable native view.
use super::positions::{PositionProjection, side_name};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::orders::{algorithms_v1::*, execution_v1::*, lifecycle_v1::*};

type OrderRow = (
    u64,
    u64,
    u64,
    &'static str,
    Option<(u64, &'static str)>,
    [u64; 7],
    i64,
    Option<u64>,
    Vec<(u16, i64)>,
);
type PolicyRow = (
    u64,
    Option<i64>,
    &'static str,
    Option<&'static str>,
    [i64; 8],
    [i64; 5],
);
type ChildRow = (u64, u64, String, i64, i64, i64, Option<&'static str>, bool);
type RequestRow = (
    u64,
    u32,
    u32,
    i8,
    &'static str,
    &'static str,
    Option<i64>,
    &'static str,
    i64,
    Option<i64>,
    [bool; 2],
);
type TerminalRow = (u64, &'static str, [i64; 3], Option<u64>);
pub(super) type BusinessRow = (
    u64,
    u64,
    u64,
    u64,
    u64,
    u64,
    [i64; 4],
    u32,
    &'static str,
    bool,
    bool,
);

#[derive(Clone)]
#[pyclass(frozen, skip_from_py_object, module = "_quantbt_native")]
pub struct OrderReportFrontierCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub event_id: u64,
    #[pyo3(get)]
    pub report_id: Option<u64>,
    #[pyo3(get)]
    pub at: i64,
    #[pyo3(get)]
    pub microstep: u32,
    #[pyo3(get)]
    pub phase: &'static str,
    #[pyo3(get)]
    pub actor: &'static str,
    #[pyo3(get)]
    pub clocks: [i64; 3],
    #[pyo3(get)]
    pub dispatch_clocks: [i64; 3],
    #[pyo3(get)]
    pub committed_operation_id: Option<u64>,
    #[pyo3(get)]
    pub balances: Vec<(u32, u16, [i64; 7])>,
    #[pyo3(get)]
    pub known_balances: Vec<(u32, u16, [i128; 7])>,
    #[pyo3(get)]
    pub positions: Vec<(u32, u32, i64)>,
    #[pyo3(get)]
    pub known_positions: Vec<(u32, u32, i128)>,
    #[pyo3(get)]
    pub positions_by_side: Vec<(u32, u32, &'static str, i64)>,
    #[pyo3(get)]
    pub known_positions_by_side: Vec<(u32, u32, &'static str, i128)>,
    #[pyo3(get)]
    pub orders: Vec<OrderRow>,
    #[pyo3(get)]
    pub policies: Vec<PolicyRow>,
    #[pyo3(get)]
    pub children: Vec<ChildRow>,
    #[pyo3(get)]
    pub order_requests: Vec<RequestRow>,
    #[pyo3(get)]
    pub order_terminals: Vec<TerminalRow>,
}

impl OrderReportFrontierCore {
    pub(super) fn adapt(row: &OrderReportFrontierV1) -> PyResult<Self> {
        let actual = PositionProjection::adapt(
            row.positions
                .iter()
                .map(|&(key, lots)| (key, i128::from(lots))),
        )?;
        let known = PositionProjection::adapt(row.known_positions.iter().copied())?;
        let overflow =
            || PyValueError::new_err("frontier net position exceeds the published count range");
        Ok(Self { schema_version: 1, event_id: row.event_id, report_id: row.report_id,
            at: row.at, microstep: row.microstep,
            phase: match row.phase {
                OrderFrontierPhaseV1::NativeReportApplied => "native_report_applied",
                OrderFrontierPhaseV1::ClientReportApplied => "client_report_applied",
                OrderFrontierPhaseV1::CorrectiveDispatchCompleted => "corrective_dispatch_completed",
            },
            actor: match row.actor { AlgorithmLocusV1::Client => "client", AlgorithmLocusV1::Native => "native" },
            clocks: [row.economic_at, row.available_at, row.received_at],
            dispatch_clocks: row.dispatch_clocks,
            committed_operation_id: row.committed_operation_id,
            balances: row.balances.iter().map(|((a,c), counts)| (a.0,c.0,*counts)).collect(),
            known_balances: row.known_balances.iter().map(|((a,c), counts)| (a.0,c.0,*counts)).collect(),
            positions: actual.net.into_iter().map(|((account, instrument), lots)| {
                let lots = lots.and_then(|count| i64::try_from(count).ok()).ok_or_else(overflow)?;
                Ok((account, instrument, lots))
            }).collect::<PyResult<_>>()?,
            known_positions: known.net.into_iter().map(|((account, instrument), lots)| {
                Ok((account, instrument, lots.ok_or_else(overflow)?))
            }).collect::<PyResult<_>>()?,
            positions_by_side: actual.sides.into_iter().map(|(account, instrument, side, lots)| {
                let lots = i64::try_from(lots).map_err(|_| PyValueError::new_err("frontier position exceeds the published count range"))?;
                Ok((account, instrument, side_name(side), lots))
            }).collect::<PyResult<_>>()?,
            known_positions_by_side: known.sides.into_iter().map(|(account, instrument, side, lots)| {
                (account, instrument, side_name(side), lots)
            }).collect(),
            orders: row.orders.iter().map(|r| {
                let q = r.quantities;
                let pending = r.pending_action.map(|p| match p {
                    PendingActionV1::Submit(id) => (id.0,"submit"),
                    PendingActionV1::Cancel(id) => (id.0,"cancel"),
                    PendingActionV1::Amend(id) => (id.0,"amend"),
                });
                let status = match r.lifecycle {
                    LifecycleV1::Created => "Created", LifecycleV1::Submitted => "Submitted",
                    LifecycleV1::Working => "Working", LifecycleV1::PartiallyFilled => "PartiallyFilled",
                    LifecycleV1::Terminal(t) => match t.reason {
                        TerminalReasonV1::Filled => "Filled", TerminalReasonV1::Rejected => "Rejected",
                        TerminalReasonV1::Expired => "Expired", TerminalReasonV1::Canceled => "Canceled",
                    },
                };
                (r.current_request.order_id, r.current_request.task_id, r.current_request.revision_id,
                    status, pending, [q.original_total,q.accepted_total,q.filled,q.leaves,
                        q.working,q.pending_submission,q.terminal_remainder],
                    r.actual_fill_lots,r.reservation_id,
                    r.reserved_resources.iter().map(|a| (a.currency.0,a.count)).collect())
            }).collect(),
            policies: row.algorithms.iter().map(|k| (k.spec.policy_id,k.known_at,
                match k.status { AlgorithmStatusV1::Waiting=>"Waiting", AlgorithmStatusV1::Running=>"Running",
                    AlgorithmStatusV1::Complete=>"Complete", AlgorithmStatusV1::Incomplete=>"Incomplete" },
                k.reason,[k.original_target_count,k.filled_count,k.working_count,k.pending_count,
                    k.unreleased_count,k.terminal_unfilled_count,k.actual_fill_lots,k.exit_fill_lots],
                [k.open_protection_lots,k.virtual_protection_lots,k.exit_committed_lots,
                    k.pending_protection_lots,k.actions as i64])).collect(),
            children: row.algorithms.iter().flat_map(|k| k.children.iter().map(move |c| (
                k.spec.policy_id,c.order_id,format!("{:?}",c.role),c.filled_count,c.working_count,
                c.committed_count,c.pending.map(|pending| match pending {
                    AlgorithmPendingV1::Submit => "submit", AlgorithmPendingV1::Cancel => "cancel",
                    AlgorithmPendingV1::Amend => "amend",
                }),c.terminal))).collect(),
            order_requests: row.orders.iter().map(|r| {
                let p = &r.current_request;
                let (style, price) = match p.style { OrderStyleV1::Market => ("market",None),
                    OrderStyleV1::Limit { price_ticks } => ("limit",Some(price_ticks)) };
                let (tif, expires) = match p.tif {
                    OrderTimeInForceV1::Gtc => ("gtc",None), OrderTimeInForceV1::Ioc => ("ioc",None),
                    OrderTimeInForceV1::Fok => ("fok",None),
                    OrderTimeInForceV1::Gtd {expires_at} => ("gtd",Some(expires_at)),
                };
                let (unit,count) = match p.demand { OrderDemandV1::Lots(count) => ("lots",count),
                    OrderDemandV1::Quote {count,mode} => (match mode {
                        quantbt_engine::orders::budget_v1::OrderQuoteBudgetModeV1::TradeNotional => "quote_notional",
                        quantbt_engine::orders::budget_v1::OrderQuoteBudgetModeV1::FeeInclusive => "quote_fee_inclusive",
                    },count) };
                (p.order_id,p.account.0,p.symbol,p.side,style,tif,expires,unit,count,price,[p.reduce_only,p.post_only])
            }).collect(),
            order_terminals: row.orders.iter().filter_map(|r| {
                let LifecycleV1::Terminal(t) = r.lifecycle else { return None; };
                Some((r.current_request.order_id,match t.reason { TerminalReasonV1::Filled => "Filled",
                    TerminalReasonV1::Rejected => "Rejected", TerminalReasonV1::Expired => "Expired",
                    TerminalReasonV1::Canceled => "Canceled" },
                    [t.times.economic.0,t.times.available.0,t.times.received.0],t.economic_ordinal.map(|id|id.0)))
            }).collect(),
        })
    }
}

pub(super) fn business(rows: &[(OrderBusinessResponseV1, bool, bool)]) -> Vec<BusinessRow> {
    rows.iter()
        .map(|(r, pending, resolved)| {
            (
                r.event_id,
                r.source_id,
                r.source_sequence,
                r.command_id,
                r.order_id,
                r.revision_id,
                [r.economic_at, r.effective_at, r.available_at, r.received_at],
                r.microstep,
                match r.outcome {
                    OrderBusinessOutcomeV1::PlaceAccepted => "place_accepted",
                    OrderBusinessOutcomeV1::PlaceRejected => "place_rejected",
                    OrderBusinessOutcomeV1::PlaceRateLimited => "place_rate_limited",
                    OrderBusinessOutcomeV1::CancelRejected => "cancel_rejected",
                    OrderBusinessOutcomeV1::CancelAccepted => "cancel_accepted",
                    OrderBusinessOutcomeV1::AmendAccepted => "amend_accepted",
                    OrderBusinessOutcomeV1::AmendRejected => "amend_rejected",
                },
                *pending,
                *resolved,
            )
        })
        .collect()
}
