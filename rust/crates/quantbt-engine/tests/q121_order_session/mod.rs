use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};
use std::{collections::BTreeMap, sync::Arc};

pub const A: AccountId = AccountId(7);
pub const QUOTE: CurrencyId = CurrencyId(0);
pub const BASE: CurrencyId = CurrencyId(1);

pub fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(value.parse().unwrap()).unwrap()
}

pub fn profile() -> OrderExecutionProfileV1 {
    OrderExecutionProfileV1 {
        report_mode: quantbt_engine::orders::lifecycle_v1::ReportModeV1::Incremental,
        revision: 1,
        maximum_orders: 32,
        maximum_reports_per_order: 64,
        maximum_commands_per_callback: 16,
        submit_latency_ns: 0,
        cancel_latency_ns: 4,
        amend_latency_ns: 0,
        feedback_latency_ns: 2,
    }
}

pub fn binding() -> OrderInstrumentBindingV1 {
    OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Spot {
            base: BASE,
            quote: QUOTE,
        },
        price_quantum: quantum("0.01"),
        quantity_quantum: quantum("1"),
        minimum_lots: 1,
        maximum_lots: 1000,
        minimum_quote_notional_count: 0,
        lower_price_ticks: Some(1),
        upper_price_ticks: Some(1000),
        maker_fees: vec![],
        taker_fees: vec![],
    }
}

pub fn event(id: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: 100 + id,
        source_sequence: 0,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::Order(action),
    }
}

pub fn request(cash: i64, retention: FinancialRetentionV1) -> FinancialReplayRequestV1 {
    let currency = NativeCurrencySpecV1 {
        quantum: quantum("0.01"),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    let price = |value| {
        Some(FinancialPriceV1 {
            value,
            economic_at: 0,
            available_at: 0,
            revision: 1,
            maximum_age_ns: 1000,
        })
    };
    FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![A],
            currencies: vec![currency.clone(), currency],
            instruments: vec![],
            maximum_operations: 1000,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, QUOTE),
                NativeBalanceV1 {
                    available: cash,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::ModelProposal,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: QUOTE,
            fx_to_reporting: vec![price(1.0), price(10.0)],
            instrument_marks: vec![],
            collateral_haircuts: vec![1.0; 2],
            locked_collateral_eligible: vec![false; 2],
            profile_revision: 1,
        },
    }
}

#[allow(
    dead_code,
    reason = "only some integration test targets create an order session"
)]
pub fn session(events: Vec<CarryEventV1>, retention: FinancialRetentionV1) -> CarrySessionV1 {
    custom_session(events, retention, profile(), binding(), 100000)
}

#[allow(
    dead_code,
    reason = "only some integration test targets create an order session"
)]
pub fn custom_session(
    mut events: Vec<CarryEventV1>,
    retention: FinancialRetentionV1,
    profile: OrderExecutionProfileV1,
    binding: OrderInstrumentBindingV1,
    cash: i64,
) -> CarrySessionV1 {
    events.push(event(
        1,
        0,
        OrderActionV1::Configure {
            profile,
            instruments: vec![binding],
            risk: None,
        },
    ));
    CarrySessionV1::new(
        request(cash, retention),
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 1000,
            max_events_per_timestamp: 200,
            max_microstep: 32,
        },
    )
    .unwrap()
}

#[allow(dead_code, reason = "only some integration test targets place orders")]
pub fn place(id: u64, lots: i64, tif: OrderTimeInForceV1) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: id,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: id,
            task_id: id + 1000,
            revision_id: 1,
            account: A,
            symbol: 0,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 1000 },
            tif,
            demand: OrderDemandV1::Lots(lots),
            reduce_only: false,
            post_only: false,
        }),
    }
}

#[allow(
    dead_code,
    reason = "only some integration test targets emit liquidity events"
)]
pub fn opportunity(id: u64, at: i64, lots: i64) -> CarryEventV1 {
    event(
        id,
        at,
        OrderActionV1::Opportunity(OrderOpportunityV1 {
            liquidity_id: id,
            symbol: 0,
            side: 1,
            price_ticks: 1000,
            lots,
            role: OrderLiquidityRoleV1::Taker,
            maximum_age_ns: 100,
        }),
    )
}

#[allow(
    dead_code,
    reason = "only some integration test targets inspect order reports"
)]
pub fn reports(session: &CarrySessionV1) -> Vec<OrderReportV1> {
    let owner = session.order_execution().unwrap();
    (1..owner.next_report_id())
        .filter_map(|id| owner.order_report(id).cloned())
        .collect()
}
