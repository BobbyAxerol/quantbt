//! Read-only economic projection. It cannot be used to commit or reserve money.
use super::*;
use std::collections::BTreeMap;

pub(crate) struct FinancialObservedViewV1 {
    account: FinancialAccountV1,
}
impl FinancialObservedViewV1 {
    pub(crate) fn new(
        plan: SharedFinancialPlanV1,
        snapshot: FinancialStateV1,
        as_of: i64,
    ) -> FinancialResult<Self> {
        let empty = FinancialStateV1 {
            balances: BTreeMap::new(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        };
        let mut account = FinancialAccountV1::new(plan, empty, FinancialRetentionV1::Score)?;
        // Aggregate received reserve/claim facts do not contain token indexes.
        // Never fabricate tokens or reclassify reserved cash as available.
        for (&key, balance) in &snapshot.balances {
            account.validate_key(key)?;
            if [
                balance.reserved,
                balance.locked,
                balance.principal,
                balance.interest,
                balance.receivable,
                balance.payable,
            ]
            .iter()
            .any(|v| *v < 0)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "incomplete received economic projection",
                ));
            }
        }
        account.validate_position_book(&snapshot)?;
        account.state = snapshot;
        account.last_available_at = Some(as_of);
        Ok(Self { account })
    }
    pub(crate) fn factor_risk(
        &self,
        frame: &FinancialValuationFrameV1,
        request: &crate::account::products::risk::ProductRiskRequestV1,
        account: quantbt_domain::ids::AccountId,
    ) -> FinancialResult<crate::account::products::risk::ProductRiskOutputV1> {
        crate::account::products::risk::evaluate_account_product_risk_v1(
            &self.account,
            frame,
            request,
            account,
        )
    }
    pub(crate) fn nav(&self, frame: &FinancialValuationFrameV1) -> FinancialResult<Option<f64>> {
        Ok(self.account.full_valuation(frame)?.nav)
    }

    pub(crate) fn actual_risk(
        &self,
        request: &crate::account::risk::RiskRequestV1,
        recalls: &std::collections::BTreeSet<BalanceKeyV1>,
    ) -> FinancialResult<crate::account::risk::RiskSnapshotV1> {
        if !request.commitments.is_empty() || request.planner.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "received risk view cannot preview financial actions",
            ));
        }
        let mut ladder = Vec::new();
        for (&(account, currency), b) in &self.account.state.balances {
            if recalls.contains(&(account, currency)) {
                ladder.push(crate::account::carry::LiquidityPointV1 {
                    account,
                    currency,
                    available: b.available,
                    reserved: b.reserved,
                    locked: b.locked,
                    receivable: b.receivable,
                    principal: b.principal,
                    interest: b.interest,
                    recalled: true,
                    due_shortfall: 0,
                    borrow_terms: None,
                });
            }
        }
        Ok(crate::account::risk::assess_risk_v1(&self.account, request, &ladder)?.actual)
    }
}
#[cfg(test)]
#[path = "observed_view_tests.rs"]
mod tests;
