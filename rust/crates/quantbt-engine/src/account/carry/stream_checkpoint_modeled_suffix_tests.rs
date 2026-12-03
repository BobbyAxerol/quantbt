//! A valid native envelope cannot authorize a changed committed suffix touch.

use super::{BorrowedPacket, CALLER_SCHEMA, HEADER, OWNER_SCHEMA, Packet, caller, codec, restore};
use crate::{
    account::{
        carry::{
            CarryActionV1, CarrySessionV1, FinancialInputStreamV2, OrderFeedbackDeliveryV1,
            stream::tests::{bundle, event, request},
        },
        native_currency::{FinancialAdmissionV1, FinancialErrorV1, NativeBalanceV1},
    },
    orders::{
        execution_v1::*,
        lifecycle_v1::ReportModeV1,
        liquidity_v1::{
            LiquidityBookEventV1, LiquidityEventKindV1, LiquidityFidelityV1, LiquiditySpecV1,
        },
    },
    session::ModeledPathV1,
};
use quantbt_domain::ids::{AccountId, CurrencyId};
use std::sync::Arc;

const ACCOUNT: AccountId = AccountId(0);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);
const OPEN: i64 = 120_000_000_000;
const ARRIVAL: i64 = OPEN + 10_000_000_000;
const CLOSE: i64 = OPEN + 60_000_000_000;
const RECEIPT: i64 = CLOSE + 20;
const CUTOFF: i64 = RECEIPT - 1;
const SOURCE: u64 = 4;

fn root() -> (CarrySessionV1, FinancialInputStreamV2) {
    let mut request = request(vec![], CUTOFF);
    request.admission = FinancialAdmissionV1::ModelProposal;
    let plan = Arc::make_mut(&mut request.plan);
    plan.currencies[0].principal_limit = 0;
    let currency = plan.currencies[0].clone();
    let quantum = currency.quantum;
    plan.currencies.push(currency);
    plan.instruments.clear();
    request.opening.balances.insert(
        (ACCOUNT, BASE),
        NativeBalanceV1 {
            available: 1,
            ..Default::default()
        },
    );
    request.valuation.instrument_marks.clear();
    let reporting_price = request.valuation.fx_to_reporting[0].as_mut().unwrap();
    reporting_price.maximum_age_ns = RECEIPT;
    let mut base_value = *reporting_price;
    base_value.value = 100.0;
    request.valuation.fx_to_reporting.push(Some(base_value));
    request.valuation.collateral_haircuts.push(1.0);
    request.valuation.locked_collateral_eligible.push(false);

    let at = |id, clock, action| event(id, clock, CarryActionV1::Order(action));
    let configure = at(
        1,
        0,
        OrderActionV1::Configure {
            profile: OrderExecutionProfileV1 {
                revision: 1,
                report_mode: ReportModeV1::Incremental,
                maximum_orders: 16,
                maximum_reports_per_order: 32,
                maximum_commands_per_callback: 8,
                submit_latency_ns: 1,
                cancel_latency_ns: 0,
                amend_latency_ns: 0,
                feedback_latency_ns: 1,
            },
            instruments: vec![OrderInstrumentBindingV1 {
                symbol: 0,
                definition_revision: 1,
                kind: OrderInstrumentKindV1::Spot {
                    base: BASE,
                    quote: QUOTE,
                },
                price_quantum: quantum,
                quantity_quantum: quantum,
                minimum_lots: 1,
                maximum_lots: 100,
                minimum_quote_notional_count: 0,
                lower_price_ticks: None,
                upper_price_ticks: None,
                maker_fees: vec![],
                taker_fees: vec![],
            }],
            risk: None,
        },
    );
    let model = at(
        2,
        1,
        OrderActionV1::ConfigureLiquidity(LiquiditySpecV1 {
            revision: 1,
            model_id: 1,
            fidelity: LiquidityFidelityV1::ModeledBarPathSuffixV1 {
                execution_open_at: OPEN,
                execution_end_at: CLOSE,
            },
            maximum_levels: 16,
            maximum_age_ns: RECEIPT,
            participation_ppm: Some(1_000_000),
        }),
    );
    let submit = at(
        3,
        ARRIVAL - 1,
        OrderActionV1::Submit(OrderCommandV1 {
            command_id: 30,
            kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id: 30,
                task_id: 30,
                revision_id: 1,
                account: ACCOUNT,
                symbol: 0,
                side: -1,
                style: OrderStyleV1::Limit { price_ticks: 108 },
                tif: OrderTimeInForceV1::Gtc,
                demand: OrderDemandV1::Lots(1),
                reduce_only: false,
                post_only: false,
            }),
        }),
    );
    let mut bar = at(
        SOURCE,
        CLOSE,
        OrderActionV1::Liquidity(LiquidityBookEventV1 {
            symbol: 0,
            epoch: 1,
            sequence: 1,
            previous_sequence: None,
            kind: LiquidityEventKindV1::ModeledBarPathV1 {
                path: ModeledPathV1::OHLC,
                open_ticks: 100,
                high_ticks: 110,
                low_ticks: 90,
                close_ticks: 100,
                volume_lots: 1,
                open_at: OPEN,
            },
            levels: vec![],
        }),
    );
    bar.received_at = RECEIPT;
    let mut session = CarrySessionV1::new(request, bundle(vec![configure, model, submit, bar]))
        .expect("valid modeled cash-spot input");
    session.enable_order_callbacks().unwrap();
    let stream = session.begin_financial_input_stream_v2().unwrap();
    (session, stream)
}

#[test]
fn rehashed_committed_modeled_suffix_touch_refuses_durable_restore() {
    let (mut source, stream) = root();
    assert!(
        source
            .advance_to_order_decision_with_feedback(CUTOFF, OrderFeedbackDeliveryV1::Sequential)
            .unwrap()
            .is_none()
    );
    assert_eq!(source.account.original_nonzero_fill_count(), Some(1));
    let fills = source.modeled_bar_path_fills_v1().unwrap().unwrap();
    let [fill] = fills.as_slice() else {
        panic!("expected exactly one committed modeled suffix fill");
    };
    assert_eq!(
        (
            fill.source_event_id,
            fill.bar_close_at,
            fill.segment,
            fill.distance_ticks,
            fill.price_ticks,
            fill.modeled_arrival_at,
        ),
        (SOURCE, CLOSE, 0, 8, 108, Some(ARRIVAL))
    );
    let bytes = source
        .durable_financial_stream_checkpoint_v2(&stream, OWNER_SCHEMA, b"", caller(vec![9]))
        .unwrap();

    let (mut control, root_stream) = root();
    let (restored_caller, _) = restore(&mut control, &root_stream, &bytes);
    assert_eq!(restored_caller.bytes(), &[9]);
    assert_eq!(control.modeled_bar_path_fills_v1().unwrap(), Some(fills));
    assert_eq!(
        control
            .inherited_continuation_work_v1()
            .unwrap()
            .nonzero_fills,
        Some(1)
    );
    assert_eq!(
        control
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(0)
    );

    let mut packet: Packet = codec::decode(&bytes[HEADER..bytes.len() - 32]).unwrap();
    let mut committed_distances =
        packet
            .session
            .economic
            .values_mut()
            .filter_map(|row| match &mut row.action {
                CarryActionV1::Order(OrderActionV1::ModeledBarPathSuffixStepV1 {
                    step: ModeledBarPathSuffixStepV1::Touch { distance_ticks, .. },
                    ..
                }) if row.causes == [SOURCE] => Some(distance_ticks),
                _ => None,
            });
    let distance = committed_distances
        .next()
        .expect("retained committed touch");
    assert!(committed_distances.next().is_none());
    assert_eq!(*distance, 8);
    *distance = 9;

    let expected = FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_SUFFIX_SOURCE");
    assert_eq!(
        packet.session.modeled_bar_path_fills_v1(),
        Err(expected.clone())
    );
    let body = codec::encode(&BorrowedPacket {
        session: &packet.session,
        stream: &packet.stream,
        owner_schema: &packet.owner_schema,
        owner_metadata: &packet.owner_metadata,
        caller: &packet.caller,
    })
    .unwrap();
    let mut rehashed = bytes[..HEADER].to_vec();
    rehashed[8..16].copy_from_slice(&(body.len() as u64).to_le_bytes());
    rehashed.extend_from_slice(&body);
    let inner_sha = codec::digest(&rehashed);
    rehashed.extend_from_slice(&inner_sha);
    let (target, root_stream) = root();
    let before = codec::encode(&target).unwrap();
    let refusal = target.decode_financial_stream_checkpoint_v2(
        &root_stream,
        &rehashed,
        codec::digest(&rehashed),
        OWNER_SCHEMA,
        CALLER_SCHEMA,
    );
    assert_eq!(refusal.err(), Some(expected));
    assert_eq!(codec::encode(&target).unwrap(), before);
}
