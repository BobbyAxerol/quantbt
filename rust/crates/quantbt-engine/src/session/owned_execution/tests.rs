//! Literal owner-observer arithmetic; these tests construct no FullSession.
use super::*;

#[test]
fn observed_default_source_cannot_acquire_a_later_owner_and_rollback_releases_it() {
    let mut state =
        NativeOwnedExecutionV1::new(vec![0.0], vec![0.0], vec![1.0], 4, None, false, 16).unwrap();
    state.observed_sources.observe(7, 16).unwrap();
    let checkpoint = state.checkpoint();
    let row = OwnedCommandPolicyV1 {
        source_index: 7,
        owner: 1,
        role: OwnedOrderRoleV1::Plain,
        close_group_on_flat: false,
        exclusive_symbol: false,
        protection: None,
        target: None,
    };
    assert!(state.register(2, vec![row.clone()]).is_err());
    assert_eq!(state.owner_count(), 1);
    state.observed_sources.observe(9, 16).unwrap();
    state.restore(&checkpoint);
    state
        .register(
            2,
            vec![OwnedCommandPolicyV1 {
                source_index: 9,
                ..row
            }],
        )
        .unwrap();
    assert_eq!(state.owner_of(7), 0);
    assert_eq!(state.owner_of(9), 1);
}

#[test]
fn target_limit_prices_fail_before_nonrepresentable_working_values() {
    assert_eq!(target_limit_price_v1(100.0, 1, 0.01).unwrap(), 99.0);
    assert!(target_limit_price_v1(1e308, -1, 0.99).is_err());
    assert!(target_limit_price_v1(f64::from_bits(1), 1, 0.99).is_err());
}

fn book(step: f64) -> NativeOwnerBookV1 {
    let mut value = NativeOwnerBookV1::new(vec![step], vec![1.0], true, 32).unwrap();
    value.enable();
    value
}

#[test]
fn fractional_declared_lots_close_exactly_and_clear_basis() {
    let mut value = book(0.001);
    for (bar, q) in [0.1, 0.2, -0.3].into_iter().enumerate() {
        value
            .fill(bar, bar as i64, 1, 0, q, 100.0, q.abs() * 0.1)
            .unwrap();
    }
    assert_eq!(value.quantity(1, 0), 0.0);
    assert_eq!(value.basis(1, 0), 0.0);
    let mark = value.snapshot(2, &[100.0], &[0.0], -0.06).unwrap();
    assert!((mark.total_net_pnl + 0.06).abs() < 1e-15);
}

#[test]
fn equal_executed_prices_do_not_create_a_false_win() {
    let mut value = book(1.0);
    for (bar, q) in [1.0, 2.0, -3.0].into_iter().enumerate() {
        value.fill(bar, bar as i64, 1, 0, q, 100.6, 0.0).unwrap();
    }
    assert_eq!(value.lots[0].realized, 0.0);
    assert_eq!(
        value
            .snapshot(2, &[100.6], &[0.0], 0.0)
            .unwrap()
            .total_net_pnl,
        0.0
    );
}

#[test]
fn real_one_ulp_execution_profit_stays_positive() {
    let mut value = book(1.0);
    let exit = f64::from_bits(100.6_f64.to_bits() + 1);
    value.fill(1, 1, 1, 0, 1.0, 100.6, 0.0).unwrap();
    value.fill(2, 2, 1, 0, -1.0, exit, 0.0).unwrap();
    assert_eq!(value.lots[0].realized, exit - 100.6);
    assert!(value.lots[0].realized > 0.0);
}

#[test]
fn unconstrained_tiny_inventory_is_not_erased_or_netted_by_underflow() {
    for quantity in [1e-18, 1e-200] {
        let mut value = book(0.0);
        value.fill(1, 1, 1, 0, quantity, 100.0, 0.0).unwrap();
        value.fill(2, 2, 1, 0, -quantity / 2.0, 100.0, 0.0).unwrap();
        assert_eq!(value.quantity(1, 0), quantity / 2.0);
        value.snapshot(2, &[100.0], &[quantity / 2.0], 0.0).unwrap();
    }
}

#[test]
fn opposing_entry_consumes_its_own_then_earlier_foreign_inventory() {
    let mut value = book(1.0);
    value.fill(1, 1, 1, 0, 1.0, 100.0, 0.1).unwrap();
    value.fill(2, 2, 2, 0, 2.0, 110.0, 0.22).unwrap();
    value.fill(3, 3, 2, 0, -3.0, 120.0, 0.36).unwrap();
    assert_eq!(value.lots[0].realized, 20.0);
    assert_eq!(value.lots[1].realized, 20.0);
    assert_eq!(
        value.fills[2]
            .allocations
            .iter()
            .map(|a| a.owner)
            .collect::<Vec<_>>(),
        vec![2, 1]
    );
    assert_eq!(value.quantity(1, 0), 0.0);
    assert_eq!(value.quantity(2, 0), 0.0);
    value.snapshot(3, &[120.0], &[0.0], 39.32).unwrap();
}

#[test]
fn funding_cost_belongs_to_actual_entitled_owners() {
    let mut value = book(1.0);
    value.fill(1, 1, 1, 0, 1.0, 100.0, 0.0).unwrap();
    value.fill(1, 2, 2, 0, 2.0, 100.0, 0.0).unwrap();
    value.funding(0, 0.3).unwrap();
    assert!((value.lots[0].funding - 0.1).abs() < 1e-15);
    assert!((value.lots[1].funding - 0.2).abs() < 1e-15);
    value.snapshot(2, &[100.0], &[3.0], -0.3).unwrap();
}

#[test]
fn non_fill_liquidation_allocates_mark_and_account_writeoff_without_fills() {
    let mut value = book(1.0);
    value.fill(1, 1, 1, 0, 1.0, 100.0, 0.1).unwrap();
    value.terminate(&[50.0], -30.1).unwrap();
    assert_eq!(value.fill_count, 1);
    assert_eq!(value.fills.len(), 1);
    assert_eq!(value.lots[0].realized, 0.0);
    assert_eq!(value.lots[0].terminated_mtm, -50.0);
    assert_eq!(value.lots[0].adjustment, 30.1);
    value.snapshot(2, &[50.0], &[0.0], -20.0).unwrap();
}

#[test]
fn reset_clears_all_mutable_owner_state_and_keeps_instrument_rules() {
    let mut value = book(0.001);
    value.fill(1, 1, 1, 0, 0.1, 100.0, 0.0).unwrap();
    value.record(1, &[100.0], &[0.1], 0.0).unwrap();
    value.reset();
    assert!(!value.enabled);
    assert_eq!(value.fill_count, 0);
    assert!(value.lots.is_empty() && value.fills.is_empty() && value.marks.is_empty());
    assert_eq!(value.activation_fill_count, None);
    value.enable();
    value.fill(1, 2, 2, 0, 0.3, 100.0, 0.0).unwrap();
    value.fill(2, 3, 2, 0, -0.3, 100.0, 0.0).unwrap();
    assert_eq!(value.quantity(2, 0), 0.0);
}

#[test]
fn committed_off_lattice_quantity_and_out_of_bounds_owner_fail_before_fill() {
    let mut value = book(0.1);
    assert!(value.fill(1, 1, 1, 0, 0.15, 100.0, 0.0).is_err());
    assert!(value.fill(1, 2, -1, 0, 1.0, 100.0, 0.0).is_err());
    assert!(value.lots.is_empty());
    assert_eq!(value.fill_count, 0);
}

#[test]
fn observer_capacity_failure_does_not_modify_a_committed_prefix() {
    let mut value = NativeOwnerBookV1::new(vec![1.0], vec![1.0], true, 1).unwrap();
    value.enable();
    value.fill(1, 1, 1, 0, 1.0, 100.0, 0.1).unwrap();
    assert!(value.fill(2, 2, 2, 0, 1.0, 100.0, 0.1).is_err());
    assert_eq!(value.fill_count, 1);
    assert_eq!(value.quantity(1, 0), 1.0);
    assert_eq!(value.lots[0].fees, 0.1);
}

#[test]
fn target_policy_requires_explicit_adoption_and_reversal() {
    let policy = OwnedCommandPolicyV1 {
        source_index: 0,
        owner: 1,
        role: OwnedOrderRoleV1::Target,
        close_group_on_flat: false,
        exclusive_symbol: false,
        protection: Some(OwnedProtectionPolicyV1 {
            take_profit_pct: Some(0.03),
            stop_loss_pct: Some(0.05),
            adopt_inventory: false,
            allow_reversal: true,
            refill_after_partial_tp: false,
        }),
        target: Some(OwnedTargetV1 {
            value: 0.2,
            basis: TargetBasisV1::Weight,
            limit_offset_pct: None,
        }),
    };
    assert!(policy.validate().is_err());
    let mut accepted = policy;
    accepted.protection.as_mut().unwrap().adopt_inventory = true;
    accepted.validate().unwrap();
}

#[test]
fn unrelated_owner_quantity_cannot_be_accepted_as_reconciled() {
    let mut value = book(0.001);
    value.fill(1, 1, 1, 0, 1.0, 100.0, 0.0).unwrap();
    assert!(value.snapshot(1, &[100.0], &[2.0], 0.0).is_err());
    assert!(value.snapshot(1, &[100.0], &[1.0], 1.0).is_err());
}
