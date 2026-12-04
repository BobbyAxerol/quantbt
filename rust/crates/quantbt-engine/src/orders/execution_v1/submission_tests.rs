use super::*;
use crate::account::native_currency::*;
use crate::orders::lifecycle_v1::*;
use crate::session::causal_clock::EventTimesV1;
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::sync::Arc;

fn state() -> OrderExecutionStateV1 {
    let q = |value: &str| DecimalQuantumV1::new(value.parse().unwrap()).unwrap();
    let currency = NativeCurrencySpecV1 {
        quantum: q("0.01"),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![AccountId(0)],
        currencies: vec![currency.clone(), currency],
        instruments: vec![],
        maximum_operations: 1000,
    });
    let account = FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances: BTreeMap::new(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Score,
    )
    .unwrap();
    OrderExecutionStateV1::new(
        OrderExecutionProfileV1 {
            report_mode: crate::orders::lifecycle_v1::ReportModeV1::Incremental,
            revision: 1,
            maximum_orders: 16,
            maximum_reports_per_order: 64,
            maximum_commands_per_callback: 8,
            submit_latency_ns: 0,
            cancel_latency_ns: 4,
            amend_latency_ns: 0,
            feedback_latency_ns: 2,
        },
        vec![OrderInstrumentBindingV1 {
            symbol: 0,
            definition_revision: 0,
            kind: OrderInstrumentKindV1::Spot {
                base: CurrencyId(1),
                quote: CurrencyId(0),
            },
            price_quantum: q("0.01"),
            quantity_quantum: q("0.01"),
            minimum_lots: 1,
            maximum_lots: 100000,
            minimum_quote_notional_count: 0,
            lower_price_ticks: None,
            upper_price_ticks: None,
            maker_fees: vec![],
            taker_fees: vec![],
        }],
        None,
        &account,
        0,
    )
    .unwrap()
}

fn place(command: u64, order: u64, qty: i64) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: command,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: order,
            task_id: 1,
            revision_id: 1,
            account: AccountId(0),
            symbol: 0,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 10000 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(qty),
            reduce_only: false,
            post_only: false,
        }),
    }
}

fn times(at: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(at),
        available: TimestampNs(at),
        received: TimestampNs(at),
    }
}

fn partial(s: &mut OrderExecutionStateV1) -> OrderHandle {
    let batch = s.prepare_submissions(&[place(1, 7, 10)], 0).unwrap();
    s.commit_submissions(batch).unwrap();
    let handle = s.aliases.resolve(7).unwrap();
    let order = s.orders.get_mut(handle).unwrap();
    order
        .lifecycle
        .resolve(CommandResolutionV1 {
            command: CommandIdV1(1),
            times: times(1),
            economic_ordinal: None,
            decision: CommandDecisionV1::Accept,
        })
        .unwrap();
    order
        .lifecycle
        .apply_report(
            ExecutionReportV1 {
                order: OrderIdV1(7),
                id: ReportIdV1(1),
                revision: ReportRevisionV1(0),
                order_revision: OrderRevisionIdV1(1),
                times: times(10),
                economic_ordinal: None,
                value: ExecutionValueV1::Incremental {
                    fill: FillIdV1(1),
                    quantity: 3,
                    price_count: 10000,
                },
            },
            ReportAdmissionV1::Original,
        )
        .unwrap();
    s.generation += 1;
    handle
}

#[test]
fn structural_failure_discards_all_unsubmitted_metadata() {
    let s = state();
    let result = s.prepare_submissions(&[place(1, 7, 10), place(2, 8, -1)], 0);
    assert!(matches!(
        result,
        Err(FinancialErrorV1::InvalidInput("order place shape"))
    ));
    assert_eq!(s.order_count(), 0);
    assert!(s.commands.is_empty());
    assert!(s.aliases.is_empty());
    assert_eq!(s.generation, 0);
}

#[test]
fn submission_is_not_acceptance_or_financial_execution() {
    let mut s = state();
    let batch = s.prepare_submissions(&[place(1, 7, 10)], 0).unwrap();
    assert_eq!(s.order_count(), 0);
    s.commit_submissions(batch).unwrap();
    let order = s.orders.get(s.aliases.resolve(7).unwrap()).unwrap();
    assert_eq!(order.lifecycle.lifecycle(), LifecycleV1::Submitted);
    assert_eq!(order.lifecycle.quantities().accepted_total, 0);
    assert_eq!(order.lifecycle.quantities().pending_submission, 10);
    assert_eq!(order.lifecycle.quantities().working, 0);
    assert!(order.reservation_id.is_none());
    assert_eq!(s.indexes.active_count(), 0);
}

#[test]
fn retries_are_noop_and_changed_command_identity_conflicts() {
    let mut s = state();
    let batch = s.prepare_submissions(&[place(1, 7, 10)], 0).unwrap();
    s.commit_submissions(batch).unwrap();
    let before = s.generation;
    let retry = s.prepare_submissions(&[place(1, 7, 10)], 5).unwrap();
    assert!(retry.commands().is_empty());
    assert!(s.commit_submissions(retry).unwrap().is_empty());
    assert_eq!(s.generation, before);
    assert!(matches!(
        s.prepare_submissions(&[place(1, 7, 11)], 5),
        Err(FinancialErrorV1::DuplicateConflict)
    ));
    assert_eq!(s.order_count(), 1);
}

#[test]
fn independent_business_rejection_does_not_make_an_atomic_package() {
    let mut s = state();
    let batch = s
        .prepare_submissions(&[place(1, 7, 10), place(2, 7, 10), place(3, 8, 10)], 0)
        .unwrap();
    assert_eq!(
        batch.commands()[1].early_rejection,
        Some("ORDER_ID_ALREADY_USED")
    );
    let rows = s.commit_submissions(batch).unwrap();
    assert_eq!(rows.len(), 3);
    assert_eq!(s.order_count(), 2);
    assert_eq!(s.commands.len(), 3);
}

#[test]
fn quantity_only_amendment_keeps_limit_price_and_actual_filled_amount() {
    let mut s = state();
    let handle = partial(&mut s);
    let command = OrderCommandV1 {
        command_id: 2,
        kind: OrderCommandKindV1::Amend {
            order_id: 7,
            revision_id: 2,
            total: OrderDemandV1::Lots(8),
            price_ticks: None,
        },
    };
    let batch = s.prepare_submissions(&[command], 20).unwrap();
    s.commit_submissions(batch).unwrap();
    let order = s.orders.get(handle).unwrap();
    assert_eq!(order.lifecycle.quantities().filled, 3);
    assert_eq!(order.lifecycle.quantities().working, 7);
    assert!(matches!(
        order.lifecycle.pending_command().unwrap().kind,
        CommandKindV1::Amend {
            terms: OrderTermsV1 {
                total: 8,
                price_count: Some(10000)
            },
            ..
        }
    ));
    assert_eq!(order.lifecycle.current_revision().unwrap().terms.total, 10);
}

#[test]
fn pending_cancel_retains_unfilled_commitment() {
    let mut s = state();
    let handle = partial(&mut s);
    let batch = s
        .prepare_submissions(
            &[OrderCommandV1 {
                command_id: 2,
                kind: OrderCommandKindV1::Cancel { order_id: 7 },
            }],
            20,
        )
        .unwrap();
    s.commit_submissions(batch).unwrap();
    let order = s.orders.get(handle).unwrap();
    assert_eq!(order.lifecycle.quantities().working, 7);
    assert_eq!(order.lifecycle.quantities().terminal_remainder, 0);
    assert_eq!(
        order.lifecycle.pending_action(),
        Some(PendingActionV1::Cancel(CommandIdV1(2)))
    );
}

#[test]
fn amendment_cannot_silently_change_the_demand_unit() {
    let mut s = state();
    let handle = partial(&mut s);
    let command = OrderCommandV1 {
        command_id: 2,
        kind: OrderCommandKindV1::Amend {
            order_id: 7,
            revision_id: 2,
            total: OrderDemandV1::Quote {
                count: 100,
                mode: crate::orders::budget_v1::OrderQuoteBudgetModeV1::TradeNotional,
            },
            price_ticks: None,
        },
    };
    let batch = s.prepare_submissions(&[command], 20).unwrap();
    assert_eq!(
        batch.commands()[0].early_rejection,
        Some("ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED")
    );
    s.commit_submissions(batch).unwrap();
    assert!(
        s.orders
            .get(handle)
            .unwrap()
            .lifecycle
            .pending_command()
            .is_none()
    );
}

#[test]
fn foreign_and_stale_prepared_metadata_cannot_commit() {
    let mut a = state();
    let mut b = state();
    let batch = a.prepare_submissions(&[place(1, 7, 10)], 0).unwrap();
    assert!(matches!(
        b.commit_submissions(batch),
        Err(FinancialErrorV1::StalePreview)
    ));
    assert_eq!(b.order_count(), 0);
    let stale = a.prepare_submissions(&[place(2, 8, 10)], 0).unwrap();
    let fresh = a.prepare_submissions(&[place(1, 7, 10)], 0).unwrap();
    a.commit_submissions(fresh).unwrap();
    assert!(matches!(
        a.commit_submissions(stale),
        Err(FinancialErrorV1::StalePreview)
    ));
    assert_eq!(a.order_count(), 1);
    assert!(a.aliases.resolve(8).is_none());
}
