//! Native integration/fault oracles. MAIN owns module wiring and execution.
use super::*;
use crate::orders::{
    budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1, OrderQuoteBudgetV1},
    execution_v1::effective_rules::{
        EffectiveFeeScheduleV1, EffectiveRuleStampV1, FeeVolumeScopeV1, VolumeFeeTierV1,
    },
    lifecycle_v1::{ReportModeV1, SingleOrderV1},
    liquidity_v1::*,
    received_v1::ReceivedProjectionV1,
};
use quantbt_domain::{
    ids::OrderHandle,
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::sync::Arc;

pub(super) const ACCOUNT: AccountId = AccountId(0);
pub(super) const CASH: CurrencyId = CurrencyId(0);
pub(super) const PACKAGE: u64 = 1;
pub(super) const QUOTE: u64 = 77;
pub(super) const FUTURE: u64 = 50;

#[derive(Clone, Copy, Debug)]
pub(super) enum Lane {
    Book,
    Quote,
}

impl Lane {
    fn quote(self) -> Option<u64> {
        match self {
            Self::Book => None,
            Self::Quote => Some(QUOTE),
        }
    }
}

pub(super) fn event(id: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: id,
        source_id: id,
        source_sequence: 0,
        economic_at: at,
        available_at: at,
        received_at: at,
        microstep: 0,
        revision: 0,
        causes: Vec::new(),
        fees: Vec::new(),
        action: CarryActionV1::Order(action),
    }
}

pub(super) fn command(
    id: u64,
    symbol: u32,
    side: i8,
    lots: i64,
    price: i64,
    tif: OrderTimeInForceV1,
) -> OrderCommandV1 {
    OrderCommandV1 {
        command_id: id,
        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
            order_id: id,
            task_id: id,
            revision_id: 1,
            account: ACCOUNT,
            symbol,
            side,
            style: OrderStyleV1::Limit { price_ticks: price },
            tif,
            demand: OrderDemandV1::Lots(lots),
            reduce_only: false,
            post_only: false,
        }),
    }
}

pub(super) fn fixture(lane: Lane) -> CarrySessionV1 {
    fixture_options(lane, None)
}

pub(super) struct ParentFixture {
    pub command: PackageParentCommandV1,
    pub locus: AlgorithmLocusV1,
    pub submit_latency: i64,
    pub duplicate: bool,
    pub target_units: i64,
}

pub(super) fn parent_fixture(options: ParentFixture) -> CarrySessionV1 {
    fixture_options(Lane::Quote, Some(options))
}

fn fixture_options(lane: Lane, parent: Option<ParentFixture>) -> CarrySessionV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::NativePerLot,
        rate: "1".parse().unwrap(),
        minimum_count: 0,
    };
    let bindings = (0..4)
        .map(|symbol| OrderInstrumentBindingV1 {
            symbol,
            definition_revision: 1,
            kind: OrderInstrumentKindV1::Spot {
                base: CurrencyId(symbol as u16 + 1),
                quote: CASH,
            },
            price_quantum: quantum,
            quantity_quantum: quantum,
            minimum_lots: 1,
            maximum_lots: 100,
            minimum_quote_notional_count: 0,
            lower_price_ticks: Some(1),
            upper_price_ticks: Some(100),
            maker_fees: vec![fee],
            taker_fees: vec![fee],
        })
        .collect();
    let nodes = [(1000, 0, 1, 2, 10), (2000, 1, -1, 3, 8), (3000, 2, 1, 1, 3)]
        .into_iter()
        .enumerate()
        .map(|(index, (id, symbol, side, lots, price))| PackageLegV1 {
            node_id: index as u64 + 1,
            after: Vec::new(),
            not_before: 10,
            resource: None,
            recovery: false,
            action: PackageLegActionV1::Trade(command(
                id,
                symbol,
                side,
                lots,
                price,
                OrderTimeInForceV1::Fok,
            )),
        })
        .collect();
    let spec = PackageSpecV1 {
        package_id: PACKAGE,
        profile_revision: 1,
        account: ACCOUNT,
        starts_at: 10,
        deadline_at: 100,
        policy: match lane {
            Lane::Book => PackagePolicyV1::SimAccountAtomic,
            Lane::Quote => PackagePolicyV1::ModeledRfq,
        },
        nodes,
        locus: parent
            .as_ref()
            .map_or(AlgorithmLocusV1::Native, |p| p.locus),
        maximum_steps: 32,
        maximum_attempts: 4,
        retry_delay_ns: 1,
        recovery_policy: PackageRecoveryV1::Abandon,
        hedge: None,
        target_units: parent.as_ref().map_or(2, |p| p.target_units),
        net_limit_count: Some(5),
        net_currency: Some(CASH),
        fees_included: true,
        sweep_currency: None,
        risk_recovery: false,
    };
    let mut events = vec![
        event(
            1,
            0,
            OrderActionV1::Configure {
                profile: OrderExecutionProfileV1 {
                    revision: 1,
                    report_mode: ReportModeV1::Incremental,
                    maximum_orders: 32,
                    maximum_reports_per_order: 32,
                    maximum_commands_per_callback: 16,
                    submit_latency_ns: parent.as_ref().map_or(0, |p| p.submit_latency),
                    cancel_latency_ns: if parent.is_some() { 4 } else { 0 },
                    amend_latency_ns: if parent.is_some() { 4 } else { 0 },
                    feedback_latency_ns: 2,
                },
                instruments: bindings,
                risk: None,
            },
        ),
        event(
            2,
            1,
            OrderActionV1::ConfigureLiquidity(LiquiditySpecV1 {
                revision: 1,
                model_id: 1,
                fidelity: LiquidityFidelityV1::Synthetic,
                maximum_levels: 2,
                maximum_age_ns: 1000,
                participation_ppm: None,
            }),
        ),
        event(
            3,
            1,
            OrderActionV1::ConfigureFees {
                scope: FeeVolumeScopeV1 {
                    account: ACCOUNT,
                    currency: CASH,
                },
                opening_volume_count: 0,
                schedules: vec![EffectiveFeeScheduleV1 {
                    stamp: EffectiveRuleStampV1 {
                        revision: 1,
                        effective_at: 0,
                        available_at: 0,
                    },
                    tiers: vec![VolumeFeeTierV1 {
                        minimum_committed_count: 0,
                        maker_override: None,
                        taker_override: None,
                    }],
                }],
            },
        ),
        event(
            4,
            2,
            if let Some(ref p) = parent {
                OrderActionV1::ConfigurePackagesControlled {
                    specs: vec![spec],
                    commands: vec![p.command.clone()],
                }
            } else {
                OrderActionV1::ConfigurePackages(vec![spec])
            },
        ),
        event(
            20,
            5,
            OrderActionV1::Submit(command(9000, 3, 1, 1, 7, OrderTimeInForceV1::Fok)),
        ),
        event(
            21,
            6,
            OrderActionV1::Submit(command(9100, 3, 1, 2, 6, OrderTimeInForceV1::Gtc)),
        ),
    ];
    for (symbol, bid, ask) in [(0, 9, 10), (1, 8, 9), (2, 2, 3), (3, 6, 7)] {
        events.push(event(
            10 + u64::from(symbol),
            3,
            OrderActionV1::Liquidity(LiquidityBookEventV1 {
                symbol,
                epoch: 1,
                sequence: 1,
                previous_sequence: None,
                kind: LiquidityEventKindV1::Snapshot { reset: true },
                levels: vec![
                    BookLevelV1 {
                        side: 1,
                        price_ticks: bid,
                        lots: 50,
                    },
                    BookLevelV1 {
                        side: -1,
                        price_ticks: ask,
                        lots: 50,
                    },
                ],
            }),
        ));
    }
    if let Lane::Quote = lane {
        events.push(event(
            30,
            4,
            OrderActionV1::PackageQuote(PackageQuoteV1 {
                quote_id: QUOTE,
                profile_revision: 1,
                account: ACCOUNT,
                package_id: PACKAGE,
                firm: true,
                revoked: false,
                valid_until: 90,
                minimum_units: 1,
                maximum_units: 2,
                net_currency: CASH,
                net_price_count: 5,
                fees_included: true,
                ratios: vec![2, -3, 1],
                prices: vec![10, 8, 3],
                parent_fok: parent.is_none(),
            }),
        ));
    }
    if let Some(p) = parent {
        events.push(event(
            700,
            20,
            OrderActionV1::PackageParentRequest(p.command.clone()),
        ));
        if p.duplicate {
            events.push(event(
                701,
                21,
                OrderActionV1::PackageParentRequest(p.command),
            ));
        }
        for (event_id, at, quote_id, capacity) in [(702, 22, 78, 1), (703, 28, 79, 2)] {
            events.push(event(
                event_id,
                at,
                OrderActionV1::PackageQuote(PackageQuoteV1 {
                    quote_id,
                    profile_revision: 1,
                    account: ACCOUNT,
                    package_id: PACKAGE,
                    firm: true,
                    revoked: false,
                    valid_until: 90,
                    minimum_units: 1,
                    maximum_units: capacity,
                    net_currency: CASH,
                    net_price_count: 5,
                    fees_included: true,
                    ratios: vec![2, -3, 1],
                    prices: vec![10, 8, 3],
                    parent_fok: false,
                }),
            ));
        }
    }
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![ACCOUNT],
                currencies: vec![
                    NativeCurrencySpecV1 {
                        quantum,
                        rounding: RoundingMode::HalfEven,
                        principal_limit: 0,
                    };
                    5
                ],
                instruments: Vec::new(),
                maximum_operations: 256,
            }),
            opening: FinancialStateV1 {
                balances: BTreeMap::from([
                    (
                        (ACCOUNT, CASH),
                        NativeBalanceV1 {
                            available: 1000,
                            ..Default::default()
                        },
                    ),
                    (
                        (ACCOUNT, CurrencyId(2)),
                        NativeBalanceV1 {
                            available: 20,
                            ..Default::default()
                        },
                    ),
                ]),
                positions: BTreeMap::new(),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
            operations: vec![FinancialOperationV1 {
                operation_id: FUTURE,
                source_event_id: FUTURE,
                causation_id: None,
                correlation_id: FUTURE,
                economic_at: 11,
                available_at: 11,
                definition_revision: 0,
                revision: 0,
                fees: Vec::new(),
                reservation: None,
                kind: FinancialOperationKindV1::SettledCashflow {
                    account: ACCOUNT,
                    amount: ResourceAmountV1 {
                        currency: CASH,
                        count: 123,
                    },
                    channel: SettledCashflowChannelV1::Income,
                },
            }],
            admission: FinancialAdmissionV1::ModelProposal,
            retention: FinancialRetentionV1::Audit,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: CASH,
                fx_to_reporting: vec![None; 5],
                instrument_marks: Vec::new(),
                collateral_haircuts: vec![1.0; 5],
                locked_collateral_eligible: vec![false; 5],
                profile_revision: 1,
            },
        },
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 2048,
            max_events_per_timestamp: 256,
            max_microstep: 128,
        },
    )
    .unwrap()
}

pub(super) fn orders(session: &CarrySessionV1) -> &OrderExecutionStateV1 {
    session.order_execution.as_ref().unwrap()
}

pub(super) fn boundary(lane: Lane, stage: Option<u8>) -> (CarrySessionV1, CarryEventV1) {
    let mut session = fixture(lane);
    session.advance_through(9).unwrap();
    let cash = session.account.state().balances[&(ACCOUNT, CASH)];
    assert_eq!((cash.available, cash.reserved), (978, 14));
    assert_eq!(orders(&session).liquidity_queue.orders().unwrap().len(), 1);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .packages
        .get_mut(&PACKAGE)
        .unwrap()
        .fault_stage = stage;
    session.clock.seal_through(TimestampNs(10)).unwrap();
    loop {
        let node = session.clock.pop_next().unwrap().expect("atomic boundary");
        let next = session.economic[&node.id.0].clone();
        if matches!(
            next.action,
            CarryActionV1::Order(OrderActionV1::PackageAtomic { .. })
        ) {
            session.dispatch_times = Some(node.times);
            session.account.complete_external_cause(node.id.0);
            assert_eq!(next.available_at, 10);
            return (session, next);
        }
        session.dispatch_node(&node).unwrap();
    }
}

pub(super) fn execute(
    session: &mut CarrySessionV1,
    at: &CarryEventV1,
    lane: Lane,
) -> FinancialResult<()> {
    session.package_atomic(at, PACKAGE, lane.quote(), 2)
}

#[derive(Debug, PartialEq)]
pub(super) struct Fingerprint {
    pub(super) owners: (u64, u64),
    pub(super) generations: (u64, u64),
    pub(super) ledger: FinancialStateV1,
    pub(super) opening: FinancialStateV1,
    pub(super) history: Vec<FinancialOperationV1>,
    pub(super) applied: BTreeMap<u64, FinancialOperationV1>,
    pub(super) sources: BTreeMap<(u64, u32), u64>,
    pub(super) postings: Vec<NativePostingV1>,
    pub(super) position_postings: Vec<PositionPostingV1>,
    pub(super) flows: Vec<CapitalFlowV1>,
    pub(super) discrepancies: Vec<FinancialDiscrepancyV1>,
    pub(super) watermark: (Option<u64>, Option<i64>, u64),
    pub(super) view: OrderExecutionOutputV1,
    pub(super) histories: Vec<(
        OrderHandle,
        SingleOrderV1,
        Option<OrderQuoteBudgetV1>,
        u64,
        i64,
        u64,
    )>,
    pub(super) aliases: Vec<(OrderHandle, Vec<i64>)>,
    pub(super) alias_count: usize,
    pub(super) active: Vec<OrderHandle>,
    pub(super) live: Vec<OrderHandle>,
    pub(super) cursors: (u64, u64, u64, u64),
    pub(super) effects: Vec<(u64, FinancialEffectsV1, u64, u64, bool)>,
    pub(super) account_effects: Vec<(u64, FinancialEffectsV1, u64, bool)>,
    pub(super) report_index: BTreeMap<u64, Vec<u64>>,
    pub(super) receipt_ids: (Vec<u64>, Vec<u64>),
    pub(super) received: ReceivedProjectionV1,
    pub(super) received_opening: FinancialStateV1,
    pub(super) execution_operations: BTreeMap<(u64, u64), Option<(u64, u64)>>,
    pub(super) book: Option<LiquidityStateV1>,
    pub(super) received_book: Option<LiquidityStateV1>,
    pub(super) queue: QueueStateV1,
    pub(super) arrivals: (BTreeSet<u64>, BTreeMap<u64, i64>),
    pub(super) prints: BTreeMap<u64, QualifiedQueueTradeV1>,
    pub(super) opportunities: Vec<((u32, i8), OrderOpportunityV1, i64, i64)>,
    pub(super) fee_volume: Vec<(AccountId, CurrencyId, i64, u64)>,
    pub(super) quotes: BTreeMap<u64, PackageQuoteStateV1>,
    pub(super) timers: BTreeSet<(u64, i64)>,
    pub(super) preview: bool,
    pub(super) carry: CarryStateV1,
    pub(super) frame: FinancialValuationFrameV1,
    pub(super) report: CarryReportV1,
    pub(super) frontier: Option<i64>,
    pub(super) dispatch_times: Option<EventTimesV1>,
    pub(super) pending_financial: BTreeMap<u64, FinancialOperationV1>,
    pub(super) retries: BTreeSet<u64>,
}

pub(super) fn fingerprint(session: &CarrySessionV1) -> Fingerprint {
    let account = &session.account;
    let state = orders(session);
    let mut view = state
        .output(account, FinancialRetentionV1::Audit, 10)
        .unwrap();
    view.packages.clear(); // Exact package rejection metadata is checked separately.
    Fingerprint {
        owners: (account.owner, state.owner),
        generations: (account.generation, state.generation),
        ledger: account.state().clone(),
        opening: account.opening.clone(),
        history: account.history.clone(),
        applied: account.applied.clone(),
        sources: account.source_applied.clone(),
        postings: account.postings().to_vec(),
        position_postings: account.position_postings().to_vec(),
        flows: account.flows().to_vec(),
        discrepancies: account.discrepancies().to_vec(),
        watermark: (
            account.last_committed,
            account.last_available_at,
            account.posting_count,
        ),
        view,
        histories: state
            .orders
            .iter()
            .map(|(handle, row)| {
                (
                    handle,
                    row.lifecycle.clone(),
                    row.quote_budget,
                    row.sequence,
                    row.reserve_price_ticks,
                    row.last_command_id,
                )
            })
            .collect(),
        aliases: state
            .orders
            .iter()
            .map(|(handle, _)| (handle, state.aliases.aliases_for(handle)))
            .collect(),
        alias_count: state.aliases.len(),
        active: state.indexes.active_priority_handles(),
        live: state.indexes.live_priority_handles(),
        cursors: (
            state.next_priority,
            state.next_report,
            state.next_operation,
            state.next_account_report,
        ),
        effects: state
            .reports
            .iter()
            .map(|(&id, row)| {
                (
                    id,
                    row.effects.clone(),
                    row.cause,
                    row.feedback_event_id,
                    row.delivered,
                )
            })
            .collect(),
        account_effects: state
            .account_reports
            .iter()
            .map(|(&id, row)| {
                (
                    id,
                    row.effects.clone(),
                    row.feedback_event_id,
                    row.delivered,
                )
            })
            .collect(),
        report_index: state.report_ids_by_order.clone(),
        receipt_ids: (
            state.received_report_ids.clone(),
            state.received_account_report_ids.clone(),
        ),
        received: state.received.clone(),
        received_opening: state.received_opening.clone(),
        execution_operations: state.execution_operations.clone(),
        book: state.liquidity.clone(),
        received_book: state.received_liquidity.clone(),
        queue: state.liquidity_queue.clone(),
        arrivals: (
            state.liquidity_arrivals.clone(),
            state.liquidity_arrived_at.clone(),
        ),
        prints: state.liquidity_prints.clone(),
        opportunities: state
            .current_liquidity
            .iter()
            .map(|(&key, row)| {
                (
                    key,
                    row.opportunity.clone(),
                    row.available_at,
                    row.remaining_lots,
                )
            })
            .collect(),
        fee_volume: state
            .fee_rules
            .iter()
            .map(|(&(a, c), (_, volume))| (a, c, volume.count(), volume.next_execution_ordinal()))
            .collect(),
        quotes: state.package_quotes.clone(),
        timers: state.package_timers.clone(),
        preview: state.package_atomic_preview,
        carry: session.state.clone(),
        frame: session.frame.clone(),
        report: session.report.clone(),
        frontier: session.frontier,
        dispatch_times: session.dispatch_times,
        pending_financial: session.financial.clone(),
        retries: session.liquidity_retries.clone(),
    }
}

pub(super) fn assert_checkpoint_copy(original: &CarrySessionV1, copy: &CarrySessionV1) {
    assert_ne!(original.account.owner, copy.account.owner);
    assert_eq!(orders(copy).owner, copy.account.owner);
    assert_eq!(orders(copy).generation, orders(original).generation + 1);
    let before = fingerprint(original);
    let mut after = fingerprint(copy);
    after.owners = before.owners;
    after.generations.1 = before.generations.1;
    assert_eq!(after, before);
    assert_eq!(copy.clock, original.clock);
    assert_eq!(copy.economic, original.economic);
    assert_eq!(orders(copy).packages, orders(original).packages);
    assert_eq!(orders(copy).next_event, orders(original).next_event);
}

pub(super) fn assert_golden(session: &CarrySessionV1, lane: Lane) {
    let balance = |currency| {
        session
            .account
            .state()
            .balances
            .get(&(ACCOUNT, CurrencyId(currency)))
            .copied()
            .unwrap_or_default()
    };
    // Independent buy: 7+1 fee. Three atomic legs: 40-48+6 principal,
    // plus 4+6+2 fees. The independent resting reserve remains exactly 14.
    assert_eq!(balance(0).fields(), [968, 14, 0, 0, 0, 0, 0]);
    for (currency, available) in [(1, 4), (2, 14), (3, 2), (4, 1)] {
        assert_eq!(balance(currency).fields(), [available, 0, 0, 0, 0, 0, 0]);
    }
    assert_eq!(session.account.state().reservations.len(), 1);
    let state = orders(session);
    assert!(!state.package_atomic_preview);
    assert_eq!(state.packages[&PACKAGE].matched_units, 2);
    assert_eq!(state.packages[&PACKAGE].known_matched_units, 2);
    for (id, lots) in [(1000, 4), (2000, 6), (3000, 2), (9000, 1)] {
        let (_, row) = session.order_snapshot(id).unwrap();
        assert_eq!(row.actual_fill_lots, lots);
        assert!(!row.lifecycle.lifecycle().is_working());
        assert!(row.reservation_id.is_none());
    }
    let (_, resting) = session.order_snapshot(9100).unwrap();
    assert!(resting.lifecycle.lifecycle().is_working());
    assert!(resting.reservation_id.is_some());
    assert_eq!(state.liquidity_queue.orders().unwrap().len(), 1);
    let volume = &state.fee_rules[&(ACCOUNT, CASH)].1;
    assert_eq!((volume.count(), volume.next_execution_ordinal()), (101, 5));
    let levels = state.liquidity.as_ref().unwrap().snapshots_at(10);
    for (symbol, side, price, filled) in
        [(0, -1, 10, 4), (1, 1, 8, 6), (2, -1, 3, 2), (3, -1, 7, 1)]
    {
        let level = levels
            .iter()
            .find(|row| row.symbol == symbol && row.side == side && row.price_ticks == price)
            .unwrap();
        let consumed = if symbol == 3 || matches!(lane, Lane::Book) {
            filled
        } else {
            0
        };
        assert_eq!(level.consumed_lots, consumed);
        assert_eq!(level.available_lots, 50 - consumed);
    }
    if let Lane::Quote = lane {
        assert_eq!(state.package_quotes[&QUOTE].remaining_units, 0);
    }
    assert!(!session.account.applied.contains_key(&FUTURE));
}
