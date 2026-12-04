//! Independent review reproductions; native quantities are cent counts.
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::account::{carry::*, native_currency::*};
use std::{collections::BTreeMap, sync::Arc};
const DAY: i64 = 86_400_000_000_000;
fn event(i: u64, time: i64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: 1000 + i,
        source_id: 1,
        source_sequence: i,
        economic_at: time,
        available_at: time,
        received_at: time,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action,
    }
}
fn op(id: u64, time: i64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        economic_at: time,
        available_at: time,
        causation_id: None,
        correlation_id: 0,
        definition_revision: 0,
        revision: 0,
        fees: vec![],
        reservation: None,
        kind,
    }
}
fn amount(c: u16, n: i64) -> ResourceAmountV1 {
    ResourceAmountV1 {
        currency: CurrencyId(c),
        count: n,
    }
}
fn session(
    cash: i64,
    debt: i64,
    units: i64,
    operations: Vec<FinancialOperationV1>,
    events: Vec<CarryEventV1>,
) -> CarrySessionV1 {
    let spec = NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 100_000,
    };
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![AccountId(0), AccountId(1)],
        currencies: vec![spec.clone(), spec],
        instruments: vec![],
        maximum_operations: 1000,
    });
    let opening = FinancialStateV1 {
        balances: BTreeMap::from([
            (
                (AccountId(0), CurrencyId(0)),
                NativeBalanceV1 {
                    available: cash,
                    principal: debt,
                    ..Default::default()
                },
            ),
            (
                (AccountId(0), CurrencyId(1)),
                NativeBalanceV1 {
                    available: units,
                    ..Default::default()
                },
            ),
        ]),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    };
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan,
        opening,
        operations,
        admission: FinancialAdmissionV1::RecordedFact,
        retention: FinancialRetentionV1::Audit,
        valuation: FinancialValuationFrameV1 {
            as_of: 3 * DAY,
            reporting_currency: CurrencyId(0),
            fx_to_reporting: vec![
                Some(FinancialPriceV1 {
                    value: 1.0,
                    economic_at: 0,
                    available_at: 0,
                    revision: 0,
                    maximum_age_ns: 365 * DAY
                });
                2
            ],
            instrument_marks: vec![],
            collateral_haircuts: vec![1.0; 2],
            locked_collateral_eligible: vec![false; 2],
            profile_revision: 0,
        },
    };
    CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 1000,
            max_events_per_timestamp: 32,
            max_microstep: 8,
        },
    )
    .unwrap()
}
fn terms() -> CarryEventV1 {
    event(
        0,
        0,
        CarryActionV1::BorrowTerms {
            account: AccountId(0),
            currency: CurrencyId(0),
            terms: BorrowTermsV1 {
                rate: "0.001".parse().unwrap(),
                law: RateLawV1::PerPeriod,
                period_ns: DAY,
                free_count: 0,
                capacity: 100_000,
                grace_until: 0,
                available_at: 0,
                maximum_age_ns: 365 * DAY,
                minimum_accrual_count: 0,
            },
        },
    )
}
fn accrue(i: u64, day: i64) -> CarryEventV1 {
    event(
        i,
        day * DAY,
        CarryActionV1::Accrue {
            account: AccountId(0),
            currency: CurrencyId(0),
            capitalize: false,
        },
    )
}

#[test]
fn combined_transfer_and_income_claims_cannot_share_receivable_backing() {
    let mut s = session(
        10000,
        0,
        0,
        vec![op(
            1,
            3,
            FinancialOperationKindV1::SettleReceivable {
                account: AccountId(0),
                amount: amount(0, 5000),
            },
        )],
        vec![
            event(
                0,
                1,
                CarryActionV1::TransferRequest {
                    from: AccountId(0),
                    to: AccountId(1),
                    currency: CurrencyId(0),
                    count: 5000,
                },
            ),
            event(
                1,
                2,
                CarryActionV1::YieldAccrual {
                    holder: AccountId(0),
                    asset: CurrencyId(0),
                    recipient: AccountId(0),
                    reward: CurrencyId(0),
                    per_unit: "1".parse().unwrap(),
                    include_locked: false,
                    include_reserved: false,
                },
            ),
        ],
    );
    assert!(
        s.advance_through(3).is_err(),
        "all100 receivable units have owners; generic payment must reject"
    );
    let b = s.account().state().balances[&(AccountId(0), CurrencyId(0))];
    assert_eq!((b.available, b.receivable), (5000, 10000));
}

#[test]
fn direct_financial_borrow_accrues_old_principal_before_new_principal() {
    let mut s = session(
        15000,
        10000,
        0,
        vec![op(
            1,
            DAY,
            FinancialOperationKindV1::Borrow {
                account: AccountId(0),
                amount: amount(0, 10000),
            },
        )],
        vec![terms(), accrue(1, 2)],
    );
    s.advance_through(2 * DAY).unwrap();
    let b = s.account().state().balances[&(AccountId(0), CurrencyId(0))];
    assert_eq!((b.available, b.principal, b.interest), (25000, 20000, 30));
}

#[test]
fn late_yield_cannot_substitute_later_inventory_for_entitlement() {
    let mut entitlement = event(
        0,
        10,
        CarryActionV1::YieldAccrual {
            holder: AccountId(0),
            asset: CurrencyId(1),
            recipient: AccountId(0),
            reward: CurrencyId(1),
            per_unit: "0.1".parse().unwrap(),
            include_locked: false,
            include_reserved: false,
        },
    );
    entitlement.available_at = 20;
    entitlement.received_at = 20;
    let mut s = session(
        10000,
        0,
        1000,
        vec![op(
            1,
            15,
            FinancialOperationKindV1::SpotFill {
                account: AccountId(0),
                base: CurrencyId(1),
                quote: CurrencyId(0),
                base_count: 1000,
                price: "1".parse().unwrap(),
            },
        )],
        vec![entitlement],
    );
    assert!(
        s.advance_through(20).is_err(),
        "late derived entitlement needs a qualified vintage, not current units"
    );
    let b = s.account().state().balances[&(AccountId(0), CurrencyId(1))];
    assert_eq!((b.available, b.receivable), (2000, 0));
}

#[test]
fn financial_fact_can_reference_a_committed_carry_event_as_its_cause() {
    let mut withdrawal = op(
        1,
        3,
        FinancialOperationKindV1::Capital {
            from: Some(AccountId(0)),
            to: None,
            amount: amount(0, 500),
        },
    );
    withdrawal.causation_id = Some(1001);
    let mut s = session(
        0,
        0,
        1000,
        vec![withdrawal],
        vec![
            event(
                0,
                1,
                CarryActionV1::YieldAccrual {
                    holder: AccountId(0),
                    asset: CurrencyId(1),
                    recipient: AccountId(0),
                    reward: CurrencyId(0),
                    per_unit: "1".parse().unwrap(),
                    include_locked: false,
                    include_reserved: false,
                },
            ),
            event(
                1,
                2,
                CarryActionV1::ClaimPayment {
                    claim: 1000,
                    count: 1000,
                },
            ),
        ],
    );
    s.advance_through(3).unwrap();
    assert_eq!(
        s.account().state().balances[&(AccountId(0), CurrencyId(0))].available,
        500
    );
}

#[test]
fn readonly_account_and_joint_checkpoint_keep_clock_and_interest_aligned() {
    let mut s = session(
        15000,
        10000,
        0,
        vec![],
        vec![terms(), accrue(1, 1), accrue(2, 2)],
    );
    s.advance_through(DAY).unwrap();
    let mut restored = s.checkpoint().unwrap();
    s.advance_through(2 * DAY).unwrap();
    restored.advance_through(2 * DAY).unwrap();
    assert_eq!(
        s.account().state().balances[&(AccountId(0), CurrencyId(0))].interest,
        20
    );
    assert_eq!(s.account().state(), restored.account().state());
}

#[test]
fn direct_repay_payment_and_capitalization_split_the_derived_interval() {
    use FinancialOperationKindV1 as K;
    for (kind, expected) in [
        (
            K::Repay {
                account: AccountId(0),
                amount: amount(0, 5000),
            },
            (10000, 5000, 15),
        ),
        (
            K::PayInterest {
                account: AccountId(0),
                amount: amount(0, 10),
            },
            (14990, 10000, 10),
        ),
        (
            K::CapitalizeInterest {
                account: AccountId(0),
                amount: amount(0, 10),
            },
            (15000, 10010, 10),
        ),
    ] {
        let mut s = session(
            15000,
            10000,
            0,
            vec![op(1, DAY, kind)],
            vec![terms(), accrue(1, 2)],
        );
        s.advance_through(2 * DAY).unwrap();
        let b = s.account().state().balances[&(AccountId(0), CurrencyId(0))];
        assert_eq!((b.available, b.principal, b.interest), expected);
    }
}

#[test]
fn direct_interest_cannot_double_charge_an_owned_interval() {
    let mut s = session(
        15000,
        10000,
        0,
        vec![op(
            1,
            DAY,
            FinancialOperationKindV1::AccrueInterest {
                account: AccountId(0),
                amount: amount(0, 10),
            },
        )],
        vec![terms(), accrue(1, 2)],
    );
    assert!(s.advance_through(2 * DAY).is_err());
    assert_eq!(
        s.account().state().balances[&(AccountId(0), CurrencyId(0))].interest,
        0
    );
    assert_eq!(
        s.carry_state().borrow[&(AccountId(0), CurrencyId(0))].accrued_through,
        0
    );
    assert!(s.checkpoint().is_err());
}

#[test]
fn failed_direct_repay_does_not_commit_accrual_or_cursor() {
    let mut s = session(
        15000,
        10000,
        0,
        vec![op(
            1,
            DAY,
            FinancialOperationKindV1::Repay {
                account: AccountId(0),
                amount: amount(0, 20000),
            },
        )],
        vec![terms(), accrue(1, 2)],
    );
    assert!(s.advance_through(2 * DAY).is_err());
    assert_eq!(
        s.account().state().balances[&(AccountId(0), CurrencyId(0))].interest,
        0
    );
    assert_eq!(
        s.carry_state().borrow[&(AccountId(0), CurrencyId(0))].accrued_through,
        0
    );
}

#[test]
fn direct_locked_inventory_mutations_cannot_spend_redemption_owned_custody() {
    use FinancialOperationKindV1 as K;
    for kind in [
        K::Unlock {
            account: AccountId(0),
            amount: amount(1, 1000),
        },
        K::InventoryTransform {
            account: AccountId(0),
            currency: CurrencyId(1),
            available_delta: 1000,
            locked_delta: -1000,
        },
        K::AssetConversion {
            account: AccountId(0),
            input: amount(1, 1000),
            output: amount(0, 1000),
            from_locked: true,
            to_receivable: false,
        },
    ] {
        let mut s = session(
            0,
            0,
            1000,
            vec![op(1, 2, kind)],
            vec![event(
                0,
                1,
                CarryActionV1::RedeemRequest {
                    account: AccountId(0),
                    asset: CurrencyId(1),
                    output: CurrencyId(0),
                    count: 1000,
                    ratio: "1".parse().unwrap(),
                    expires_at: 10,
                    capacity: 1000,
                    minimum: 1,
                },
            )],
        );
        assert!(s.advance_through(2).is_err());
        assert_eq!(
            s.account().state().balances[&(AccountId(0), CurrencyId(1))].locked,
            1000
        );
        assert_eq!(s.carry_state().redemptions[&1000].locked, 1000);
    }
}
