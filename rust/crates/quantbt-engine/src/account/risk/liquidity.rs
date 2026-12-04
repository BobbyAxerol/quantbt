use super::{
    types::*,
    validation::{current_price, finite, invalid},
};
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeSet;

pub(super) fn validate_ladder(
    account: &FinancialAccountV1,
    ladder: &[LiquidityPointV1],
) -> FinancialResult<()> {
    let mut keys = BTreeSet::new();
    for point in ladder {
        let key = (point.account, point.currency);
        account.validate_key(key)?;
        let b = account
            .state
            .balances
            .get(&key)
            .copied()
            .unwrap_or_default();
        if !keys.insert(key)
            || point.available != b.available
            || point.reserved != b.reserved
            || point.locked != b.locked
            || point.receivable != b.receivable
            || point.principal != b.principal
            || point.interest != b.interest
        {
            return invalid("risk carry ladder is not the current financial snapshot");
        }
    }
    Ok(())
}

pub(super) fn currency_liquidity(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    physical: AccountId,
) -> FinancialResult<Vec<RiskCurrencyLiquidityV1>> {
    let horizons = if request.horizons.is_empty() {
        vec![request.frame.as_of]
    } else {
        request.horizons.clone()
    };
    let mut rows = Vec::new();
    for index in 0..account.plan.currencies.len() {
        let currency = quantbt_domain::ids::CurrencyId(index as u16);
        let key = (physical, currency);
        let b = account
            .state
            .balances
            .get(&key)
            .copied()
            .unwrap_or_default();
        let recalled = ladder
            .iter()
            .any(|p| (p.account, p.currency) == key && p.recalled)
            && (b.principal > 0 || b.interest > 0);
        let mut source_items: Vec<_> = request
            .obligations
            .iter()
            .filter(|o| (o.account, o.currency) == key)
            .collect();
        source_items.sort_by_key(|o| (o.due_at, o.obligation_id));
        for &horizon in &horizons {
            let mut due = 0_i128;
            let mut payable_left = i128::from(b.payable);
            let mut recall_left = i128::from(b.principal) + i128::from(b.interest);
            for item in &source_items {
                let allocated = match item.kind {
                    RiskObligationKindV1::ExternalOutflow => i128::from(item.count),
                    RiskObligationKindV1::Payable => {
                        let count = payable_left.min(i128::from(item.count));
                        payable_left -= count;
                        count
                    }
                    RiskObligationKindV1::BorrowRecall => {
                        if recalled {
                            0
                        } else {
                            let count = recall_left.min(i128::from(item.count));
                            recall_left -= count;
                            count
                        }
                    }
                };
                if item.due_at <= horizon {
                    due += allocated;
                }
            }
            // Source-tagged amounts replace generic amounts; recall is current
            // principal plus accrued interest, never the ladder's old shortfall.
            due += payable_left;
            if recalled {
                due += i128::from(b.principal) + i128::from(b.interest);
            }
            let liquidity = i128::from(b.available) - due;
            let shortfall = (-liquidity).max(0);
            let shortfall_count =
                i64::try_from(shortfall).map_err(|_| FinancialErrorV1::Overflow)?;
            let fx = current_price(request.frame.fx_to_reporting[index], request.frame.as_of);
            let shortfall_risk_value = if shortfall_count == 0 {
                Some(0.0)
            } else {
                fx.map(|fx| {
                    native_float(&account.plan.currencies[index], shortfall_count)
                        .and_then(|amount| finite(amount * fx))
                })
                .transpose()?
            };
            rows.push(RiskCurrencyLiquidityV1 {
                account: physical,
                currency,
                horizon,
                available_count: b.available,
                reserved_count: b.reserved,
                locked_count: b.locked,
                eligible_settled_inflow_count: 0,
                due_outflow_count: i64::try_from(due).map_err(|_| FinancialErrorV1::Overflow)?,
                liquidity_count: i64::try_from(liquidity)
                    .map_err(|_| FinancialErrorV1::Overflow)?,
                shortfall_count,
                shortfall_risk_value,
                recalled,
                settlement_pending: b.receivable > 0 || b.payable > 0,
            });
        }
    }
    Ok(rows)
}

pub(super) fn total_shortfall(rows: &[RiskCurrencyLiquidityV1]) -> FinancialResult<Option<f64>> {
    // A ladder is cumulative: use the worst horizon per currency, not its sum.
    let mut currencies = std::collections::BTreeMap::new();
    for row in rows {
        let Some(value) = row.shortfall_risk_value else {
            return Ok(None);
        };
        let worst = currencies.entry(row.currency).or_insert(0.0_f64);
        *worst = worst.max(value);
    }
    finite(currencies.values().sum()).map(Some)
}
