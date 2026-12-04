use super::*;

pub(super) const ACCOUNT: AccountId = AccountId(7);
pub(super) const BASE: CurrencyId = CurrencyId(0);
pub(super) const QUOTE: CurrencyId = CurrencyId(1);
pub(super) const THIRD: CurrencyId = CurrencyId(2);

pub(super) fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

pub(super) fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(decimal(value)).unwrap()
}

pub(super) fn plan() -> FinancialPlanV1 {
    FinancialPlanV1 {
        accounts: vec![ACCOUNT],
        currencies: ["0.001", "0.01", "0.001"]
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

pub(super) fn binding() -> OrderInstrumentBindingV1 {
    OrderInstrumentBindingV1 {
        symbol: 42,
        definition_revision: 9,
        kind: OrderInstrumentKindV1::Spot {
            base: BASE,
            quote: QUOTE,
        },
        price_quantum: quantum("0.01"),
        quantity_quantum: quantum("0.01"),
        minimum_lots: 1,
        maximum_lots: 100_000,
        minimum_quote_notional_count: 0,
        lower_price_ticks: None,
        upper_price_ticks: None,
        maker_fees: vec![],
        taker_fees: vec![],
    }
}

pub(super) fn fee(currency: CurrencyId, basis: OrderFeeBasisV1, rate: &str) -> OrderFeeRuleV1 {
    OrderFeeRuleV1 {
        currency: u32::from(currency.0),
        basis,
        rate: decimal(rate),
        minimum_count: 0,
    }
}

pub(super) fn account(
    plan: &FinancialPlanV1,
    balances: &[(CurrencyId, i64)],
) -> FinancialAccountV1 {
    FinancialAccountV1::new(
        Arc::new(plan.clone()),
        FinancialStateV1 {
            balances: balances
                .iter()
                .map(|&(currency, available)| {
                    (
                        (ACCOUNT, currency),
                        NativeBalanceV1 {
                            available,
                            ..Default::default()
                        },
                    )
                })
                .collect(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}

pub(super) fn available(account: &FinancialAccountV1, currency: CurrencyId) -> i64 {
    account
        .state()
        .balances
        .get(&(ACCOUNT, currency))
        .copied()
        .unwrap_or_default()
        .available
}

pub(super) fn operation(
    binding: &OrderInstrumentBindingV1,
    plan: &FinancialPlanV1,
    lots: i64,
    role: OrderLiquidityRoleV1,
) -> FinancialOperationV1 {
    fill_operation(binding, role, plan, ACCOUNT, lots, 1000, 80, 10).unwrap()
}
