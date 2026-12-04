//! One actual fee authority: consume available operation receipts first, then
//! declared input-side budgets. Zero cash PnL is not a receipt.
use super::{
    transaction::{FinancialAccountV1, FinancialJournalV1},
    types::*,
};
use quantbt_domain::ids::{AccountId, CurrencyId};
use std::collections::{BTreeMap, BTreeSet};

impl FinancialAccountV1 {
    pub(super) fn stage_fees(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        physical: AccountId,
        mode: FinancialAdmissionV1,
        credits: &mut BTreeMap<CurrencyId, i64>,
    ) -> FinancialResult<()> {
        let mut seen = BTreeSet::new();
        for fee in &op.fees {
            if !seen.insert(fee.source_id) {
                return Err(FinancialErrorV1::InvalidInput("duplicate fee source"));
            }
            self.validate_key((physical, fee.currency))?;
            if fee.count >= 0 {
                let credit = credits.get(&fee.currency).copied().unwrap_or(0);
                let received = credit.min(fee.count);
                if received > 0 {
                    self.spend(
                        journal,
                        op,
                        physical,
                        ResourceAmountV1 {
                            currency: fee.currency,
                            count: received,
                        },
                        mode,
                        true,
                    )?;
                    credits.insert(fee.currency, credit - received);
                }
                self.spend(
                    journal,
                    op,
                    physical,
                    ResourceAmountV1 {
                        currency: fee.currency,
                        count: fee.count - received,
                    },
                    mode,
                    false,
                )?;
            } else {
                let rebate = negate(fee.count)?;
                journal.change(
                    self,
                    op,
                    (physical, fee.currency),
                    BalanceBucketV1::Available,
                    rebate,
                )?;
                credits.insert(
                    fee.currency,
                    add(credits.get(&fee.currency).copied().unwrap_or(0), rebate)?,
                );
            }
        }
        Ok(())
    }
}
