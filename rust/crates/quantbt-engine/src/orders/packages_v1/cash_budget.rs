//! Virtual package cash ceilings over the existing physical account.
use super::PackageSpecV1;
use crate::account::native_currency::{FinancialErrorV1, FinancialResult};
use quantbt_domain::ids::{AccountId, CurrencyId};
use std::collections::BTreeSet;

pub const PACKAGE_SETUP_EVENT_ID: u64 = (1 << 56) + (1 << 52);

#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct PackageCashBudgetV1 {
    pub scope_id: u64,
    pub account: AccountId,
    pub currency: CurrencyId,
    pub maximum_count: i64,
    pub package_ids: Vec<u64>,
}

pub fn validate_package_cash_budgets(
    specs: &[PackageSpecV1],
    budgets: &[PackageCashBudgetV1],
    currencies: usize,
) -> FinancialResult<()> {
    if budgets.is_empty() || budgets.len() > 64 {
        return Err(FinancialErrorV1::InvalidInput("package cash budget count"));
    }
    let mut scopes = BTreeSet::new();
    for budget in budgets {
        if budget.scope_id == 0
            || !scopes.insert(budget.scope_id)
            || budget.maximum_count <= 0
            || usize::from(budget.currency.0) >= currencies
            || budget.package_ids.is_empty()
            || budget.package_ids.len() > 64
        {
            return Err(FinancialErrorV1::InvalidInput("package cash budget scope"));
        }
        let mut ids = BTreeSet::new();
        for &id in &budget.package_ids {
            if !ids.insert(id)
                || !specs.iter().any(|spec| {
                    spec.package_id == id
                        && spec.account == budget.account
                        && !spec.policy.uses_atomic_execution()
                })
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "cash budget requires a modeled non-atomic package in the same account",
                ));
            }
        }
    }
    Ok(())
}
