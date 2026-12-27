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
            if let OrderInstrumentKindV1::Position { instrument } = binding.kind
                && self.account.plan.instruments[instrument.0 as usize].product
                    == FinancialProductV1::Inverse
            {
                // Protective policies stamp child orders with OrderTimeInForceV1::Gtd
                // (execution.rs), which inverse admission does not accept. Refuse before
                // any entry mutation rather than stranding an unprotected inverse position.
                return Err(FinancialErrorV1::InvalidInput(
                    "inverse instruments do not support protective algorithm orders with Gtd children",
                ));
            }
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        account::carry::{
            CarrySessionV1,
            stream::tests::{bundle, event, request},
        },
        orders::lifecycle_v1::ReportModeV1,
    };
    use quantbt_domain::ids::{AccountId, InstrumentId};
    use std::sync::Arc;

    fn make_session(product: FinancialProductV1, extra: Vec<CarryEventV1>) -> CarrySessionV1 {
        let mut req = request(vec![], 100);
        let q = req.plan.currencies[0].quantum;
        Arc::make_mut(&mut req.plan).instruments[0].product = product;
        let mut events = vec![event(
            1,
            0,
            CarryActionV1::Order(OrderActionV1::Configure {
                profile: OrderExecutionProfileV1 {
                    revision: 1,
                    report_mode: ReportModeV1::Incremental,
                    maximum_orders: 16,
                    maximum_reports_per_order: 32,
                    maximum_commands_per_callback: 8,
                    submit_latency_ns: 0,
                    cancel_latency_ns: 0,
                    amend_latency_ns: 0,
                    feedback_latency_ns: 0,
                },
                instruments: vec![OrderInstrumentBindingV1 {
                    symbol: 0,
                    definition_revision: 1,
                    kind: OrderInstrumentKindV1::Position {
                        instrument: InstrumentId(0),
                    },
                    price_quantum: q,
                    quantity_quantum: q,
                    minimum_lots: 1,
                    maximum_lots: 100,
                    minimum_quote_notional_count: 0,
                    lower_price_ticks: Some(1),
                    upper_price_ticks: Some(200),
                    maker_fees: vec![],
                    taker_fees: vec![],
                }],
                risk: None,
            }),
        )];
        events.extend(extra);
        let mut session = CarrySessionV1::new(req, bundle(events)).unwrap();
        session.advance_through(0).unwrap();
        session
    }

    fn trailing_spec() -> AlgorithmSpecV1 {
        AlgorithmSpecV1 {
            policy_id: 1,
            profile_revision: 1,
            locus: AlgorithmLocusV1::Native,
            starts_at: 0,
            submit_at: 0,
            deadline_at: 100,
            maximum_actions: 8,
            command_id_base: 100,
            template: OrderPlaceV1 {
                order_id: 10,
                task_id: 10,
                revision_id: 1,
                account: AccountId(0),
                symbol: 0,
                side: 1,
                style: OrderStyleV1::Limit { price_ticks: 100 },
                tif: OrderTimeInForceV1::Gtc,
                demand: OrderDemandV1::Lots(1),
                reduce_only: false,
                post_only: false,
            },
            policy: AlgorithmPolicyV1::Trailing {
                source: TriggerSourceV1::Last,
                distance: TrailingDistanceV1::Ticks(5),
                activation_ticks: None,
                stop_limit_offset_ticks: None,
            },
        }
    }

    #[test]
    fn inverse_instrument_refuses_protective_algorithm_pre_mutation() {
        let session = make_session(FinancialProductV1::Inverse, vec![]);
        let err = session
            .check_algorithm_initial_specs(&[trailing_spec()])
            .unwrap_err();
        assert_eq!(
            err,
            FinancialErrorV1::InvalidInput(
                "inverse instruments do not support protective algorithm orders with Gtd children"
            )
        );
        // Zero position or balance mutation after refusal.
        assert!(session.account.state.positions.is_empty());

        // End-to-end ConfigureAlgorithms dispatch rejects before any entry mutation.
        let mut req = request(vec![], 100);
        let q = req.plan.currencies[0].quantum;
        Arc::make_mut(&mut req.plan).instruments[0].product = FinancialProductV1::Inverse;
        let events = vec![
            event(
                1,
                0,
                CarryActionV1::Order(OrderActionV1::Configure {
                    profile: OrderExecutionProfileV1 {
                        revision: 1,
                        report_mode: ReportModeV1::Incremental,
                        maximum_orders: 16,
                        maximum_reports_per_order: 32,
                        maximum_commands_per_callback: 8,
                        submit_latency_ns: 0,
                        cancel_latency_ns: 0,
                        amend_latency_ns: 0,
                        feedback_latency_ns: 0,
                    },
                    instruments: vec![OrderInstrumentBindingV1 {
                        symbol: 0,
                        definition_revision: 1,
                        kind: OrderInstrumentKindV1::Position {
                            instrument: InstrumentId(0),
                        },
                        price_quantum: q,
                        quantity_quantum: q,
                        minimum_lots: 1,
                        maximum_lots: 100,
                        minimum_quote_notional_count: 0,
                        lower_price_ticks: Some(1),
                        upper_price_ticks: Some(200),
                        maker_fees: vec![],
                        taker_fees: vec![],
                    }],
                    risk: None,
                }),
            ),
            event(
                2,
                1,
                CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(vec![trailing_spec()])),
            ),
        ];
        let mut s2 = CarrySessionV1::new(req, bundle(events)).unwrap();
        let dispatch_err = s2.advance_through(10).unwrap_err();
        assert_eq!(
            dispatch_err,
            FinancialErrorV1::InvalidInput(
                "inverse instruments do not support protective algorithm orders with Gtd children"
            )
        );
        assert!(s2.account.state.positions.is_empty());

        // Linear control remains accepted.
        let linear = make_session(FinancialProductV1::Linear, vec![]);
        assert!(
            linear
                .check_algorithm_initial_specs(&[trailing_spec()])
                .is_ok()
        );
    }
}
