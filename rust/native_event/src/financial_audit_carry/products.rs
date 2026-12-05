//! Current carry dependencies and their nested product-state projection.
use super::*;

fn optional_f(value: Option<f64>) -> Cell {
    value.map_or(Cell::Null, F)
}

pub(super) fn index_state(
    sections: &mut [Section],
    state: &CarryStateV1,
    pending_order_quota: &std::collections::BTreeMap<
        quantbt_engine::account::native_currency::BalanceKeyV1,
        i64,
    >,
) {
    // Native BTree ordering is retained; no IDs are inferred from array offsets.
    let CarryStateV1 {
        products,
        borrow,
        entitlements,
        funding_payments,
        claims,
        redemptions,
        withdrawals,
        estimates,
        share_ratios,
    } = state;
    for (&(account, currency), value) in borrow {
        let BorrowStateV1 {
            terms,
            accrued_through,
            recalled,
        } = value;
        let BorrowTermsV1 {
            rate,
            law,
            period_ns,
            free_count,
            capacity,
            grace_until,
            available_at,
            maximum_age_ns,
            minimum_accrual_count,
        } = terms;
        let mut fields = vec![
            ("account", U(u64::from(account.0))),
            ("currency", U(u64::from(currency.0))),
            ("rate", D(rate.to_string())),
            (
                "law",
                T(match law {
                    RateLawV1::PerPeriod => "PerPeriod",
                    RateLawV1::NominalApr => "NominalApr",
                    RateLawV1::EffectiveApy => "EffectiveApy",
                    RateLawV1::OrderQuotaPerPeriod { .. } => "OrderQuotaPerPeriod",
                }),
            ),
            ("period_ns", S(*period_ns)),
            ("free_count", S(*free_count)),
            ("capacity", S(*capacity)),
            ("grace_until", S(*grace_until)),
            ("available_at", S(*available_at)),
            ("maximum_age_ns", S(*maximum_age_ns)),
            ("minimum_accrual_count", S(*minimum_accrual_count)),
            ("accrued_through", S(*accrued_through)),
            ("recalled", B(*recalled)),
        ];
        if let RateLawV1::OrderQuotaPerPeriod { digest, quantum } = law {
            fields.push((
                "order_quota_policy_sha256",
                D(crate::financial_stream::hex(digest)),
            ));
            fields.push(("order_quota_currency_quantum", D(quantum.to_string())));
            fields.push((
                "pending_order_quota_count",
                optional_s(pending_order_quota.get(&(account, currency)).copied()),
            ));
        }
        push(sections, "carry.borrow", fields);
    }
    for (&entitlement_id, value) in entitlements {
        let FundingEntitlementV1 {
            account,
            instrument,
            lots,
            requested_lots,
            reference,
            paid,
        } = value;
        let (_, instrument, side) =
            quantbt_engine::account::native_currency::split_position_key_v1((
                *account,
                *instrument,
            ))
            .expect("native funding state contains a validated position key");
        let mut fields = vec![
            ("entitlement_id", U(entitlement_id)),
            ("account", U(u64::from(account.0))),
            ("instrument", U(u64::from(instrument.0))),
            ("lots", S(*lots)),
            ("requested_lots", S(*requested_lots)),
            ("reference", D(reference.to_string())),
            ("paid", B(*paid)),
        ];
        if let Some(side) = crate::financial_audit_account::hedge_audit_side(side) {
            fields.push(("position_side", Cell::Tag(side)));
        }
        push(sections, "carry.entitlements", fields);
    }
    for (&payment_id, value) in funding_payments {
        let FundingPaymentStateV1 {
            entitlement,
            amount,
            revision,
        } = value;
        push(
            sections,
            "carry.funding_payments",
            vec![
                ("payment_id", U(payment_id)),
                ("entitlement", U(*entitlement)),
                ("amount", S(*amount)),
                ("revision", U(u64::from(*revision))),
            ],
        );
    }
    for (&claim_id, value) in claims {
        let IncomeClaimV1 {
            account,
            currency,
            remaining,
        } = value;
        push(
            sections,
            "carry.claims",
            vec![
                ("claim_id", U(claim_id)),
                ("account", U(u64::from(account.0))),
                ("currency", U(u64::from(currency.0))),
                ("remaining", S(*remaining)),
            ],
        );
    }
    for (&request_id, value) in redemptions {
        let RedemptionV1 {
            account,
            asset,
            output,
            ratio,
            expires_at,
            minimum,
            requested,
            locked,
            pending,
            paid,
            capacity_remaining,
            canceled,
        } = value;
        push(
            sections,
            "carry.redemptions",
            vec![
                ("request_id", U(request_id)),
                ("account", U(u64::from(account.0))),
                ("asset", U(u64::from(asset.0))),
                ("output", U(u64::from(output.0))),
                ("ratio", D(ratio.to_string())),
                ("expires_at", S(*expires_at)),
                ("minimum", S(*minimum)),
                ("requested", S(*requested)),
                ("locked", S(*locked)),
                ("pending", S(*pending)),
                ("paid", S(*paid)),
                ("capacity_remaining", S(*capacity_remaining)),
                ("canceled", B(*canceled)),
            ],
        );
    }
    for (&(account, currency), &enabled) in withdrawals {
        push(
            sections,
            "carry.withdrawals",
            vec![
                ("account", U(u64::from(account.0))),
                ("currency", U(u64::from(currency.0))),
                ("enabled", B(enabled)),
            ],
        );
    }
    for (&(account, instrument), (at, rate)) in estimates {
        push(
            sections,
            "carry.estimates",
            vec![
                ("account", U(u64::from(account.0))),
                ("instrument", U(u64::from(instrument.0))),
                ("at", S(*at)),
                ("rate", D(rate.to_string())),
            ],
        );
    }
    for (&asset, (underlying, ratio, at, revision)) in share_ratios {
        push(
            sections,
            "carry.share_ratios",
            vec![
                ("asset", U(u64::from(asset.0))),
                ("underlying", U(u64::from(underlying.0))),
                ("ratio", D(ratio.to_string())),
                ("at", S(*at)),
                ("revision", U(u64::from(*revision))),
            ],
        );
    }
    index_products(sections, products);
}

fn index_products(sections: &mut [Section], products: &ProductStateV1) {
    let ProductStateV1 {
        managed,
        profiles,
        fixings,
        claims,
        closed,
        halted,
        trade_basis,
        position_changed_at,
        risk,
        risk_event,
    } = products;
    push(
        sections,
        "carry.products",
        vec![
            ("risk_present", B(risk.is_some())),
            ("risk_event_id", optional_u(risk_event.map(|v| v.0))),
            ("risk_event_at", optional_s(risk_event.map(|v| v.1))),
        ],
    );
    for instrument in managed {
        push(
            sections,
            "carry.products.managed",
            vec![("instrument", U(u64::from(instrument.0)))],
        );
    }
    for (&key, value) in profiles {
        let ProductProfileV1 {
            instrument,
            kind,
            quote,
            settlement,
            strike,
            last_trade,
            fixing_start,
            fixing_end,
            expires_at,
            earliest_payment,
            allow_early_termination,
        } = value;
        push(
            sections,
            "carry.products.profiles",
            vec![
                ("key_instrument", U(u64::from(key.0))),
                ("instrument", U(u64::from(instrument.0))),
                ("kind", T(product_kind(*kind))),
                ("quote", U(u64::from(quote.0))),
                ("settlement", U(u64::from(settlement.0))),
                ("strike", D(strike.to_string())),
                ("last_trade", S(*last_trade)),
                ("fixing_start", S(*fixing_start)),
                ("fixing_end", S(*fixing_end)),
                ("expires_at", S(*expires_at)),
                ("earliest_payment", S(*earliest_payment)),
                ("allow_early_termination", B(*allow_early_termination)),
            ],
        );
    }
    for (&fixing_id, value) in fixings {
        let ProductFixingV1 {
            instrument,
            value,
            final_fixing,
            economic_at,
            available_at,
        } = value;
        push(
            sections,
            "carry.products.fixings",
            vec![
                ("fixing_id", U(fixing_id)),
                ("instrument", U(u64::from(instrument.0))),
                ("value", D(value.to_string())),
                ("final_fixing", B(*final_fixing)),
                ("economic_at", S(*economic_at)),
                ("available_at", S(*available_at)),
            ],
        );
    }
    for (&claim_id, value) in claims {
        let ProductClaimV1 {
            account,
            instrument,
            currency,
            remaining,
            amount,
            earliest_payment,
            revision,
        } = value;
        push(
            sections,
            "carry.products.claims",
            vec![
                ("claim_id", U(claim_id)),
                ("account", U(u64::from(account.0))),
                ("instrument", U(u64::from(instrument.0))),
                ("currency", U(u64::from(currency.0))),
                ("remaining", S(*remaining)),
                ("amount", S(*amount)),
                ("earliest_payment", S(*earliest_payment)),
                ("revision", U(u64::from(*revision))),
            ],
        );
    }
    for &(account, instrument) in closed {
        push(
            sections,
            "carry.products.closed",
            vec![
                ("account", U(u64::from(account.0))),
                ("instrument", U(u64::from(instrument.0))),
            ],
        );
    }
    for instrument in halted {
        push(
            sections,
            "carry.products.halted",
            vec![("instrument", U(u64::from(instrument.0)))],
        );
    }
    for (&(account, instrument), &value) in trade_basis {
        push(
            sections,
            "carry.products.trade_basis",
            vec![
                ("account", U(u64::from(account.0))),
                ("instrument", U(u64::from(instrument.0))),
                ("value", F(value)),
            ],
        );
    }
    for (&(account, instrument), &at) in position_changed_at {
        push(
            sections,
            "carry.products.position_changed_at",
            vec![
                ("account", U(u64::from(account.0))),
                ("instrument", U(u64::from(instrument.0))),
                ("at", S(at)),
            ],
        );
    }
    if let Some(risk::ProductRiskOutputV1 {
        base_nav,
        factors,
        scenarios,
    }) = risk
    {
        push(
            sections,
            "carry.products.risk",
            vec![("base_nav", optional_f(*base_nav))],
        );
        for (ordinal, value) in factors.iter().enumerate() {
            let risk::ProductFactorResultV1 {
                factor_id,
                unit,
                delta,
                gamma,
                status,
            } = value;
            push(
                sections,
                "carry.products.risk_factors",
                vec![
                    ("ordinal", I(ordinal)),
                    ("factor_id", U(*factor_id)),
                    ("unit", U(u64::from(*unit))),
                    ("delta", optional_f(*delta)),
                    ("gamma", optional_f(*gamma)),
                    ("status", U(u64::from(*status))),
                ],
            );
        }
        for (ordinal, &(scenario_id, nav)) in scenarios.iter().enumerate() {
            push(
                sections,
                "carry.products.risk_scenarios",
                vec![
                    ("ordinal", I(ordinal)),
                    ("scenario_id", U(scenario_id)),
                    ("nav", optional_f(nav)),
                ],
            );
        }
    }
}

pub(super) fn product_kind(kind: ProductKindV1) -> &'static str {
    match kind {
        ProductKindV1::LinearFuture => "LinearFuture",
        ProductKindV1::InverseFuture => "InverseFuture",
        ProductKindV1::PremiumCall => "PremiumCall",
        ProductKindV1::PremiumPut => "PremiumPut",
        ProductKindV1::FuturesCall => "FuturesCall",
        ProductKindV1::FuturesPut => "FuturesPut",
        ProductKindV1::InverseCall => "InverseCall",
        ProductKindV1::InversePut => "InversePut",
        ProductKindV1::InverseFuturesCall => "InverseFuturesCall",
        ProductKindV1::InverseFuturesPut => "InverseFuturesPut",
    }
}
