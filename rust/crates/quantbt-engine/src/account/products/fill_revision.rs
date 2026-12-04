//! Fill revisions retain observed product rights. Before the first settlement,
//! trade basis is the same basis already computed by the account's own preview.
use crate::account::{carry::*, native_currency::*};

impl CarrySessionV1 {
    pub(crate) fn validate_product_fill_revision(
        &self,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        let FinancialOperationKindV1::Correction {
            target,
            replacement,
        } = &operation.kind
        else {
            return Ok(());
        };
        let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            ..
        } = replacement.kind
        else {
            // Independent spot/fee corrections cannot revise a product claim.
            // The account still validates the original/replacement fill scope.
            return Ok(());
        };
        if !self.state.products.managed.contains(&instrument) {
            return Ok(());
        }
        if self.modeled_correction_authority_v3(operation)?.is_some() {
            // The V3 preparer validates every dependent claim and native
            // projection before any account/product mutation can publish.
            return Ok(());
        }
        if self.account.effective_operation_kind_v1(*target) == Some(&replacement.kind) {
            // Only fees/provenance changed. Observed settlement quantities,
            // prices, basis resets and pending/paid claim rights stay identical.
            return Ok(());
        }
        let profile = self
            .state
            .products
            .profiles
            .get(&instrument)
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        if replacement.economic_at >= profile.last_trade
            || self.state.products.closed.contains(&(account, instrument))
            || self.account.has_position_settlement_v1(account, instrument)
            || self
                .state
                .products
                .claims
                .values()
                .any(|claim| (claim.account, claim.instrument) == (account, instrument))
        {
            // A settled/pending claim needs its own dependent revision contract.
            // Never re-price an observed payout or discard outstanding rights.
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok(())
    }

    pub(crate) fn bind_corrected_product_trade_basis(
        &self,
        state: &mut CarryStateV1,
        operations: &[FinancialOperationV1],
        projected: Option<&FinancialEffectsV1>,
    ) {
        for operation in operations {
            let FinancialOperationKindV1::Correction { replacement, .. } = &operation.kind else {
                continue;
            };
            let FinancialOperationKindV1::PositionFill {
                account,
                instrument,
                ..
            } = replacement.kind
            else {
                continue;
            };
            if !state.products.managed.contains(&instrument)
                || self.account.has_position_settlement_v1(account, instrument)
            {
                // A qualified fee-only revision after settlement must retain
                // original trade basis, distinct from current settlement basis.
                continue;
            }
            let key = (account, instrument);
            let position = projected
                .and_then(|effects| {
                    effects
                        .positions
                        .iter()
                        .find(|effect| effect.key == key)
                        .map(|effect| effect.after)
                })
                .or_else(|| self.account.state().positions.get(&key).copied())
                .unwrap_or_default();
            // Preview/account validation has succeeded. No alternate price-PnL,
            // fill, settlement or basis calculation runs here.
            state
                .products
                .trade_basis
                .insert(key, position.average_entry);
        }
    }
}
