//! Capability guards, not substitute net-inventory or fee calculations.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        algorithms_v1::*,
        execution_v1::{effective_rules::*, *},
    },
};

pub(super) const PROTECTION_UNDER_STP: &str =
    "synthetic depth STP cannot combine with bracket or trailing protection";

pub(super) fn protective(spec: &AlgorithmSpecV1) -> bool {
    matches!(
        spec.policy,
        AlgorithmPolicyV1::Bracket { .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { .. }
            | AlgorithmPolicyV1::FillBracket { .. }
            | AlgorithmPolicyV1::Trailing { .. }
    )
}

fn guard(base_fee: bool) -> FinancialResult<()> {
    if base_fee {
        Err(FinancialErrorV1::InvalidInput(
            "spot protection with base-denominated fees requires net-acquired protection contract",
        ))
    } else {
        Ok(())
    }
}

fn base_fee(binding: &OrderInstrumentBindingV1) -> bool {
    let OrderInstrumentKindV1::Spot { base, .. } = binding.kind else {
        return false;
    };
    binding
        .maker_fees
        .iter()
        .chain(&binding.taker_fees)
        .any(|fee| {
            fee.currency == u32::from(base.0)
                && (fee.minimum_count != 0 || fee.rate.coefficient() != 0)
        })
}

impl CarrySessionV1 {
    pub(super) fn check_algorithm_initial_specs(
        &self,
        specs: &[AlgorithmSpecV1],
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        // Synthetic depth STP refuses each reduce-only child outside a package.
        // Accepting the entry would leave its position without protection.
        if self.synthetic_stp_accounts().is_some() && specs.iter().any(protective) {
            return Err(FinancialErrorV1::InvalidInput(PROTECTION_UNDER_STP));
        }
        for spec in specs.iter().filter(|spec| protective(spec)) {
            let targets = match &spec.policy {
                AlgorithmPolicyV1::Bracket { take_profits, .. }
                | AlgorithmPolicyV1::BracketHandoffV2 { take_profits, .. } => {
                    Some(take_profits.len())
                }
                AlgorithmPolicyV1::FillBracket { spec } => Some(spec.take_profits.len()),
                _ => None,
            };
            if let Some(targets) = targets
                && targets + 2 > order.profile.maximum_commands_per_callback
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "split protection exceeds command batch capacity",
                ));
            }
            let binding = order
                .bindings
                .get(&spec.template.symbol)
                .ok_or(FinancialErrorV1::InvalidInput("algorithm symbol binding"))?;
            guard(base_fee(binding))?;
            if let OrderInstrumentKindV1::Spot { base, quote } = binding.kind {
                if spec.template.side != 1 {
                    return Err(FinancialErrorV1::InvalidInput(
                        "spot protection is long-only; use a position instrument",
                    ));
                }
                if let Some((rules, _)) = order.fee_rules.get(&(spec.template.account, quote)) {
                    guard(rules.references_currency(u32::from(base.0)))?;
                }
            }
        }
        Ok(())
    }

    pub(super) fn check_algorithm_fee_update(
        &self,
        scope: FeeVolumeScopeV1,
        schedules: &[EffectiveFeeScheduleV1],
    ) -> FinancialResult<()> {
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        for state in order
            .algorithms
            .values()
            .filter(|state| protective(state.spec()))
        {
            let spec = state.spec();
            let Some(binding) = order.bindings.get(&spec.template.symbol) else {
                continue;
            };
            let OrderInstrumentKindV1::Spot { base, quote } = binding.kind else {
                continue;
            };
            if spec.template.account != scope.account || quote != scope.currency {
                continue;
            }
            for schedule in schedules {
                for tier in &schedule.tiers {
                    for rules in [&tier.maker_override, &tier.taker_override]
                        .into_iter()
                        .flatten()
                    {
                        guard(rules.iter().any(|fee| {
                            fee.currency == u32::from(base.0)
                                && (fee.minimum_count != 0 || fee.rate.coefficient() != 0)
                        }))?;
                    }
                }
            }
        }
        Ok(())
    }

    pub(super) fn check_algorithm_definition(
        &self,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<()> {
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        if order
            .algorithms
            .values()
            .any(|state| state.spec().template.symbol == binding.symbol && protective(state.spec()))
        {
            guard(base_fee(binding))?;
        }
        Ok(())
    }
}
