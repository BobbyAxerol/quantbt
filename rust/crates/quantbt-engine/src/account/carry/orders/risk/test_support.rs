use super::*;
use crate::{
    account::carry::{CARRY_SCHEMA_V1, CarryBundleV1},
    orders::{IndexOrderState, lifecycle_v1::*},
    session::causal_clock::EventTimesV1,
};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, ExternalOrderId, InstrumentId, SymbolId, TimestampNs},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

pub(super) const A: AccountId = AccountId(0);
pub(super) const USD: CurrencyId = CurrencyId(0);
pub(super) const ALT: CurrencyId = CurrencyId(1);

pub(super) fn working_order(id: u64, side: i8, lots: i64) -> NativeOrderV1 {
    let mut lifecycle = SingleOrderV1::new(
        OrderIdV1(id),
        TaskIdV1(id),
        ReportModeV1::Incremental,
        HistoryLimitsV1 {
            commands: 16,
            accepted_revisions: 16,
            reports: 16,
        },
    )
    .unwrap();
    lifecycle
        .request(CommandRequestV1 {
            order: OrderIdV1(id),
            id: CommandIdV1(id),
            requested_at: TimestampNs(100),
            kind: CommandKindV1::Submit {
                revision: OrderRevisionIdV1(1),
                terms: OrderTermsV1 {
                    total: lots as u64,
                    price_count: Some(100),
                },
            },
        })
        .unwrap();
    lifecycle
        .resolve(CommandResolutionV1 {
            command: CommandIdV1(id),
            times: EventTimesV1 {
                economic: TimestampNs(100),
                available: TimestampNs(100),
                received: TimestampNs(100),
            },
            economic_ordinal: None,
            decision: CommandDecisionV1::Accept,
        })
        .unwrap();
    NativeOrderV1 {
        place: OrderPlaceV1 {
            order_id: id,
            task_id: id,
            revision_id: 1,
            account: A,
            symbol: 0,
            side,
            style: OrderStyleV1::Limit { price_ticks: 100 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(lots),
            reduce_only: false,
            post_only: false,
        },
        lifecycle,
        quote_budget: None,
        actual_fill_lots: 0,
        reservation_id: None,
        sequence: id,
        reserve_price_ticks: 100,
        last_command_id: id,
    }
}

pub(super) fn fixture(cash: i64, lots: i64) -> (CarrySessionV1, NativeOrderV1) {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![A],
        currencies: vec![
            NativeCurrencySpecV1 {
                quantum,
                rounding: RoundingMode::HalfEven,
                principal_limit: 0
            };
            2
        ],
        instruments: vec![FinancialInstrumentV1 {
            settlement: USD,
            quantity_quantum: quantum,
            multiplier: "1".parse().unwrap(),
            product: FinancialProductV1::Linear,
            price_domain: PriceDomain::Positive,
        }],
        maximum_operations: 128,
    });
    let price = |value| {
        Some(FinancialPriceV1 {
            value,
            economic_at: 100,
            available_at: 100,
            revision: 7,
            maximum_age_ns: 1000,
        })
    };
    let frame = FinancialValuationFrameV1 {
        as_of: 100,
        reporting_currency: USD,
        fx_to_reporting: vec![price(1.0), price(2.0)],
        instrument_marks: vec![price(100.0)],
        collateral_haircuts: vec![1.0; 2],
        locked_collateral_eligible: vec![false; 2],
        profile_revision: 5,
    };
    let risk = RiskRequestV1 {
        version: RISK_SCHEMA_V1,
        frame: frame.clone(),
        profiles: vec![RiskProfileV1 {
            account: A,
            profile_id: 1,
            revision: 3,
            effective_at: 100,
            available_at: 100,
            maximum_age_ns: 1000,
            method: RiskMethodV1::Gross,
            collateral: [USD, ALT]
                .into_iter()
                .map(|currency| RiskCollateralScheduleV1 {
                    currency,
                    mode: RiskTierModeV1::Marginal,
                    tiers: vec![RiskCollateralTierV1 {
                        upper_bound: None,
                        factor: 1.0,
                    }],
                    locked_eligible: false,
                })
                .collect(),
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
        horizons: vec![100, 200],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    };
    let mut session = CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan,
            opening: FinancialStateV1 {
                balances: BTreeMap::from([(
                    (A, USD),
                    NativeBalanceV1 {
                        available: cash,
                        ..Default::default()
                    },
                )]),
                positions: BTreeMap::from([(
                    (A, InstrumentId(0)),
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
            retention: FinancialRetentionV1::Audit,
            valuation: frame,
        },
        CarryBundleV1 {
            version: CARRY_SCHEMA_V1,
            events: vec![],
            maximum_events: 128,
            max_events_per_timestamp: 64,
            max_microstep: 16,
        },
    )
    .unwrap();
    let binding = OrderInstrumentBindingV1 {
        symbol: 0,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Position {
            instrument: InstrumentId(0),
        },
        price_quantum: quantum,
        quantity_quantum: quantum,
        minimum_lots: 1,
        maximum_lots: 100,
        minimum_quote_notional_count: 0,
        lower_price_ticks: Some(1),
        upper_price_ticks: Some(100),
        maker_fees: vec![],
        taker_fees: vec![],
    };
    let mut spot = binding.clone();
    spot.symbol = 1;
    spot.kind = OrderInstrumentKindV1::Spot {
        base: ALT,
        quote: USD,
    };
    session.order_execution = Some(
        OrderExecutionStateV1::new(
            OrderExecutionProfileV1 {
                report_mode: crate::orders::lifecycle_v1::ReportModeV1::Incremental,
                revision: 1,
                maximum_orders: 32,
                maximum_reports_per_order: 16,
                maximum_commands_per_callback: 16,
                submit_latency_ns: 0,
                cancel_latency_ns: 0,
                amend_latency_ns: 0,
                feedback_latency_ns: 0,
            },
            vec![binding, spot],
            Some(Box::new(risk)),
            &session.account,
            100,
        )
        .unwrap(),
    );
    // Deliberately incompatible display valuation: risk must never read it.
    session.frame.reporting_currency = ALT;
    session.frame.fx_to_reporting = vec![price(2.0), price(1.0)];
    session.frame.instrument_marks = vec![price(9999.0)];
    (session, working_order(100, -1, 2))
}

pub(super) fn proposed(
    session: &CarrySessionV1,
    order: &NativeOrderV1,
    at: i64,
) -> FinancialOperationV1 {
    fill_operation(
        session.order_binding(order).unwrap(),
        OrderLiquidityRoleV1::Taker,
        &session.account.plan,
        A,
        match order.place.demand {
            OrderDemandV1::Lots(lots) => lots * i64::from(order.place.side),
            _ => unreachable!(),
        },
        100,
        1 << 61,
        at,
    )
    .unwrap()
}

pub(super) fn pending(session: &mut CarrySessionV1, order: NativeOrderV1) {
    let state = session.order_execution.as_mut().unwrap();
    let index = IndexOrderState {
        symbol: SymbolId(order.place.symbol),
        active: true,
        waiting_parent: false,
        sequence: order.sequence,
        parent_id: ExternalOrderId(-1),
        oco_id: -1,
        expire_bar: None,
    };
    let handle = state.orders.insert(order).unwrap();
    state.indexes.insert(handle, index);
}
