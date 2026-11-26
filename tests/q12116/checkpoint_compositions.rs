//! RC10 in-process compositions. Compile externally with the current Cargo
//! rlibs and QUANTBT_CHECKPOINT_ROOT; no wheel or native input-manifest change.

#[path = "../../rust/crates/quantbt-engine/tests/q121_carry_lifecycle.rs"]
mod carry_lifecycle;
#[path = "../../rust/crates/quantbt-engine/tests/q121_product_lifecycle.rs"]
mod product_lifecycle;

mod full_session {
    include!(concat!(
        env!("QUANTBT_CHECKPOINT_ROOT"),
        "/rust/crates/quantbt-engine/tests/q121_session_safety.rs"
    ));

    const REPORT_SCHEMA: &str = "certified.rc10.pending_report.v1";
    const REPORT_MAGIC: &[u8; 8] = b"RC10RPT1";
    const ROW_LIMIT: usize = 256;

    // Stable row identity is (bar, kind, index), independent of flush chunks.
    // Kinds: money, counters, positions, fills, events, active orders.
    #[derive(Clone, Debug, Eq, PartialEq)]
    struct ReportRow {
        bar: u32,
        kind: u8,
        index: u32,
        words: Vec<u64>,
    }

    fn normalized(bar: usize, out: &FullStepResult) -> Vec<ReportRow> {
        let mut rows = vec![
            ReportRow {
                bar: bar as u32,
                kind: 0,
                index: 0,
                words: [
                    out.equity,
                    out.fee,
                    out.turnover,
                    out.funding,
                    out.initial_margin,
                    out.maintenance_margin,
                ]
                .map(f64::to_bits)
                .to_vec(),
            },
            ReportRow {
                bar: bar as u32,
                kind: 1,
                index: 0,
                words: vec![
                    u64::from(out.liquidated),
                    out.liquidation_bar as u64,
                    out.liquidation_reason as u64,
                    out.rejected_count as u64,
                    out.canceled_count as u64,
                    out.canceled_event_count as u64,
                    out.fill_count as u64,
                    out.event_count as u64,
                    out.replace_count as u64,
                ],
            },
        ];
        for (index, value) in out.positions.iter().enumerate() {
            rows.push(ReportRow {
                bar: bar as u32,
                kind: 2,
                index: index as u32,
                words: vec![value.to_bits()],
            });
        }
        for (kind, source) in [(3, &out.fills), (5, &out.active_orders)] {
            for (index, values) in source.iter().enumerate() {
                rows.push(ReportRow {
                    bar: bar as u32,
                    kind,
                    index: index as u32,
                    words: values.iter().map(|v| v.to_bits()).collect(),
                });
            }
        }
        for (index, values) in out.events.iter().enumerate() {
            rows.push(ReportRow {
                bar: bar as u32,
                kind: 4,
                index: index as u32,
                words: values.iter().map(|v| *v as u64).collect(),
            });
        }
        rows.sort_by_key(|r| (r.bar, r.kind, r.index));
        rows
    }

    #[derive(Clone, Debug, Default, Eq, PartialEq)]
    struct CallerReport {
        cursor: u64,
        pending: Vec<ReportRow>,
    }

    type Publication = Vec<(u64, ReportRow)>;

    impl CallerReport {
        fn stage(&mut self, bar: usize, result: &FullStepResult) {
            self.pending.extend(normalized(bar, result));
        }

        fn flush(&mut self, maximum_rows: usize, publication: &mut Publication) {
            let count = maximum_rows.min(self.pending.len());
            for row in self.pending.drain(..count) {
                publication.push((self.cursor, row));
                self.cursor += 1;
            }
        }

        // Certified fixture codec only: fixed LE integers and IEEE bit patterns.
        // The external published prefix is retained by the caller, not replayed.
        fn encode(&self) -> CallerStateV1 {
            assert!(self.cursor as usize + self.pending.len() <= ROW_LIMIT);
            let mut bytes = REPORT_MAGIC.to_vec();
            bytes.extend_from_slice(&self.cursor.to_le_bytes());
            bytes.extend_from_slice(&(self.pending.len() as u32).to_le_bytes());
            for row in &self.pending {
                bytes.extend_from_slice(&row.bar.to_le_bytes());
                bytes.push(row.kind);
                bytes.extend_from_slice(&row.index.to_le_bytes());
                bytes.extend_from_slice(&(row.words.len() as u32).to_le_bytes());
                for word in &row.words {
                    bytes.extend_from_slice(&word.to_le_bytes());
                }
            }
            CallerStateV1::new(REPORT_SCHEMA.into(), bytes).unwrap()
        }

        fn decode(caller: &CallerStateV1) -> Result<Self, &'static str> {
            fn take<const N: usize>(bytes: &mut &[u8]) -> Result<[u8; N], &'static str> {
                let value = bytes.get(..N).ok_or("truncated report codec")?;
                let value = value.try_into().map_err(|_| "report word width")?;
                *bytes = &bytes[N..];
                Ok(value)
            }
            if caller.schema() != REPORT_SCHEMA {
                return Err("report codec schema");
            }
            let mut bytes = caller.bytes();
            if &take::<8>(&mut bytes)? != REPORT_MAGIC {
                return Err("report codec magic");
            }
            let cursor = u64::from_le_bytes(take(&mut bytes)?);
            let count = u32::from_le_bytes(take(&mut bytes)?) as usize;
            if cursor > ROW_LIMIT as u64 || count > ROW_LIMIT - cursor as usize {
                return Err("report codec row bound");
            }
            let mut pending = Vec::with_capacity(count);
            for _ in 0..count {
                let bar = u32::from_le_bytes(take(&mut bytes)?);
                let kind = take::<1>(&mut bytes)?[0];
                let index = u32::from_le_bytes(take(&mut bytes)?);
                let width = u32::from_le_bytes(take(&mut bytes)?) as usize;
                if bar >= 5 || kind > 5 || width > 64 || index >= ROW_LIMIT as u32 {
                    return Err("report codec fixture bounds");
                }
                let mut words = Vec::with_capacity(width);
                for _ in 0..width {
                    words.push(u64::from_le_bytes(take(&mut bytes)?));
                }
                pending.push(ReportRow { bar, kind, index, words });
            }
            if !bytes.is_empty()
                || pending.windows(2).any(|pair| {
                    (pair[0].bar, pair[0].kind, pair[0].index)
                        >= (pair[1].bar, pair[1].kind, pair[1].index)
                })
            {
                return Err("report codec order/trailing bytes");
            }
            Ok(Self { cursor, pending })
        }
    }

    fn log_rows(label: &str, rows: &[ReportRow]) {
        for row in rows {
            if matches!(row.kind, 0 | 2 | 3 | 5) {
                let values: Vec<_> = row.words.iter().map(|v| f64::from_bits(*v)).collect();
                eprintln!("RC10 report {label} key={:?} values={values:?}",
                    (row.bar, row.kind, row.index));
            } else {
                let values: Vec<_> = row.words.iter().map(|v| *v as i64).collect();
                eprintln!("RC10 report {label} key={:?} counts={values:?}",
                    (row.bar, row.kind, row.index));
            }
        }
    }

    fn assert_publication(publication: &Publication, expected: &[ReportRow]) {
        let keys: std::collections::BTreeSet<_> = publication.iter()
            .map(|(_, row)| (row.bar, row.kind, row.index)).collect();
        assert_eq!(keys.len(), publication.len(), "duplicate normalized output row");
        assert_eq!(publication.len(), expected.len());
        for (index, ((cursor, row), expected)) in publication.iter().zip(expected).enumerate() {
            assert_eq!(*cursor, index as u64, "publication cursor gap/replay");
            assert_eq!(row, expected);
        }
    }

    #[test]
    fn rc10_report_flush_checkpoint_is_exactly_once() {
        let tape = market();
        let mut one_shot = session(tape.clone());
        let mut golden = Vec::new();
        let mut original_money = Vec::new();
        for bar in 0..5 {
            let out = run(&mut one_shot, bar, bar == 1);
            original_money.push((out.equity, out.fee, out.funding, out.positions.clone()));
            golden.extend(normalized(bar, &out));
        }
        eprintln!("RC10 report one_shot money={original_money:?}");
        log_rows("one_shot", &golden);

        let mut original = session(tape.clone());
        let mut caller = CallerReport::default();
        let mut published = Publication::new();
        caller.stage(0, &run(&mut original, 0, false));
        caller.flush(1, &mut published);
        caller.stage(1, &run(&mut original, 1, true));
        let prefix = caller.clone();
        let financial_prefix = (original.equity, original.positions.clone(), original.next_bar());
        let encoded = caller.encode();
        eprintln!("RC10 report cut=bar1 status={:?} money={financial_prefix:?} cursor={} pending={} codec_bytes={}",
            original.runtime_status(), caller.cursor, caller.pending.len(), encoded.bytes().len());
        log_rows("original_pending", &caller.pending);

        // Ready committed bar, caller-owned pending rows, NO active native sink.
        // Existing included tests retain staged/poisoned rejection; no callback
        // financial resume, arbitrary ML codec, or portable persistence is claimed.
        let snapshot = original.checkpoint_session(encoded.clone()).unwrap();
        let mut fork = session(tape);
        let restored = fork.restore_session(&snapshot, REPORT_SCHEMA).unwrap();
        let mut fork_caller = CallerReport::decode(&restored).unwrap();
        let mut fork_publication = published.clone();
        eprintln!("RC10 report fork money={:?} cursor={} pending={}",
            (fork.equity, &fork.positions, fork.next_bar()), fork_caller.cursor, fork_caller.pending.len());
        log_rows("fork_pending", &fork_caller.pending);
        assert!(original.runtime_status().ready);
        assert_eq!(original.runtime_status().committed_bar, Some(1));
        assert_eq!(original.runtime_status().tentative_bar, None);
        assert!(!prefix.pending.is_empty());
        assert_eq!(prefix.cursor, 1);
        assert_eq!(restored, encoded);
        assert_eq!(fork_caller, prefix);
        assert_eq!(fork_caller.encode(), encoded);
        assert!(snapshot.durable_bytes().unwrap().starts_with(b"QBTSC001"));
        let truncated = CallerStateV1::new(REPORT_SCHEMA.into(), encoded.bytes()[..19].to_vec()).unwrap();
        assert!(CallerReport::decode(&truncated).is_err());
        let mut trailing = encoded.bytes().to_vec();
        trailing.push(0);
        assert!(CallerReport::decode(&CallerStateV1::new(REPORT_SCHEMA.into(), trailing).unwrap()).is_err());

        let mut fork_suffix = Vec::new();
        let mut fork_money = Vec::new();
        for (bar, chunk) in [(2, 1), (3, 3), (4, 2)] {
            let out = run(&mut fork, bar, false);
            fork_money.push((out.equity, out.fee, out.funding, out.positions.clone()));
            fork_suffix.extend(normalized(bar, &out));
            fork_caller.stage(bar, &out);
            fork_caller.flush(chunk, &mut fork_publication);
        }
        fork_caller.flush(ROW_LIMIT, &mut fork_publication);
        eprintln!("RC10 report fork_suffix money={fork_money:?} cursor={} rows={}",
            fork_caller.cursor, fork_publication.len());
        log_rows("fork_suffix", &fork_suffix);
        eprintln!("RC10 report parent_after_fork money={:?} cursor={} pending={}",
            (original.equity, &original.positions, original.next_bar()), caller.cursor, caller.pending.len());
        assert_eq!((original.equity, original.positions.clone(), original.next_bar()), financial_prefix);
        assert_eq!(caller, prefix);

        let mut original_suffix = Vec::new();
        for (bar, chunk) in [(2, 4), (3, 1), (4, 5)] {
            let out = run(&mut original, bar, false);
            original_suffix.extend(normalized(bar, &out));
            caller.stage(bar, &out);
            caller.flush(chunk, &mut published);
        }
        caller.flush(ROW_LIMIT, &mut published);
        eprintln!("RC10 report original_suffix equity={} positions={:?} cursor={} rows={}",
            original.equity, original.positions, caller.cursor, published.len());
        log_rows("original_suffix", &original_suffix);

        // Independent golden from the unchanged safety tape: 2*100*.0004=.08;
        // bar2 funding is 2*100*.001=.2, with no mark PnL or closing trade.
        assert_eq!(original_money[0], (20_000.0, 0.0, 0.0, vec![0.0]));
        assert!((original_money[1].1 - 0.08).abs() < 1e-12);
        assert!((original_money[1].0 - 19_999.92).abs() < 1e-9);
        assert!((original_money[2].2 - 0.2).abs() < 1e-12);
        assert!((one_shot.equity - 19_999.72).abs() < 1e-9);
        assert!((original.equity - 19_999.72).abs() < 1e-9);
        assert!((fork.equity - 19_999.72).abs() < 1e-9);
        assert_eq!(one_shot.positions, vec![2.0]);
        assert_eq!(fork_money, original_money[2..]);
        assert_eq!(fork_suffix, original_suffix);
        assert_publication(&published, &golden);
        assert_publication(&fork_publication, &golden);
        assert_eq!(published, fork_publication);
        assert_eq!(caller.cursor, golden.len() as u64);
        assert_eq!(fork_caller.cursor, caller.cursor);
        assert!(caller.pending.is_empty() && fork_caller.pending.is_empty());
        assert_eq!(original.positions, one_shot.positions);
        assert_eq!(fork.positions, one_shot.positions);
        assert_eq!(original.runtime_status().committed_bar, Some(4));
        assert_eq!(fork.runtime_status().committed_bar, Some(4));
    }
}

mod packages {
    use quantbt_domain::{
        ids::{AccountId, CurrencyId, InstrumentId},
        quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode},
    };
    use quantbt_engine::{
        account::{carry::*, native_currency::*, products::risk::*, risk::*},
        orders::{
            algorithms_v1::AlgorithmLocusV1,
            execution_v1::{package_output::PackageExecutionOutputV1, *},
            lifecycle_v1::{PendingActionV1, ReportModeV1},
            packages_v1::*,
            received_v1::ReceivedProjectionV1,
        },
    };
    use std::{collections::BTreeMap, sync::Arc};

    const A: AccountId = AccountId(0);
    const QUOTE: CurrencyId = CurrencyId(0);
    const BASE: CurrencyId = CurrencyId(1);
    const THIRD: CurrencyId = CurrencyId(2);
    const HEDGE: InstrumentId = InstrumentId(0);

    fn decimal(value: &str) -> ExactDecimalV1 {
        value.parse().unwrap()
    }

    fn quantum(value: &str) -> DecimalQuantumV1 {
        DecimalQuantumV1::new(decimal(value)).unwrap()
    }

    fn price(value: f64) -> FinancialPriceV1 {
        FinancialPriceV1 { value, economic_at: 0, available_at: 0, revision: 1, maximum_age_ns: 1_000 }
    }

    fn frame(at: i64) -> FinancialValuationFrameV1 {
        FinancialValuationFrameV1 {
            as_of: at,
            reporting_currency: QUOTE,
            fx_to_reporting: vec![Some(price(1.0)), Some(price(10.0)), Some(price(1.0))],
            instrument_marks: vec![Some(price(10.0))],
            collateral_haircuts: vec![1.0; 3],
            locked_collateral_eligible: vec![false; 3],
            profile_revision: 1,
        }
    }

    fn risk(at: i64) -> RiskRequestV1 {
        RiskRequestV1 {
            version: RISK_SCHEMA_V1,
            frame: frame(at),
            profiles: vec![RiskProfileV1 {
                account: A,
                profile_id: 1,
                revision: 1,
                effective_at: 0,
                available_at: 0,
                maximum_age_ns: 1_000,
                method: RiskMethodV1::Gross,
                collateral: [QUOTE, BASE, THIRD].into_iter().map(|currency| RiskCollateralScheduleV1 {
                    currency,
                    mode: RiskTierModeV1::Marginal,
                    tiers: vec![RiskCollateralTierV1 { upper_bound: None, factor: 1.0 }],
                    locked_eligible: false,
                }).collect(),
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
            horizons: vec![],
            commitments: vec![],
            planner: None,
            factor_bands: vec![],
        }
    }

    fn command(index: u64, symbol: u32, side: i8) -> OrderCommandV1 {
        let id = 100_000 * (index + 1);
        OrderCommandV1 {
            command_id: id,
            kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id: id,
                task_id: index + 1,
                revision_id: 1,
                account: A,
                symbol,
                side,
                style: OrderStyleV1::Limit { price_ticks: 10 },
                tif: OrderTimeInForceV1::Gtc,
                demand: OrderDemandV1::Lots(100_000),
                reduce_only: false,
                post_only: false,
            }),
        }
    }

    fn event(id: u64, source: u64, at: i64, action: OrderActionV1) -> CarryEventV1 {
        CarryEventV1 {
            event_id: id,
            source_id: source,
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

    fn fixture() -> CarrySessionV1 {
        // Literal translation of audited hedge_request, not a supplied-fill
        // simulator: real public orders consume shared opportunities and risk.
        let bindings = [
            (0, OrderInstrumentKindV1::Spot { base: BASE, quote: QUOTE }, 10_000_000),
            (1, OrderInstrumentKindV1::Position { instrument: HEDGE }, 1_000_000),
        ].into_iter().map(|(symbol, kind, maximum_lots)| OrderInstrumentBindingV1 {
            symbol,
            definition_revision: 1,
            kind,
            price_quantum: quantum("1"),
            quantity_quantum: quantum("0.0001"),
            minimum_lots: 1,
            maximum_lots,
            minimum_quote_notional_count: 0,
            lower_price_ticks: Some(1),
            upper_price_ticks: Some(1_000),
            maker_fees: vec![],
            taker_fees: vec![],
        }).collect();
        let spec = PackageSpecV1 {
            package_id: 1,
            profile_revision: 1,
            account: A,
            starts_at: 2,
            deadline_at: 90,
            policy: PackagePolicyV1::HedgeAfterPrimary,
            nodes: [(1, command(0, 0, 1)), (2, command(1, 1, -1))].into_iter()
                .map(|(node_id, command)| PackageLegV1 {
                    node_id, after: vec![], not_before: 0, resource: None, recovery: false,
                    action: PackageLegActionV1::Trade(command),
                }).collect(),
            locus: AlgorithmLocusV1::Client,
            maximum_steps: 256,
            maximum_attempts: 8,
            retry_delay_ns: 1,
            recovery_policy: PackageRecoveryV1::Abandon,
            hedge: Some(PackageHedgeV1 {
                node_id: 2,
                factor: ProductFactorV1 {
                    factor_id: 1,
                    unit: PRODUCT_FACTOR_UNIT_PRICE_V1,
                    available_at: 0,
                    economic_at: 0,
                    maximum_age_ns: 1_000,
                    smooth: true,
                    fx_d1: vec![Some(0.0), Some(1.0), Some(0.0)],
                    fx_d2: vec![Some(0.0); 3],
                    mark_d1: vec![Some(1.0)],
                    mark_d2: vec![Some(0.0)],
                },
                risk_currency: QUOTE,
                target: 0.0,
                tolerance: 0.00001,
                exposure_per_lot: 0.0001,
                maximum_lots: 100_000,
            }),
            target_units: 1,
            net_limit_count: None,
            net_currency: None,
            fees_included: false,
            sweep_currency: None,
            risk_recovery: false,
        };
        let mut events = vec![
            event(1, 1, 0, OrderActionV1::Configure {
                profile: OrderExecutionProfileV1 {
                    revision: 1,
                    report_mode: ReportModeV1::Incremental,
                    maximum_orders: 64,
                    maximum_reports_per_order: 64,
                    maximum_commands_per_callback: 64,
                    submit_latency_ns: 0,
                    cancel_latency_ns: 4,
                    amend_latency_ns: 0,
                    feedback_latency_ns: 2,
                },
                instruments: bindings,
                risk: Some(Box::new(risk(0))),
            }),
            event(2, 2, 0, OrderActionV1::ConfigurePackages(vec![spec])),
            event(900, 900, 20, OrderActionV1::Submit(OrderCommandV1 {
                command_id: 900_000,
                kind: OrderCommandKindV1::Cancel { order_id: 200_000 },
            })),
        ];
        for (index, symbol, side, at, lots) in [
            (0, 0, 1, 10, 30_000),
            (1, 1, -1, 16, 20_000),
            (2, 1, -1, 22, 5_000),
            (3, 1, -1, 28, 5_000),
        ] {
            events.push(event(10_000 + index, 100 + index, at,
                OrderActionV1::Opportunity(OrderOpportunityV1 {
                    liquidity_id: index + 1, symbol, side, price_ticks: 10, lots,
                    role: OrderLiquidityRoleV1::Taker, maximum_age_ns: 100,
                })));
        }
        CarrySessionV1::new(
            FinancialReplayRequestV1 {
                version: 1,
                plan: Arc::new(FinancialPlanV1 {
                    accounts: vec![A],
                    currencies: vec![NativeCurrencySpecV1 {
                        quantum: quantum("0.0001"), rounding: RoundingMode::HalfEven, principal_limit: 0,
                    }; 3],
                    instruments: vec![FinancialInstrumentV1 {
                        settlement: QUOTE,
                        quantity_quantum: quantum("0.0001"),
                        multiplier: decimal("1"),
                        product: FinancialProductV1::Linear,
                        price_domain: PriceDomain::Positive,
                    }],
                    maximum_operations: 1_024,
                }),
                opening: FinancialStateV1 {
                    balances: BTreeMap::from([((A, QUOTE), NativeBalanceV1 {
                        available: 1_000_000, ..Default::default()
                    })]),
                    positions: BTreeMap::new(),
                    reservations: BTreeMap::new(),
                    transfer_claims: BTreeMap::new(),
                },
                operations: vec![],
                admission: FinancialAdmissionV1::ModelProposal,
                retention: FinancialRetentionV1::Audit,
                valuation: frame(0),
            },
            CarryBundleV1 {
                version: CARRY_SCHEMA_V1, events, maximum_events: 65_536,
                max_events_per_timestamp: 4_096, max_microstep: 1_024,
            },
        ).unwrap()
    }

    // All externally visible financial journals/state, not just marked equity.
    #[derive(Debug, PartialEq)]
    struct Record {
        account: FinancialStateV1,
        carry: CarryStateV1,
        postings: Vec<NativePostingV1>,
        position_postings: Vec<PositionPostingV1>,
        flows: Vec<CapitalFlowV1>,
        discrepancies: Vec<FinancialDiscrepancyV1>,
        operations: usize,
        posting_count: u64,
        original_fills: Option<u64>,
        valuation: FinancialValuationV1,
        liquidity: Vec<LiquidityPointV1>,
        received: ReceivedProjectionV1,
        received_reports: Vec<ReceivedOrderReportV1>,
        report: CarryReportV1,
    }

    fn record(session: &CarrySessionV1) -> Record {
        let account = session.account();
        let orders = session.order_execution().unwrap();
        Record {
            account: account.state().clone(),
            carry: session.carry_state().clone(),
            postings: account.postings().to_vec(),
            position_postings: account.position_postings().to_vec(),
            flows: account.flows().to_vec(),
            discrepancies: account.discrepancies().to_vec(),
            operations: account.operation_count(),
            posting_count: account.posting_count(),
            original_fills: account.original_nonzero_fill_count(),
            valuation: session.valuation().unwrap(),
            liquidity: session.liquidity_ladder().unwrap(),
            received: orders.received().clone(),
            received_reports: orders.received_reports_snapshot(),
            report: session.finish_report_checked().unwrap(),
        }
    }

    fn output(row: &Record) -> &OrderExecutionOutputV1 {
        row.report.order_execution.as_ref().unwrap()
    }

    fn package(row: &Record) -> &PackageExecutionOutputV1 {
        &output(row).packages[0]
    }

    fn order(row: &Record, id: u64) -> &OrderFinalObservationV1 {
        output(row).orders.iter().find(|o| o.current_request.order_id == id).unwrap()
    }

    fn balance(row: &Record, currency: CurrencyId) -> [i64; 7] {
        row.account.balances.get(&(A, currency)).copied().unwrap_or_default().fields()
    }

    fn known_order(row: &Record, id: u64) -> Option<&ReceivedOrderReportV1> {
        row.received_reports.iter().filter(|r| r.order_id == id && r.known_quantities.is_some())
            .max_by_key(|r| (r.available_at, r.report_id))
    }

    fn log_record(label: &str, at: i64, row: &Record) {
        let out = output(row);
        let p = package(row);
        let orders: Vec<_> = out.orders.iter().map(|o| (
            o.current_request.order_id, o.current_request.demand, o.actual_fill_lots,
            o.quantities, o.pending_action, &o.reserved_resources,
        )).collect();
        let reports: Vec<_> = out.reports.as_ref().unwrap().iter().map(|r| (
            r.report_id, r.order_id, r.kind, r.economic_at, r.received_at,
            r.actual_fill_lots, r.working_count,
        )).collect();
        let received: Vec<_> = row.received_reports.iter().map(|r| (
            r.report_id, r.order_id, r.kind, r.received_at, r.known_quantities,
        )).collect();
        eprintln!("RC10 packages {label} at={at} balances={:?} positions={:?} known_balances={:?} known_positions={:?}",
            row.account.balances, row.account.positions, row.received.balances, row.received.positions);
        eprintln!("RC10 packages {label} orders={orders:?} reports={reports:?} received={received:?}");
        eprintln!("RC10 packages {label} legs={:?} attempts={:?} requested={:?} residual={:?} projected={:?} physical={:?} statistics={:?} adverse={:?} quantity_complete={} pending_events={} rejected={} journal={:?}",
            p.legs, p.state.nodes.iter().map(|(id, n)| (*id, n.attempts)).collect::<Vec<_>>(),
            p.state.nodes.iter().map(|(id, n)| (*id, n.requested_count)).collect::<Vec<_>>(),
            p.state.actual_residual, p.state.projected_residual, p.state.physical_actual_residual,
            p.state.residual_statistics(at).unwrap(), p.adverse, p.quantity_complete,
            row.report.pending_events, row.report.rejected,
            (row.operations, row.posting_count, row.original_fills));
    }

    fn near(actual: f64, expected: f64) {
        assert!((actual - expected).abs() < 1e-12, "expected {expected}, got {actual}");
    }

    fn assert_prefix(row: &Record, at: i64) {
        let p = package(row);
        assert_eq!(balance(row, QUOTE), [0, 700_000, 0, 0, 0, 0, 0]);
        assert_eq!(balance(row, BASE), [30_000, 0, 0, 0, 0, 0, 0]);
        assert_eq!(balance(row, THIRD), [0; 7]);
        assert_eq!(order(row, 100_000).actual_fill_lots, 30_000);
        assert_eq!(order(row, 100_000).quantities.working, 70_000);
        assert_eq!(p.state.nodes[&1].requested_count, 100_000);
        assert!(!p.quantity_complete);
        assert_eq!(row.report.rejected, 0);
        assert_eq!(output(row).rejected_count, 0);
        assert!(row.report.pending_events > 0);
        if at == 10 {
            assert!(row.account.positions.is_empty());
            assert_eq!(row.received.balances.get(&(A, BASE)).copied().unwrap_or([0; 7]), [0; 7]);
            assert_eq!(row.received.balances[&(A, QUOTE)], [0, 1_000_000, 0, 0, 0, 0, 0]);
            assert_eq!(known_order(row, 100_000).unwrap().known_quantities.unwrap().actual_fill_lots, 0);
            assert_eq!(known_order(row, 100_000).unwrap().known_quantities.unwrap().working_count, 100_000);
            assert_eq!(p.state.nodes[&2].attempts, 0);
            assert!(p.state.nodes[&2].orders.is_empty());
            assert!(output(row).reports.as_ref().unwrap().iter().any(|r|
                r.order_id == 100_000 && r.kind == OrderReportKindV1::Filled
                    && (r.economic_at, r.received_at) == (10, 12)));
            near(p.state.physical_actual_residual.unwrap(), 3.0);
            near(p.state.actual_residual.unwrap(), 0.0);
        } else {
            assert_eq!(at, 23);
            assert_eq!(row.account.positions[&(A, HEDGE)].lots, -25_000);
            near(row.account.positions[&(A, HEDGE)].average_entry, 10.0);
            assert_eq!(row.received.positions[&(A, HEDGE)], -20_000);
            assert_eq!(row.received.balances[&(A, BASE)], [30_000, 0, 0, 0, 0, 0, 0]);
            assert_eq!(row.received.balances[&(A, QUOTE)], [0, 700_000, 0, 0, 0, 0, 0]);
            let hedge = order(row, 200_000);
            assert_eq!(hedge.actual_fill_lots, 25_000);
            assert_eq!(hedge.quantities.accepted_total, 30_000);
            assert_eq!(hedge.quantities.working, 5_000);
            assert!(matches!(hedge.pending_action, Some(PendingActionV1::Cancel(_))));
            let known = known_order(row, 200_000).unwrap().known_quantities.unwrap();
            assert_eq!((known.actual_fill_lots, known.working_count), (20_000, 10_000));
            assert_eq!(p.state.nodes[&2].attempts, 1);
            assert_eq!(p.state.nodes[&2].orders, vec![200_000]);
            near(p.state.physical_actual_residual.unwrap(), 0.5);
            near(p.state.actual_residual.unwrap(), 1.0);
            near(p.state.projected_residual.unwrap(), 0.0);
            assert_eq!(p.adverse.status, "AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE");
            assert_eq!((p.adverse.paths, p.adverse.rejected), (4, 0));
            near(p.adverse.minimum.unwrap(), 0.0);
            near(p.adverse.maximum.unwrap(), 7.5);
        }
    }

    fn assert_terminal(session: &CarrySessionV1, row: &Record) {
        let p = package(row);
        assert_eq!(balance(row, QUOTE), [700_000, 0, 0, 0, 0, 0, 0]);
        assert_eq!(balance(row, BASE), [30_000, 0, 0, 0, 0, 0, 0]);
        assert_eq!(balance(row, THIRD), [0; 7]);
        assert!(row.account.reservations.is_empty());
        assert!(row.account.transfer_claims.is_empty());
        assert_eq!(row.account.positions.len(), 1);
        assert_eq!(row.account.positions[&(A, HEDGE)].lots, -30_000);
        near(row.account.positions[&(A, HEDGE)].average_entry, 10.0);
        assert_eq!(row.account.positions[&(A, HEDGE)].realized_native_count, 0);
        assert_eq!(row.received.positions[&(A, HEDGE)], -30_000);
        for (key, value) in &row.account.balances {
            assert_eq!(row.received.balances.get(key).copied().unwrap_or([0; 7]), value.fields().map(i128::from));
        }
        assert_eq!(p.legs.iter().map(|l| (l.node_id, l.fill_lots)).collect::<Vec<_>>(), vec![(1, 30_000), (2, 30_000)]);
        assert_eq!(p.state.nodes[&1].requested_count, 100_000);
        assert_eq!(p.state.nodes[&2].attempts, 2);
        assert_eq!(p.state.nodes[&2].orders, vec![200_000, 200_001]);
        assert_eq!(p.state.nodes[&2].requested_count, 35_000);
        assert!(!p.quantity_complete && !p.lifecycle_complete);
        assert_eq!(p.legs[0].fill_lots * 10, 100_000 * 3); // Original primary is 30%.
        near(p.state.physical_actual_residual.unwrap(), 0.0);
        near(p.state.actual_residual.unwrap(), 0.0);
        let statistics = p.state.residual_statistics(100).unwrap().unwrap();
        // 3*(16-10) + 1*(22-16) + .5*(28-22) = 27 BASE*ns.
        assert!((statistics.absolute_residual_time - 27e-9).abs() < 1e-15);
        assert_eq!(row.original_fills, Some(4));
        assert_eq!(output(row).original_fill_count, 4);
        assert_eq!(output(row).rejected_count, 0);
        assert_eq!(row.report.rejected, 0);
        assert_eq!(row.report.pending_events, 0);
        assert!(row.discrepancies.is_empty());
        let fills: Vec<_> = output(row).reports.as_ref().unwrap().iter()
            .filter(|r| r.kind == OrderReportKindV1::Filled)
            .map(|r| (r.order_id, r.economic_at, r.received_at, r.fill_delta_lots, r.fill_price_ticks))
            .collect();
        assert_eq!(fills, vec![
            (100_000, 10, 12, 30_000, Some(10)),
            (200_000, 16, 18, 20_000, Some(10)),
            (200_000, 22, 24, 5_000, Some(10)),
            (200_001, 28, 30, 5_000, Some(10)),
        ]);
        let cancel = output(row).reports.as_ref().unwrap().iter()
            .find(|r| r.order_id == 200_000 && r.kind == OrderReportKindV1::Canceled).unwrap();
        assert_eq!((cancel.economic_at, cancel.received_at), (24, 26));
        let replacement = output(row).commands.iter().find(|r| r.command.command_id == 200_001).unwrap();
        assert_eq!(replacement.requested_at, 26);
        assert!(output(row).instruments.iter().all(|i| i.upper_price_ticks == Some(1_000)));
        // Finite configured IM remains binding; no risk bypass or price clipping.
        let risk = assess_risk_v1(session.account(), &risk(100), &session.liquidity_ladder().unwrap()).unwrap();
        eprintln!("RC10 packages terminal_risk actual={:?}", risk.actual);
        near(risk.actual.units[0].initial_margin.unwrap(), 3.0);
        near(risk.actual.units[0].maintenance_margin.unwrap(), 1.5);
        near(risk.actual.units[0].initial_shortfall.unwrap(), 0.0);
        near(row.valuation.nav.unwrap(), 100.0);
    }

    fn composition(cut: i64) {
        let mut one_shot = fixture();
        one_shot.advance_through(100).unwrap();
        let expected = record(&one_shot);
        log_record("one_shot", 100, &expected);

        let mut original = fixture();
        original.advance_through(cut).unwrap();
        let prefix = record(&original);
        let mut fork = original.checkpoint().unwrap();
        let fork_prefix = record(&fork);
        log_record("original_prefix", cut, &prefix);
        log_record("fork_prefix", cut, &fork_prefix);
        assert_prefix(&prefix, cut);
        assert_prefix(&fork_prefix, cut);
        assert!(prefix == fork_prefix, "fork changed full prefix records");

        // Cross both cuts without ending the account or forcing settlement.
        for at in [12, 16, 20, 22, 23, 24, 25, 26, 28, 30, 100] {
            if at <= cut { continue; }
            fork.advance_through(at).unwrap();
            if matches!(at, 12 | 24 | 26 | 28) {
                let step = record(&fork);
                log_record("fork_boundary", at, &step);
                let p = package(&step);
                match at {
                    12 => {
                        assert_eq!(p.state.nodes[&2].attempts, 1);
                        assert_eq!(order(&step, 200_000).quantities.working, 30_000);
                    }
                    24 => {
                        assert_eq!(order(&step, 200_000).actual_fill_lots, 25_000);
                        assert_eq!(order(&step, 200_000).quantities.working, 0);
                        assert_eq!(order(&step, 200_000).quantities.terminal_remainder, 5_000);
                        assert_eq!(p.state.nodes[&2].attempts, 1);
                    }
                    26 => {
                        assert_eq!(p.state.nodes[&2].attempts, 2);
                        assert_eq!(order(&step, 200_001).quantities.working, 5_000);
                    }
                    28 => assert_eq!(step.account.positions[&(A, HEDGE)].lots, -30_000),
                    _ => unreachable!(),
                }
            }
        }
        let fork_final = record(&fork);
        let parent_after_fork = record(&original);
        log_record("fork_suffix", 100, &fork_final);
        log_record("parent_after_fork", cut, &parent_after_fork);
        eprintln!("RC10 packages fork_suffix native_postings={:?} position_postings={:?}",
            fork_final.postings, fork_final.position_postings);
        assert!(parent_after_fork == prefix, "fork mutated parent financial/carry/report state");
        original.advance_through(100).unwrap();
        let original_final = record(&original);
        log_record("original_suffix", 100, &original_final);
        assert_terminal(&one_shot, &expected);
        assert_terminal(&fork, &fork_final);
        assert_terminal(&original, &original_final);
        assert!(fork_final == expected, "resumed account/carry/postings/reports differ from one shot");
        assert!(original_final == expected, "segmented parent differs from one shot");
    }

    #[test]
    fn rc10_primary_fill_before_feedback_checkpoint() {
        composition(10);
    }

    #[test]
    fn rc10_pending_cancel_checkpoint() {
        composition(23);
    }
}
