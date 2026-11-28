use super::*;
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::execution_v1::*;

pub(super) fn count(demand: OrderDemandV1) -> i64 {
    match demand {
        OrderDemandV1::Lots(value) | OrderDemandV1::Quote { count: value, .. } => value,
    }
}

pub(super) fn demand_with_count(demand: OrderDemandV1, value: i64) -> OrderDemandV1 {
    match demand {
        OrderDemandV1::Lots(_) => OrderDemandV1::Lots(value),
        OrderDemandV1::Quote { mode, .. } => OrderDemandV1::Quote { count: value, mode },
    }
}

pub(super) fn price(style: OrderStyleV1) -> Option<i64> {
    match style {
        OrderStyleV1::Market => None,
        OrderStyleV1::Limit { price_ticks } => Some(price_ticks),
    }
}

pub(super) fn reference(policy: &AlgorithmPolicyV1) -> Option<BboReferenceV1> {
    match policy {
        AlgorithmPolicyV1::Bbo { reference } | AlgorithmPolicyV1::Chase { reference, .. } => {
            Some(*reference)
        }
        AlgorithmPolicyV1::Slicing { reference, .. } => *reference,
        _ => None,
    }
}

pub(super) fn protective(policy: &AlgorithmPolicyV1) -> bool {
    matches!(
        policy,
        AlgorithmPolicyV1::Bracket { .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { .. }
            | AlgorithmPolicyV1::FillBracket { .. }
            | AlgorithmPolicyV1::Trailing { .. }
    )
}

pub(super) fn validate(spec: &AlgorithmSpecV1) -> FinancialResult<()> {
    let bad = |text| Error::InvalidInput(text);
    if spec.starts_at > spec.submit_at || spec.submit_at >= spec.deadline_at {
        return Err(bad("algorithm time range"));
    }
    if i128::from(spec.deadline_at) - i128::from(spec.starts_at) > 1_000_000_000_000_000_000 {
        return Err(bad("algorithm lifetime bound"));
    }
    if !(2..=MAXIMUM_ALGORITHM_ACTIONS_V1).contains(&spec.maximum_actions) {
        return Err(bad("algorithm action bound"));
    }
    let span = u64::try_from(spec.maximum_actions - 1).map_err(|_| Error::Overflow)?;
    for base in [spec.template.order_id, spec.command_id_base] {
        if base
            .checked_add(spec.maximum_actions as u64)
            .is_none_or(|end| end > i64::MAX as u64)
        {
            return Err(bad("algorithm signed closed ID range"));
        }
    }
    spec.command_id_base
        .checked_add(span)
        .ok_or(Error::Overflow)?;
    spec.template
        .order_id
        .checked_add(span)
        .ok_or(Error::Overflow)?;
    spec.template
        .revision_id
        .checked_add(span + 1)
        .ok_or(Error::Overflow)?;
    if !matches!(spec.template.side, -1 | 1) || count(spec.template.demand) <= 0 {
        return Err(bad("algorithm entry side/demand"));
    }
    if price(spec.template.style).is_some_and(|value| value <= 0)
        || (spec.template.post_only
            && matches!(spec.template.style, OrderStyleV1::Market)
            && reference(&spec.policy).is_none())
    {
        return Err(bad("algorithm entry style"));
    }
    if let OrderTimeInForceV1::Gtd { expires_at } = spec.template.tif {
        if expires_at <= spec.submit_at {
            return Err(bad("algorithm entry expiry"));
        }
    }
    if let Some(reference) = reference(&spec.policy) {
        if reference.level == 0 || reference.level > 1_000 || reference.maximum_age_ns < 0 {
            return Err(bad("algorithm reference level/age"));
        }
        if reference.resolve == ReferenceResolveV1::Arrival
            && spec.locus != AlgorithmLocusV1::Native
        {
            return Err(bad("arrival reference requires native actor frontier"));
        }
    }
    match &spec.policy {
        AlgorithmPolicyV1::Bbo { .. } => {}
        AlgorithmPolicyV1::Chase {
            cadence_ns,
            max_attempts,
            max_distance_ticks,
            ..
        } => {
            if *cadence_ns <= 0
                || *max_attempts == 0
                || *max_attempts > spec.maximum_actions - 1
                || *max_distance_ticks < 0
            {
                return Err(bad("algorithm chase bounds"));
            }
            spec.deadline_at
                .checked_add(*cadence_ns)
                .ok_or(Error::Overflow)?;
        }
        AlgorithmPolicyV1::Slicing {
            child_count,
            minimum_child_count,
            cadence_ns,
            ..
        } => {
            if *minimum_child_count <= 0 || child_count < minimum_child_count || *cadence_ns <= 0 {
                return Err(bad("algorithm slicing bounds"));
            }
            spec.deadline_at
                .checked_add(*cadence_ns)
                .ok_or(Error::Overflow)?;
        }
        AlgorithmPolicyV1::Bracket {
            stop_ticks,
            stop_limit_ticks,
            stop_expires_at,
            take_profits,
            ..
        }
        | AlgorithmPolicyV1::BracketHandoffV2 {
            stop_ticks,
            stop_limit_ticks,
            stop_expires_at,
            take_profits,
            ..
        } => {
            if *stop_ticks <= 0
                || stop_limit_ticks.is_some_and(|value| value <= 0)
                || take_profits.len() > MAXIMUM_PROFIT_TARGETS_V1
            {
                return Err(bad("algorithm bracket prices/targets"));
            }
            if let Some(expiry) = stop_expires_at {
                if *expiry <= spec.submit_at || *expiry > spec.deadline_at {
                    return Err(bad("algorithm stop expiry outside submit/deadline"));
                }
                if matches!(spec.template.tif, OrderTimeInForceV1::Gtd { expires_at }
                    if *expiry > expires_at)
                {
                    return Err(bad("algorithm stop expiry exceeds template GTD"));
                }
            }
            let mut allocated = 0_i64;
            let mut previous = *stop_ticks;
            for target in take_profits {
                if target.trigger_ticks <= 0
                    || target.limit_ticks <= 0
                    || target.lots <= 0
                    || (i128::from(target.trigger_ticks) - i128::from(previous))
                        * i128::from(spec.template.side)
                        <= 0
                {
                    return Err(bad("algorithm split target order/quantity"));
                }
                allocated = allocated.checked_add(target.lots).ok_or(Error::Overflow)?;
                previous = target.trigger_ticks;
            }
            if allocated > count(spec.template.demand) {
                return Err(bad("algorithm split targets exceed original demand"));
            }
        }
        AlgorithmPolicyV1::FillBracket { spec: plan } => {
            super::fill_bracket::FillBracketStateV1::new(
                plan.clone(),
                spec.template.side,
                count(spec.template.demand),
            )?;
            if let Some(expiry) = plan.stop_expires_at {
                if expiry <= spec.submit_at
                    || expiry > spec.deadline_at
                    || matches!(spec.template.tif, OrderTimeInForceV1::Gtd { expires_at } if expiry > expires_at)
                {
                    return Err(bad("algorithm stop expiry outside submit/deadline"));
                }
            }
        }
        AlgorithmPolicyV1::Trailing {
            activation_ticks,
            distance,
            stop_limit_offset_ticks,
            ..
        } => {
            if activation_ticks.is_some_and(|value| value <= 0)
                || stop_limit_offset_ticks.is_some_and(|value| value < 0)
                || match distance {
                    TrailingDistanceV1::Ticks(value) => *value <= 0,
                    TrailingDistanceV1::Ppm(value) => *value == 0 || *value >= 1_000_000,
                }
            {
                return Err(bad("algorithm trailing bounds"));
            }
        }
    }
    if protective(&spec.policy) && !matches!(spec.template.demand, OrderDemandV1::Lots(_)) {
        return Err(bad("quote bracket/trailing is unsupported"));
    }
    if protective(&spec.policy) && spec.template.reduce_only {
        return Err(bad("protective policy requires an entry template"));
    }
    Ok(())
}
