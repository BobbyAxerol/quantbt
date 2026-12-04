use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use quantbt_engine::account::native_currency::*;
use std::{collections::BTreeMap, sync::Arc};

pub(super) const A: AccountId = AccountId(7);
pub(super) const B: AccountId = AccountId(1);
pub(super) const Q: CurrencyId = CurrencyId(0);
pub(super) const O: CurrencyId = CurrencyId(1);
pub(super) const I: InstrumentId = InstrumentId(0);

// Local native fixtures follow engine audit tests, never production defaults.
pub(super) fn account() -> FinancialAccountV1 {
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![A, B],
            currencies: vec![
                NativeCurrencySpecV1 {
                    quantum: DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap(),
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 0,
                },
                NativeCurrencySpecV1 {
                    quantum: DecimalQuantumV1::new("0.000000000000000001".parse().unwrap())
                        .unwrap(),
                    rounding: RoundingMode::Floor,
                    principal_limit: 97,
                },
            ],
            instruments: vec![
                FinancialInstrumentV1 {
                    settlement: Q,
                    quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
                    multiplier: "1".parse().unwrap(),
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                },
                FinancialInstrumentV1 {
                    settlement: O,
                    quantity_quantum: DecimalQuantumV1::new(
                        "0.000000000000000001".parse().unwrap(),
                    )
                    .unwrap(),
                    multiplier: "123.000000000000000001".parse().unwrap(),
                    product: FinancialProductV1::Premium,
                    price_domain: PriceDomain::Signed,
                },
            ],
            maximum_operations: 128,
        }),
        FinancialStateV1 {
            balances: BTreeMap::from([
                (
                    (A, Q),
                    NativeBalanceV1 {
                        available: 100_000,
                        reserved: 13,
                        locked: 17,
                        principal: 19,
                        interest: 23,
                        receivable: 29,
                        payable: 31,
                    },
                ),
                (
                    (A, O),
                    NativeBalanceV1 {
                        available: 100,
                        reserved: 7,
                        ..Default::default()
                    },
                ),
            ]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots: 5,
                    average_entry: 100.0,
                    realized_native_count: 37,
                },
            )]),
            reservations: BTreeMap::from([(
                u64::MAX,
                FinancialReservationV1 {
                    id: u64::MAX,
                    account: A,
                    parent_id: (1 << 53) + 1,
                    package_id: u64::MAX - 1,
                    remaining: vec![amount(Q, 13), amount(O, 7)],
                },
            )]),
            transfer_claims: BTreeMap::from([(
                u64::MAX - 2,
                FinancialTransferClaimV1 {
                    claim_id: u64::MAX - 2,
                    from: A,
                    to: B,
                    amount: amount(Q, 11),
                },
            )]),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}

pub(super) fn amount(currency: CurrencyId, count: i64) -> ResourceAmountV1 {
    ResourceAmountV1 { currency, count }
}

pub(super) fn operation(id: u64, at: i64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: u64::MAX - 1,
        economic_at: at,
        available_at: at,
        definition_revision: u64::MAX,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}

pub(super) fn apply(owner: &mut FinancialAccountV1, operations: &[FinancialOperationV1]) {
    owner
        .apply(
            operations,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
}

pub(super) fn capture(owner: &FinancialAccountV1) -> Arc<FinancialAuditSnapshotV1> {
    match owner
        .capture_audit_snapshot(
            100,
            FinancialAuditBudgetV1::new(512, 1024, 256, 4096).unwrap(),
        )
        .unwrap()
    {
        FinancialAuditCaptureV1::Complete(snapshot) => Arc::new(snapshot),
        FinancialAuditCaptureV1::Omitted { .. } => panic!("fixture must retain audit facts"),
    }
}

pub(super) fn fixture() -> (FinancialAccountV1, Arc<FinancialAuditSnapshotV1>) {
    let mut owner = account();
    let mut fill = operation(
        u64::MAX,
        10,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots: -2,
            price: "110".parse().unwrap(),
        },
    );
    fill.source_event_id = (1 << 53) + 1;
    fill.fees.push(FinancialFeeV1 {
        currency: Q,
        count: 3,
        source_id: u64::MAX,
    });
    apply(
        &mut owner,
        &[
            fill,
            operation(
                2,
                20,
                FinancialOperationKindV1::Capital {
                    from: None,
                    to: Some(A),
                    amount: amount(Q, 43),
                },
            ),
        ],
    );
    let snapshot = capture(&owner);
    (owner, snapshot)
}
