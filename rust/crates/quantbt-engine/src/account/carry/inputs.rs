//! Pure native input preparation shared by initial and incremental admission.
//! No account, cash, matching, funding or clock dispatch is constructed here.
use super::types::*;
use crate::orders::{execution_v1::OrderActionV1, liquidity_v1::LiquidityEventKindV1};
use crate::{account::native_currency::*, session::causal_clock::*};
use quantbt_domain::ids::{InstrumentId, TimestampNs};
use std::collections::{BTreeMap, BTreeSet};

pub(super) struct PreparedCarryInputsV1 {
    pub request: FinancialReplayRequestV1,
    pub clock: CausalClock,
    pub financial: BTreeMap<u64, FinancialOperationV1>,
    pub economic: BTreeMap<u64, CarryEventV1>,
    pub events: Vec<ClockEventV1>,
    pub duplicates: usize,
    pub product_managed: BTreeSet<InstrumentId>,
    pub liquidity_retries: BTreeSet<u64>,
    pub fx_invalidation_enabled: bool,
    pub work_order_contract: bool,
    pub work_bar_controller_contract: bool,
}

pub(super) fn validate_liquidity_clock(event: &CarryEventV1) -> FinancialResult<()> {
    if event.economic_at != event.available_at
        && matches!(
            &event.action,
            CarryActionV1::Order(OrderActionV1::Liquidity(row))
                if matches!(row.kind, LiquidityEventKindV1::Bar { .. }
                    | LiquidityEventKindV1::ModeledBarPathV1 { .. })
        )
    {
        return Err(FinancialErrorV1::InvalidInput(
            "UNSUPPORTED_BAR_CLOSE_AVAILABILITY",
        ));
    }
    Ok(())
}

pub(super) fn prepare_carry_inputs_v1(
    mut request: FinancialReplayRequestV1,
    bundle: CarryBundleV1,
) -> FinancialResult<PreparedCarryInputsV1> {
    super::orders::close_all::validate_ingress(&request, &bundle)?;
    super::orders::validate_maintenance_ingress(&request, &bundle)?;
    super::orders::validate_modeled_path_ingress(&request, &bundle)?;
    super::income::validate_side_funding_ingress(&request, &bundle)?;
    if request.version != 1 || bundle.version != CARRY_SCHEMA_V1 || bundle.maximum_events == 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "carry/request version or capacity",
        ));
    }
    if request.valuation.fx_to_reporting.len() > request.plan.currencies.len()
        || request.valuation.instrument_marks.len() > request.plan.instruments.len()
    {
        return Err(FinancialErrorV1::InvalidInput(
            "carry valuation binding dimensions",
        ));
    }
    request
        .valuation
        .fx_to_reporting
        .resize(request.plan.currencies.len(), None);
    request
        .valuation
        .instrument_marks
        .resize(request.plan.instruments.len(), None);
    let clock = CausalClock::new(ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: bundle.maximum_events,
        max_causes_per_event: 16,
        max_events_per_timestamp: bundle.max_events_per_timestamp,
        max_microstep: bundle.max_microstep,
    })
    .map_err(|_| FinancialErrorV1::InvalidInput("carry clock limits"))?;
    let mut financial = BTreeMap::new();
    let mut economic = BTreeMap::new();
    let mut events = Vec::new();
    let mut duplicates = 0;
    let mut product_managed = std::collections::BTreeSet::new();
    let mut liquidity_identities = BTreeMap::new();
    let mut liquidity_retries = std::collections::BTreeSet::new();
    let fx_invalidation_enabled = bundle
        .events
        .iter()
        .any(|event| matches!(event.action, CarryActionV1::FxInvalidation { .. }));
    let work_order_contract = bundle
        .events
        .iter()
        .any(|event| matches!(&event.action, CarryActionV1::Order(_)));
    let work_bar_controller_contract = bundle.events.iter().any(|event| {
        matches!(
            &event.action,
            CarryActionV1::Order(
                crate::orders::execution_v1::OrderActionV1::ConfigureBarController(_)
                    | crate::orders::execution_v1::OrderActionV1::ConfigureBarControllerV2 { .. }
            )
        )
    });
    for (index, op) in std::mem::take(&mut request.operations)
        .into_iter()
        .enumerate()
    {
        if op.operation_id >= (CARRY_OPERATION_BASE / 16)
            || op.source_event_id >= CARRY_OPERATION_BASE
            || op.available_at != op.economic_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "carry requires local economic fill clock and reserved ID namespace",
            ));
        }
        if let Some(old) = financial.insert(op.operation_id, op.clone()) {
            if old != op {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            duplicates += 1;
            continue;
        }
        events.push(ClockEventV1 {
            id: EventIdV1(op.operation_id),
            source: SourceIdV1(0),
            source_sequence: index as u64,
            actor: ActorV1::Exchange,
            times: EventTimesV1 {
                economic: TimestampNs(op.economic_at),
                available: TimestampNs(op.available_at),
                received: TimestampNs(op.available_at),
            },
            at: ClockInstantV1 {
                ts: TimestampNs(op.available_at),
                microstep: 0,
            },
            phase: ClockPhaseV1::Execution,
            causes: op.causation_id.map(EventIdV1).into_iter().collect(),
        });
    }
    for event in bundle.events {
        validate_liquidity_clock(&event)?;
        if matches!(
            event.action,
            CarryActionV1::Order(
                OrderActionV1::BarLiquidityFeedback { .. }
                    | OrderActionV1::BarLiquidityFeedbackV2 { .. }
                    | OrderActionV1::ModeledBarPathFailedV1 { .. }
                    | OrderActionV1::ModeledBarPathSuffixStepV1 { .. }
                    | OrderActionV1::ModeledBarProtectionAgendaV1 { .. }
                    | OrderActionV1::ModeledBarProtectionVisitV1 { .. }
            )
        ) {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled bar publication witness is owner-generated",
            ));
        }
        if let CarryActionV1::FxInvalidation { asset, .. } = event.action
            && (asset.0 as usize >= request.plan.currencies.len()
                || asset == request.valuation.reporting_currency
                || !event.fees.is_empty())
        {
            return Err(FinancialErrorV1::InvalidInput(
                "FX invalidation currency/fees",
            ));
        }
        if let CarryActionV1::Product(crate::account::products::ProductActionV1::Define(
            ref profile,
        )) = event.action
        {
            if profile.instrument.0 as usize >= request.plan.instruments.len() {
                return Err(FinancialErrorV1::UnknownInstrument);
            }
            product_managed.insert(profile.instrument);
        }
        if financial.contains_key(&event.event_id)
            || event.event_id >= (CARRY_OPERATION_BASE / 16)
            || event.source_id == 0
            || event.available_at < event.economic_at
            || event.received_at < event.available_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "carry identity/time namespace",
            ));
        }
        if let Some(old) = economic.insert(event.event_id, event.clone()) {
            if old != event {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            duplicates += 1;
            continue;
        }
        if let CarryActionV1::Order(crate::orders::execution_v1::OrderActionV1::Opportunity(
            ref opportunity,
        )) = event.action
        {
            let identity = (
                opportunity.clone(),
                event.economic_at,
                event.available_at,
                event.received_at,
            );
            if let Some(old) =
                liquidity_identities.insert(opportunity.liquidity_id, identity.clone())
            {
                if old != identity {
                    return Err(FinancialErrorV1::InvalidInput(
                        "conflicting liquidity source identity",
                    ));
                }
                liquidity_retries.insert(event.event_id);
            }
        }
        let (actor, phase) = match &event.action {
            CarryActionV1::Order(action) => action.actor_phase(),
            _ => (
                ActorV1::Exchange,
                match event.action {
                    CarryActionV1::FundingEntitlement { .. }
                    | CarryActionV1::FundingEntitlementBySide { .. } => {
                        ClockPhaseV1::FundingBoundary
                    }
                    CarryActionV1::FundingEstimate { .. }
                    | CarryActionV1::ImportFundingV1(_)
                    | CarryActionV1::ImportFundingWithHistoryV2(_)
                    | CarryActionV1::ImportFundingWithProofV3(_)
                    | CarryActionV1::ImportProductLifecycleV1(_)
                    | CarryActionV1::ImportDormantProductClaimsV1(_)
                    | CarryActionV1::FxObservation { .. }
                    | CarryActionV1::FxInvalidation { .. }
                    | CarryActionV1::MarkObservation { .. }
                    | CarryActionV1::Product(crate::account::products::ProductActionV1::Define(
                        _,
                    ))
                    | CarryActionV1::Product(crate::account::products::ProductActionV1::Fixing {
                        ..
                    })
                    | CarryActionV1::Product(crate::account::products::ProductActionV1::Halt {
                        ..
                    })
                    | CarryActionV1::Product(
                        crate::account::products::ProductActionV1::AuthorizeFillRestatementV3 {
                            ..
                        },
                    ) => ClockPhaseV1::Observation,
                    _ => ClockPhaseV1::Scheduled,
                },
            ),
        };
        events.push(ClockEventV1 {
            id: EventIdV1(event.event_id),
            source: SourceIdV1(event.source_id),
            source_sequence: event.source_sequence,
            actor,
            times: EventTimesV1 {
                economic: TimestampNs(event.economic_at),
                available: TimestampNs(event.available_at),
                received: TimestampNs(event.received_at),
            },
            at: ClockInstantV1 {
                ts: EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(event.received_at),
                }
                .known_at(actor),
                microstep: event.microstep,
            },
            phase,
            causes: event.causes.iter().copied().map(EventIdV1).collect(),
        });
    }
    Ok(PreparedCarryInputsV1 {
        request,
        clock,
        financial,
        economic,
        events,
        duplicates,
        product_managed,
        liquidity_retries,
        fx_invalidation_enabled,
        work_order_contract,
        work_bar_controller_contract,
    })
}
