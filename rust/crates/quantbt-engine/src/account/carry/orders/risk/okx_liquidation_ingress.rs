//! Admission of declared OKX phase mandates, independently of Python lowering.
use super::invalid;
use crate::{
    account::{
        carry::{CarryActionV1, CarryBundleV1},
        native_currency::{
            FinancialAdmissionV1, FinancialProductV1, FinancialReplayRequestV1, FinancialResult,
        },
        risk::{RiskMethodV1, RiskOkxOptionUnitV1},
    },
    orders::{execution_v1::*, lifecycle_v1::ReportModeV1},
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn validate_okx_liquidation_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    let mut mandates = BTreeMap::new();
    for event in &bundle.events {
        let (mandate, size_step) = match &event.action {
            CarryActionV1::Order(OrderActionV1::OkxLiquidationCheckV1(mandate)) => (mandate, None),
            CarryActionV1::Order(OrderActionV1::OkxLiquidationSearchV1(search)) => {
                (&search.mandate, Some(search.size_step))
            }
            _ => continue,
        };
        if mandates
            .insert(event.event_id, (event, mandate, size_step))
            .is_some_and(|(old, _, _)| old != event)
        {
            return invalid("conflicting OKX liquidation event identity");
        }
    }
    if mandates.is_empty() {
        return Ok(());
    }
    let mut owner = None;
    let mut live_risk = false;
    let mut quotes = BTreeMap::new();
    let mut order_ids = BTreeSet::new();
    let mut task_ids = BTreeSet::new();
    let mut command_ids = BTreeSet::new();
    let mut claimed_liquidity = BTreeSet::new();
    let mut general_frontier = None;
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::Order(OrderActionV1::Configure {
                profile,
                instruments,
                risk,
            }) => {
                if owner
                    .replace((event.available_at, profile, instruments, risk.as_deref()))
                    .is_some()
                {
                    return invalid("OKX liquidation requires one static order owner");
                }
            }
            CarryActionV1::Order(OrderActionV1::ConfigureRiskObservationsV2(_)) => live_risk = true,
            CarryActionV1::Order(OrderActionV1::Opportunity(quote)) => {
                quotes.insert(event.event_id, (event, quote));
            }
            CarryActionV1::Order(OrderActionV1::Submit(command)) => {
                command_ids.insert(command.command_id);
                match &command.kind {
                    OrderCommandKindV1::Place(place) => {
                        order_ids.insert(place.order_id);
                        task_ids.insert(place.task_id);
                    }
                    OrderCommandKindV1::Cancel { order_id }
                    | OrderCommandKindV1::Amend { order_id, .. } => {
                        order_ids.insert(*order_id);
                    }
                }
            }
            CarryActionV1::Order(action) if action.maintenance_authority().is_some() => {
                let check = action.maintenance_authority().expect("checked authority");
                order_ids.insert(check.order_id);
                task_ids.insert(check.task_id);
                command_ids.insert(check.command_id);
                general_frontier = Some(
                    general_frontier
                        .map_or(event.available_at, |old: i64| old.min(event.available_at)),
                );
            }
            CarryActionV1::BorrowTerms { terms, .. } if terms.law.order_quota().is_some() => {
                return invalid(
                    "OKX liquidation stages do not support the resting spot quota profile",
                );
            }
            CarryActionV1::Order(
                OrderActionV1::ConfigureHedgeOrderSidesV1(_)
                | OrderActionV1::ConfigureLiquidity(_)
                | OrderActionV1::ConfigureBusinessResponses(_)
                | OrderActionV1::ConfigureAlgorithms(_)
                | OrderActionV1::ConfigurePackages(_)
                | OrderActionV1::ConfigurePackagesControlled { .. }
                | OrderActionV1::ConfigurePackagesBudgeted { .. }
                | OrderActionV1::Decision { .. }
                | OrderActionV1::ObservedReport { .. },
            )
            | CarryActionV1::Product(_) => {
                return invalid("OKX liquidation stages require static ordinary modeled orders");
            }
            _ => (),
        }
    }
    let Some((started_at, profile, bindings, Some(risk))) = owner else {
        return invalid("OKX liquidation requires a native OKX account policy");
    };
    let [account] = request.plan.accounts.as_slice() else {
        return invalid("OKX liquidation stages require one physical account");
    };
    let [risk_owner] = risk.profiles.as_slice() else {
        return invalid("OKX liquidation requires one native OKX account policy");
    };
    let Some(units) = okx_liquidation_units(&risk_owner.method) else {
        return invalid("OKX liquidation requires a native OKX account policy");
    };
    if *account != risk_owner.account
        || !live_risk
        || request.admission != FinancialAdmissionV1::ModelProposal
        || profile.report_mode != ReportModeV1::Incremental
        || profile.submit_latency_ns != 0
    {
        return invalid(
            "OKX liquidation requires immediate incremental modeled orders and committed V2 risk",
        );
    }

    // Legacy maintenance in this same account is the general reduction stage.
    for event in &bundle.events {
        if let CarryActionV1::Order(action) = &event.action
            && action.maintenance_authority().is_some()
        {
            claimed_liquidity.extend(
                event
                    .causes
                    .iter()
                    .filter_map(|id| quotes.get(id).map(|(_, quote)| quote.liquidity_id)),
            );
        }
    }
    let mut mandates: Vec<_> = mandates.into_values().collect();
    mandates.sort_unstable_by_key(|(event, _, _)| event.available_at);
    let mut previous = None;
    for (event, mandate, size_step) in mandates {
        let basis = mandate.phase == OkxLiquidationPhaseV1::Basis;
        let required = if basis { 2 } else { 1 };
        let valid_shape = match size_step {
            Some(step) => {
                step > 0
                    && (required..=MAX_OKX_LIQUIDATION_CANDIDATES_V1).contains(&mandate.legs.len())
            }
            None => mandate.legs.len() == required,
        };
        if event.economic_at != event.available_at
            || event.available_at != event.received_at
            || event.available_at < started_at
            || general_frontier.is_some_and(|at| at <= event.available_at)
            || previous.is_some_and(|(at, phase)| at >= event.available_at || phase > mandate.phase)
            || event.revision != 0
            || !event.fees.is_empty()
            || !valid_shape
        {
            return invalid("OKX liquidation stage order, decision clock or mandate shape");
        }
        previous = Some((event.available_at, mandate.phase));
        let Some(unit) = units.iter().find(|unit| unit.unit_id == mandate.unit_id) else {
            return invalid("OKX liquidation requires declared risk-unit membership");
        };
        if mandate.phase == OkxLiquidationPhaseV1::Ddh2
            && !unit.contracts.iter().any(|row| {
                request
                    .plan
                    .instruments
                    .get(row.instrument.0 as usize)
                    .is_some_and(|instrument| instrument.product == FinancialProductV1::Premium)
            })
        {
            return invalid("OKX DDH2 requires an options risk unit");
        }
        let mut pair = None;
        for leg in &mandate.legs {
            let authority = &leg.authority;
            let Some(binding) = bindings.iter().find(|row| row.symbol == authority.symbol) else {
                return invalid("OKX liquidation requires a defined leg symbol");
            };
            let OrderInstrumentKindV1::Position { instrument } = binding.kind else {
                return invalid(
                    "OKX liquidation legs must be linear positions in the selected risk unit",
                );
            };
            if request
                .plan
                .instruments
                .get(instrument.0 as usize)
                .is_none_or(|instrument| instrument.product != FinancialProductV1::Linear)
                || !unit
                    .contracts
                    .iter()
                    .any(|row| row.instrument == instrument)
            {
                return invalid(
                    "OKX liquidation legs must be linear positions in the selected risk unit",
                );
            }
            let Some((source, quote)) = quotes.get(&leg.quote_event_id) else {
                return invalid(
                    "OKX liquidation requires an identified taker opportunity for each leg",
                );
            };
            if authority.account != *account
                || authority.order_id == 0
                || authority.order_id > i64::MAX as u64
                || authority.task_id == 0
                || authority.command_id == 0
                || authority.maximum_lots <= 0
                || authority.maximum_lots > binding.maximum_lots
                || authority.limit_ticks <= 0
                || !order_ids.insert(authority.order_id)
                || !task_ids.insert(authority.task_id)
                || !command_ids.insert(authority.command_id)
                || !event.causes.contains(&leg.quote_event_id)
                || !claimed_liquidity.insert(quote.liquidity_id)
                || quote.role != OrderLiquidityRoleV1::Taker
                || quote.symbol != authority.symbol
                || quote.price_ticks != authority.limit_ticks
                || source.received_at > event.available_at
                || source.available_at >= event.available_at
                || event
                    .available_at
                    .checked_sub(source.available_at)
                    .is_none_or(|age| age > quote.maximum_age_ns)
            {
                return invalid("OKX liquidation leg identity, quote or decision clock");
            }
            if size_step.is_some() {
                if (basis || leg.expiry_at != 0) && leg.expiry_at <= event.available_at {
                    return invalid("OKX liquidation search requires a live authorized contract");
                }
            } else {
                if (basis && leg.expiry_at <= event.available_at)
                    || pair.is_some_and(|(old_instrument, old_expiry, old_side)| {
                        old_instrument == instrument
                            || old_expiry == leg.expiry_at
                            || old_side == quote.side
                    })
                {
                    return invalid(
                        "OKX basis requires an opposite pair of distinct future expiries",
                    );
                }
                pair = Some((instrument, leg.expiry_at, quote.side));
            }
        }
    }
    Ok(())
}

pub(super) fn okx_liquidation_units(method: &RiskMethodV1) -> Option<&[RiskOkxOptionUnitV1]> {
    match method {
        RiskMethodV1::OkxOptions(policy) => Some(&policy.units),
        method => method
            .okx_account_policy()
            .map(|policy| policy.units.as_slice()),
    }
}
