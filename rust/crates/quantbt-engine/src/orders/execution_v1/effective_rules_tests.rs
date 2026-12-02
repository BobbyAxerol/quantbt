use super::*;
use crate::account::native_currency::{
    FinancialAccountV1, FinancialAdmissionV1, FinancialFaultV1, FinancialInstrumentV1,
    FinancialProductV1, FinancialRetentionV1, FinancialStateV1, NativeBalanceV1,
    NativeCurrencySpecV1,
};
use crate::orders::budget_v1::{OrderFeeBasisV1, OrderQuoteBudgetModeV1};
use crate::orders::execution_v1::financial::{fill_math, fill_operation};
use quantbt_domain::{
    ids::InstrumentId,
    quantity_contract::{ExactDecimalV1, PriceDomain},
};
use std::{cell::Cell, collections::BTreeMap, sync::Arc};

const ACCOUNT: AccountId = AccountId(7);
const BASE: CurrencyId = CurrencyId(0);
const QUOTE: CurrencyId = CurrencyId(1);

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}
fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(decimal(value)).unwrap()
}
fn scope() -> FeeVolumeScopeV1 {
    FeeVolumeScopeV1 {
        account: ACCOUNT,
        currency: QUOTE,
    }
}
fn frontier(effective_at: i64, available_at: i64) -> RuleFrontierV1 {
    RuleFrontierV1 {
        effective_at,
        available_at,
    }
}
fn stamp(revision: u64, effective_at: i64, available_at: i64) -> EffectiveRuleStampV1 {
    EffectiveRuleStampV1 {
        revision,
        effective_at,
        available_at,
    }
}
fn plan() -> FinancialPlanV1 {
    FinancialPlanV1 {
        accounts: vec![ACCOUNT],
        currencies: ["0.01", "0.01", "0.001"]
            .into_iter()
            .map(|step| NativeCurrencySpecV1 {
                quantum: quantum(step),
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            })
            .collect(),
        instruments: vec![],
        maximum_operations: 32,
    }
}
fn binding() -> OrderInstrumentBindingV1 {
    OrderInstrumentBindingV1 {
        symbol: 42,
        definition_revision: 1,
        kind: OrderInstrumentKindV1::Spot {
            base: BASE,
            quote: QUOTE,
        },
        price_quantum: quantum("0.01"),
        quantity_quantum: quantum("1"),
        minimum_lots: 1,
        maximum_lots: 100,
        minimum_quote_notional_count: 0,
        lower_price_ticks: None,
        upper_price_ticks: None,
        maker_fees: vec![],
        taker_fees: vec![],
    }
}
fn fee(currency: u32, basis: OrderFeeBasisV1, rate: &str, minimum_count: i64) -> OrderFeeRuleV1 {
    OrderFeeRuleV1 {
        currency,
        basis,
        rate: decimal(rate),
        minimum_count,
    }
}
fn tier(minimum_committed_count: i64, taker_rate: &str) -> VolumeFeeTierV1 {
    VolumeFeeTierV1 {
        minimum_committed_count,
        maker_override: None,
        taker_override: Some(vec![fee(1, OrderFeeBasisV1::QuoteNotional, taker_rate, 0)]),
    }
}
fn schedules() -> Vec<EffectiveFeeScheduleV1> {
    vec![EffectiveFeeScheduleV1 {
        stamp: stamp(1, 0, 0),
        tiers: vec![tier(0, "0.01"), tier(10_000, "0.005")],
    }]
}
fn account(plan: &FinancialPlanV1) -> FinancialAccountV1 {
    FinancialAccountV1::new(
        Arc::new(plan.clone()),
        FinancialStateV1 {
            balances: [(
                (ACCOUNT, QUOTE),
                NativeBalanceV1 {
                    available: 10_000,
                    ..Default::default()
                },
            )]
            .into_iter()
            .collect(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}

#[test]
fn crossing_fill_uses_old_tier_then_successful_native_commit_advances_volume() {
    let plan = plan();
    let mut binding = binding();
    let rules = EffectiveFeeRulesV1::new(scope(), schedules(), &plan).unwrap();
    let mut volume = CommittedFeeVolumeV1::new(scope(), 9_900).unwrap();
    let before = rules
        .select(
            frontier(1, 1),
            &volume,
            OrderLiquidityRoleV1::Taker,
            &binding,
            &plan,
        )
        .unwrap();
    assert_eq!(
        (before.tier_minimum_count, before.committed_volume_count),
        (0, 9_900)
    );
    binding.taker_fees = before.rules.to_vec();
    let math = fill_math(&binding, OrderLiquidityRoleV1::Taker, 1, &plan).unwrap();
    let amounts = math.amounts(1, decimal("1")).unwrap();
    assert_eq!((amounts.notional_count, amounts.fees), (100, vec![(1, 1)]));
    let operation = fill_operation(
        &binding,
        OrderLiquidityRoleV1::Taker,
        &plan,
        ACCOUNT,
        1,
        100,
        1,
        1,
    )
    .unwrap();
    let mut account = account(&plan);
    let preview = account
        .preview_batch(
            &[operation],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(volume.count(), 9_900); // Preview and intended demand earn nothing.
    let receipt = volume
        .commit_execution(1, 100, || account.commit(preview, FinancialFaultV1::None))
        .unwrap();
    assert_eq!(receipt.applied_operations, 1);
    assert_eq!(
        (volume.count(), volume.next_execution_ordinal()),
        (10_000, 2)
    );
    assert_eq!(account.state().balances[&(ACCOUNT, QUOTE)].available, 9_899);
    assert_eq!(account.state().balances[&(ACCOUNT, BASE)].available, 100);
    let after = rules
        .select(
            frontier(1, 1),
            &volume,
            OrderLiquidityRoleV1::Taker,
            &binding,
            &plan,
        )
        .unwrap();
    assert_eq!(
        (after.tier_minimum_count, after.rules[0].rate),
        (10_000, decimal("0.005"))
    );
}

#[test]
fn stale_duplicate_and_skipped_ordinals_never_invoke_commit() {
    let mut volume = CommittedFeeVolumeV1::new(scope(), 0).unwrap();
    volume.commit_execution(1, 100, || Ok(())).unwrap();
    let before = volume.clone();
    for ordinal in [0, 1, 3] {
        let called = Cell::new(false);
        assert_eq!(
            volume.commit_execution(ordinal, 100, || {
                called.set(true);
                Ok(())
            }),
            Err(FinancialErrorV1::StalePreview)
        );
        assert!(!called.get());
        assert_eq!(volume, before);
    }
}

#[test]
fn actual_precommit_failure_does_not_change_account_or_volume() {
    let plan = plan();
    let mut account = account(&plan);
    let operation = fill_operation(
        &binding(),
        OrderLiquidityRoleV1::Taker,
        &plan,
        ACCOUNT,
        1,
        100,
        1,
        1,
    )
    .unwrap();
    let preview = account
        .preview_batch(
            &[operation],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    let account_before = account.state().clone();
    let mut volume = CommittedFeeVolumeV1::new(scope(), 9_900).unwrap();
    let before = volume.clone();
    assert_eq!(
        volume.commit_execution(1, 100, || account
            .commit(preview, FinancialFaultV1::BeforeCommit)),
        Err(FinancialErrorV1::InjectedPrecommit)
    );
    assert_eq!(volume, before);
    assert_eq!(account.state(), &account_before);
}

#[test]
fn overflow_and_nonpositive_credit_are_checked_before_commit() {
    let mut full = CommittedFeeVolumeV1::new(scope(), i64::MAX).unwrap();
    let before = full.clone();
    assert_eq!(
        full.commit_execution(1, 1, || -> FinancialResult<()> {
            panic!("must not commit")
        }),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(full, before);
    let mut volume = CommittedFeeVolumeV1::new(scope(), 0).unwrap();
    for count in [0, -1] {
        assert!(
            volume
                .commit_execution(1, count, || -> FinancialResult<()> {
                    panic!("must not commit")
                })
                .is_err()
        );
        assert_eq!((volume.count(), volume.next_execution_ordinal()), (0, 1));
    }
    volume.next_execution_ordinal = u64::MAX;
    let before = volume.clone();
    assert_eq!(
        volume.commit_execution(u64::MAX, 1, || -> FinancialResult<()> {
            panic!("must not commit")
        }),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(volume, before);
}

#[test]
fn schedule_requires_both_effective_and_available_frontiers() {
    let plan = plan();
    let binding = binding();
    let volume = CommittedFeeVolumeV1::new(scope(), 0).unwrap();
    let mut entries = schedules();
    entries.push(EffectiveFeeScheduleV1 {
        stamp: stamp(2, 10, 20),
        tiers: vec![tier(0, "0.002")],
    });
    entries.push(EffectiveFeeScheduleV1 {
        stamp: stamp(3, 30, 5),
        tiers: vec![tier(0, "0.001")],
    });
    let rules = EffectiveFeeRulesV1::new(scope(), entries, &plan).unwrap();
    for (frontier, expected) in [
        (frontier(9, 100), 1),
        (frontier(15, 19), 1),
        (frontier(15, 20), 2),
        (frontier(30, 20), 3),
    ] {
        assert_eq!(
            rules
                .select(
                    frontier,
                    &volume,
                    OrderLiquidityRoleV1::Taker,
                    &binding,
                    &plan
                )
                .unwrap()
                .schedule_revision,
            expected
        );
    }
    assert!(
        rules
            .select(
                frontier(-1, 100),
                &volume,
                OrderLiquidityRoleV1::Maker,
                &binding,
                &plan
            )
            .is_err()
    );
    let copied = rules.clone();
    let mut staged = volume.clone();
    staged.commit_execution(1, 100, || Ok(())).unwrap();
    assert_eq!(volume.count(), 0);
    assert_eq!(
        copied
            .select(
                frontier(15, 20),
                &volume,
                OrderLiquidityRoleV1::Taker,
                &binding,
                &plan
            )
            .unwrap()
            .schedule_revision,
        2
    );
}

#[test]
fn mixed_roles_preserve_signed_native_fees_minima_and_per_fill_rounding() {
    let plan = plan();
    let mut binding = binding();
    binding.taker_fees = vec![fee(1, OrderFeeBasisV1::QuoteNotional, "0.005", 1)];
    let mut entries = schedules();
    entries[0].tiers = vec![VolumeFeeTierV1 {
        minimum_committed_count: 0,
        maker_override: Some(vec![
            fee(1, OrderFeeBasisV1::QuoteNotional, "-0.01", 0),
            fee(0, OrderFeeBasisV1::BaseQuantity, "0.1", 0),
            fee(2, OrderFeeBasisV1::NativePerLot, "0.002", 0),
        ]),
        taker_override: None,
    }];
    let rules = EffectiveFeeRulesV1::new(scope(), entries, &plan).unwrap();
    let volume = CommittedFeeVolumeV1::new(scope(), 0).unwrap();
    let maker = rules
        .select(
            frontier(1, 1),
            &volume,
            OrderLiquidityRoleV1::Maker,
            &binding,
            &plan,
        )
        .unwrap()
        .rules
        .to_vec();
    let taker = rules
        .select(
            frontier(1, 1),
            &volume,
            OrderLiquidityRoleV1::Taker,
            &binding,
            &plan,
        )
        .unwrap()
        .rules
        .to_vec();
    binding.maker_fees = maker;
    binding.taker_fees = taker;
    let maker_math = fill_math(&binding, OrderLiquidityRoleV1::Maker, 1, &plan).unwrap();
    assert_eq!(
        maker_math.amounts(1, decimal("1")).unwrap().fees,
        vec![(1, -1), (0, 10), (2, 2)]
    );
    let taker_math = fill_math(&binding, OrderLiquidityRoleV1::Taker, 1, &plan).unwrap();
    assert_eq!(
        taker_math.amounts(1, decimal("1")).unwrap().fees,
        vec![(1, 1)]
    );
    assert_eq!(
        taker_math.amounts(2, decimal("1")).unwrap().fees,
        vec![(1, 1)]
    );
    // Two one-lot taker fills cost two cents, one two-lot fill costs one.
    let waived = EffectiveFeeRulesV1::new(
        scope(),
        vec![EffectiveFeeScheduleV1 {
            stamp: stamp(1, 0, 0),
            tiers: vec![VolumeFeeTierV1 {
                minimum_committed_count: 0,
                maker_override: Some(vec![]),
                taker_override: None,
            }],
        }],
        &plan,
    )
    .unwrap();
    assert!(
        waived
            .select(
                frontier(1, 1),
                &volume,
                OrderLiquidityRoleV1::Maker,
                &binding,
                &plan
            )
            .unwrap()
            .rules
            .is_empty()
    );
}

fn definition(revision: u64, alias: &str) -> EffectiveOrderDefinitionV1 {
    let mut binding = binding();
    binding.definition_revision = revision;
    EffectiveOrderDefinitionV1 {
        stamp: stamp(revision, revision as i64, revision as i64),
        display_alias: alias.into(),
        binding,
    }
}
fn working(price_ticks: i64) -> WorkingDefinitionOrderV1 {
    WorkingDefinitionOrderV1 {
        order_id: 99,
        validated_definition_revision: 1,
        style: OrderStyleV1::Limit { price_ticks },
        demand: OrderDemandV1::Lots(3),
        filled_lots: 1,
    }
}
fn transition(
    old: &EffectiveOrderDefinitionV1,
    new: &EffectiveOrderDefinitionV1,
    orders: &[WorkingDefinitionOrderV1],
    policy: WorkingDefinitionPolicyV1,
) -> FinancialResult<DefinitionTransitionPlanV1> {
    plan_definition_transition(
        old,
        new,
        &plan(),
        &plan(),
        frontier(10, 10),
        policy,
        orders,
        8,
    )
}

#[test]
fn off_grid_tick_cancels_without_rounding_and_on_grid_price_is_exact() {
    let old = definition(1, "OLD");
    let mut new = definition(2, "OLD");
    new.binding.price_quantum = quantum("0.05");
    let order = working(101); // 1.01 cannot become 1.00 or 1.05.
    let result = transition(
        &old,
        &new,
        std::slice::from_ref(&order),
        WorkingDefinitionPolicyV1::RevalidateOrCancel,
    )
    .unwrap();
    assert_eq!(
        result.orders,
        vec![(
            99,
            WorkingDefinitionActionV1::Cancel {
                reason: "working price/quantity off revised grid"
            }
        )]
    );
    assert_eq!(order.style, OrderStyleV1::Limit { price_ticks: 101 });
    let result = transition(
        &old,
        &new,
        &[working(100)],
        WorkingDefinitionPolicyV1::RevalidateOrCancel,
    )
    .unwrap();
    assert_eq!(
        result.orders,
        vec![(
            99,
            WorkingDefinitionActionV1::Revalidate {
                style: OrderStyleV1::Limit { price_ticks: 20 },
                total_lots: 3,
                filled_lots: 1,
            }
        )]
    );
}

#[test]
fn rename_keeps_symbol_instrument_and_order_identity_without_holdings_actions() {
    let mut old = definition(1, "OLD");
    let mut new = definition(2, "RENAMED");
    let mut plan = plan();
    plan.instruments.push(FinancialInstrumentV1 {
        settlement: QUOTE,
        quantity_quantum: quantum("1"),
        multiplier: decimal("1"),
        product: FinancialProductV1::Linear,
        price_domain: PriceDomain::Positive,
    });
    old.binding.kind = OrderInstrumentKindV1::Position {
        instrument: InstrumentId(0),
    };
    new.binding.kind = old.binding.kind;
    let result = plan_definition_transition(
        &old,
        &new,
        &plan,
        &plan,
        frontier(10, 10),
        WorkingDefinitionPolicyV1::RevalidateOrCancel,
        &[working(100)],
        8,
    )
    .unwrap();
    assert_eq!(
        (result.symbol, result.from_revision, result.to_revision),
        (42, 1, 2)
    );
    assert_eq!(
        new.binding.kind,
        OrderInstrumentKindV1::Position {
            instrument: InstrumentId(0)
        }
    );
    assert!(!result.requires_position_quantity_rebase);
    assert_eq!(
        result.orders,
        vec![(
            99,
            WorkingDefinitionActionV1::Revalidate {
                style: OrderStyleV1::Limit { price_ticks: 100 },
                total_lots: 3,
                filled_lots: 1,
            }
        )]
    );
}

#[test]
fn cancel_all_is_explicit_and_quote_budget_revalidation_is_unsupported() {
    let old = definition(1, "OLD");
    let new = definition(2, "NEW");
    let mut order = working(101);
    order.demand = OrderDemandV1::Quote {
        count: 100,
        mode: OrderQuoteBudgetModeV1::FeeInclusive,
    };
    assert!(matches!(
        transition(
            &old,
            &new,
            &[order.clone()],
            WorkingDefinitionPolicyV1::CancelAll
        )
        .unwrap()
        .orders[0]
            .1,
        WorkingDefinitionActionV1::Cancel { .. }
    ));
    assert_eq!(
        transition(
            &old,
            &new,
            &[order],
            WorkingDefinitionPolicyV1::RevalidateOrCancel
        ),
        Err(FinancialErrorV1::InvalidInput(
            "unsupported quote-budget definition revalidation; use explicit CancelAll policy"
        ))
    );
}

#[test]
fn invalid_definition_identity_and_product_plan_changes_are_errors() {
    let mut old = definition(1, "OLD");
    let mut new = definition(2, "NEW");
    new.binding.symbol = 43;
    assert!(transition(&old, &new, &[], WorkingDefinitionPolicyV1::CancelAll).is_err());
    new.binding.symbol = 42;
    let mut before = plan();
    before.instruments.push(FinancialInstrumentV1 {
        settlement: QUOTE,
        quantity_quantum: quantum("1"),
        multiplier: decimal("1"),
        product: FinancialProductV1::Linear,
        price_domain: PriceDomain::Positive,
    });
    old.binding.kind = OrderInstrumentKindV1::Position {
        instrument: InstrumentId(0),
    };
    new.binding.kind = old.binding.kind;
    for change in 0..4 {
        let mut after = before.clone();
        match change {
            0 => after.instruments[0].multiplier = decimal("2"),
            1 => after.instruments[0].product = FinancialProductV1::Premium,
            2 => after.instruments[0].settlement = BASE,
            _ => after.instruments[0].price_domain = PriceDomain::Nonnegative,
        }
        assert_eq!(
            plan_definition_transition(
                &old,
                &new,
                &before,
                &after,
                frontier(10, 10),
                WorkingDefinitionPolicyV1::CancelAll,
                &[],
                8
            ),
            Err(FinancialErrorV1::InvalidInput(
                "unsupported product/multiplier/settlement/price-domain change; requires Q121-06"
            ))
        );
    }
    new.stamp.available_at = 11;
    assert!(
        plan_definition_transition(
            &old,
            &new,
            &before,
            &before,
            frontier(10, 10),
            WorkingDefinitionPolicyV1::CancelAll,
            &[],
            8
        )
        .is_err()
    );
}

#[test]
fn malformed_schedules_and_scope_mismatches_fail_explicitly() {
    let plan = plan();
    let mut entries = schedules();
    entries[0].tiers[1].minimum_committed_count = 0;
    assert!(EffectiveFeeRulesV1::new(scope(), entries, &plan).is_err());
    let mut entries = schedules();
    entries[0].tiers[0].taker_override.as_mut().unwrap()[0].currency = 3;
    assert!(EffectiveFeeRulesV1::new(scope(), entries, &plan).is_err());
    let mut entries = schedules();
    entries.push(entries[0].clone());
    assert!(EffectiveFeeRulesV1::new(scope(), entries, &plan).is_err());
    let rules = EffectiveFeeRulesV1::new(scope(), schedules(), &plan).unwrap();
    let volume = CommittedFeeVolumeV1::new(
        FeeVolumeScopeV1 {
            account: AccountId(8),
            currency: QUOTE,
        },
        0,
    )
    .unwrap();
    assert!(
        rules
            .select(
                frontier(1, 1),
                &volume,
                OrderLiquidityRoleV1::Taker,
                &binding(),
                &plan
            )
            .is_err()
    );
}
