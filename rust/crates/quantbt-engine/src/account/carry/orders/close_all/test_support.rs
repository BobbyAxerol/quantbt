use super::*;
use crate::orders::{
    algorithms_v1::TriggerSourceV1,
    budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1},
    lifecycle_v1::ReportModeV1,
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

pub(super) const A: AccountId = AccountId(7);
pub(super) const I: InstrumentId = InstrumentId(0);
pub(super) const C: CurrencyId = CurrencyId(0);
pub(super) fn spec() -> CloseAllSpecV1 {
    crate::orders::close_all_v1::tests::spec()
}
pub(super) fn q(s: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(s.parse().unwrap()).unwrap()
}

pub(super) fn event(id: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id + 100,
        source_sequence: 0,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 1,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::Order(action),
    }
}

pub(super) fn profile() -> OrderExecutionProfileV1 {
    OrderExecutionProfileV1 {
        revision: 1,
        report_mode: ReportModeV1::Incremental,
        maximum_orders: 32,
        maximum_reports_per_order: 64,
        maximum_commands_per_callback: 16,
        submit_latency_ns: 0,
        cancel_latency_ns: 4,
        amend_latency_ns: 0,
        feedback_latency_ns: 50,
    }
}

pub(super) fn binding() -> OrderInstrumentBindingV1 {
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::NativePerLot,
        rate: "0.01".parse().unwrap(),
        minimum_count: 0,
    };
    OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Position { instrument: I },
        price_quantum: q("1"),
        quantity_quantum: q("1"),
        minimum_lots: 1,
        maximum_lots: 1000,
        minimum_quote_notional_count: 0,
        lower_price_ticks: Some(1),
        upper_price_ticks: Some(200),
        maker_fees: vec![fee],
        taker_fees: vec![fee],
    }
}

pub(super) fn request(lots: i64, retention: FinancialRetentionV1) -> FinancialReplayRequestV1 {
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
            currencies: vec![NativeCurrencySpecV1 {
                quantum: q("0.01"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: C,
                quantity_quantum: q("1"),
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 1000,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([(
                (A, C),
                NativeBalanceV1 {
                    available: 100000,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots,
                    average_entry: if lots == 0 { 0.0 } else { 100.0 },
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::ModelProposal,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: C,
            fx_to_reporting: vec![price(1.0)],
            instrument_marks: vec![price(100.0)],
            collateral_haircuts: vec![1.0],
            locked_collateral_eligible: vec![false],
            profile_revision: 1,
        },
    }
}

pub(super) fn bundle(mut events: Vec<CarryEventV1>) -> CarryBundleV1 {
    events.push(event(
        1,
        0,
        OrderActionV1::Configure {
            profile: profile(),
            instruments: vec![binding()],
            risk: None,
        },
    ));
    let mut configured = event(2, 1, OrderActionV1::ConfigureCloseAll(vec![spec()]));
    configured.causes = vec![1];
    events.push(configured);
    CarryBundleV1 {
        version: 1,
        events,
        maximum_events: 1000,
        max_events_per_timestamp: 256,
        max_microstep: 64,
    }
}

pub(super) fn session(lots: i64, events: Vec<CarryEventV1>) -> CarrySessionV1 {
    CarrySessionV1::new(request(lots, FinancialRetentionV1::Audit), bundle(events)).unwrap()
}

pub(super) fn session_with_risk(lots: i64, events: Vec<CarryEventV1>) -> CarrySessionV1 {
    use crate::account::risk::*;
    let request = request(lots, FinancialRetentionV1::Audit);
    let risk = RiskRequestV1 {
        version: 1,
        frame: request.valuation.clone(),
        profiles: vec![RiskProfileV1 {
            account: A,
            profile_id: 1,
            revision: 1,
            effective_at: 0,
            available_at: 0,
            maximum_age_ns: 1000,
            method: RiskMethodV1::Gross,
            collateral: vec![RiskCollateralScheduleV1 {
                currency: C,
                mode: RiskTierModeV1::Marginal,
                tiers: vec![RiskCollateralTierV1 {
                    upper_bound: None,
                    factor: 1.0,
                }],
                locked_eligible: false,
            }],
            margin: RiskMarginParametersV1 {
                initial_rate: 0.1,
                maintenance_rate: 0.05,
                initial_floor: 0.0,
                maintenance_floor: 0.0,
                initial_addon: 0.0,
                maintenance_addon: 0.0,
            },
        }],
        scenarios: vec![],
        obligations: vec![],
        horizons: vec![0, 100],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    };
    let mut bundle = bundle(events);
    for event in &mut bundle.events {
        if let CarryActionV1::Order(OrderActionV1::Configure { risk: target, .. }) =
            &mut event.action
        {
            *target = Some(Box::new(risk.clone()));
        }
    }
    CarrySessionV1::new(request, bundle).unwrap()
}

pub(super) fn observation(id: u64, at: i64, price_ticks: i64) -> CarryEventV1 {
    event(
        id,
        at,
        OrderActionV1::AlgorithmObservation {
            symbol: 0,
            source: TriggerSourceV1::Last,
            price_ticks,
        },
    )
}

pub(super) fn opportunity(id: u64, at: i64, side: i8, lots: i64) -> CarryEventV1 {
    event(
        id,
        at,
        OrderActionV1::Opportunity(OrderOpportunityV1 {
            liquidity_id: id,
            symbol: 0,
            side,
            lots,
            price_ticks: 100,
            role: OrderLiquidityRoleV1::Taker,
            maximum_age_ns: 100,
        }),
    )
}

pub(super) fn place(id: u64, side: i8, lots: i64, tif: OrderTimeInForceV1) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: id,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: id,
            task_id: id + 1000,
            revision_id: 1,
            account: A,
            symbol: 0,
            side,
            style: OrderStyleV1::Market,
            tif,
            demand: OrderDemandV1::Lots(lots),
            reduce_only: false,
            post_only: false,
        }),
    }
}

pub(super) fn output(s: &CarrySessionV1, at: i64) -> OrderExecutionOutputV1 {
    s.order_execution()
        .unwrap()
        .output(s.account(), s.retention, at)
        .unwrap()
}

pub(super) fn position(s: &CarrySessionV1) -> i64 {
    s.account().state().positions[&(A, I)].lots
}

pub(super) fn operation(id: u64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 0,
        economic_at: 5,
        available_at: 5,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}
