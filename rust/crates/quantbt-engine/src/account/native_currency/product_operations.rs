use super::{transaction::FinancialJournalV1, *};
use crate::account::positions::{PositionDelta, preview_position_delta};
use quantbt_domain::enums::Side;

pub(crate) fn product_position_delta(
    product: FinancialProductV1,
    old_qty: f64,
    old_basis: f64,
    signed_qty: f64,
    price: f64,
    multiplier: f64,
) -> PositionDelta {
    let mut delta = preview_position_delta(
        old_qty,
        old_basis,
        if signed_qty > 0.0 {
            Side::Buy
        } else {
            Side::Sell
        },
        signed_qty.abs(),
        price,
        multiplier,
    );
    if product == FinancialProductV1::Inverse {
        if old_qty != 0.0 && old_qty.signum() == signed_qty.signum() {
            delta.new_avg_entry =
                delta.new_qty.abs() / (old_qty.abs() / old_basis + signed_qty.abs() / price);
        }
        delta.realized_pnl = if delta.closed_qty == 0.0 {
            0.0
        } else {
            delta.closed_qty * old_qty.signum() * multiplier * (1.0 / old_basis - 1.0 / price)
        };
        delta.notional_delta = signed_qty * multiplier;
    }
    delta
}

impl FinancialAccountV1 {
    pub(crate) fn stage_product_settlement(
        &self,
        journal: &mut FinancialJournalV1,
        op: &FinancialOperationV1,
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<()> {
        let FinancialOperationKindV1::PositionSettlement {
            account,
            instrument,
            price,
            payout,
            close,
            pending,
        } = op.kind
        else {
            return Err(FinancialErrorV1::InvalidInput(
                "product settlement operation",
            ));
        };
        let key =
            self.position_key_for_posting(journal, account, instrument, PositionSideV1::Net)?;
        self.validate_key((account, payout.currency))?;
        let old = journal
            .positions
            .get(&key)
            .or_else(|| self.state.positions.get(&key))
            .copied()
            .unwrap_or_default();
        let definition = &self.plan.instruments[instrument.0 as usize];
        let basis = decimal_float(price)?;
        if (!close
            && (!definition.accepts_price(basis)
                || definition.product == FinancialProductV1::Premium))
            || (old.lots == 0
                && payout.count != 0
                && !journal.settlement_reprice_keys.contains(&key))
        {
            return Err(FinancialErrorV1::InvalidInput("settlement basis/quantity"));
        }
        if pending {
            if payout.count > 0 {
                journal.change(
                    self,
                    op,
                    (account, payout.currency),
                    BalanceBucketV1::Receivable,
                    payout.count,
                )?;
            }
            if payout.count < 0 {
                journal.change(
                    self,
                    op,
                    (account, payout.currency),
                    BalanceBucketV1::Payable,
                    negate(payout.count)?,
                )?;
            }
        } else if payout.count < 0 {
            self.spend(
                journal,
                op,
                account,
                ResourceAmountV1 {
                    currency: payout.currency,
                    count: negate(payout.count)?,
                },
                mode,
                false,
            )?;
        } else {
            journal.change(
                self,
                op,
                (account, payout.currency),
                BalanceBucketV1::Available,
                payout.count,
            )?;
        }
        let premium_cost = if close && definition.product == FinancialProductV1::Premium {
            match self.staged_basis(journal, key)? {
                Some(basis) => basis.cost_count(
                    definition,
                    &self.plan.currencies[definition.settlement.0 as usize],
                    old.lots,
                )?,
                None => 0,
            }
        } else {
            0
        };
        let realized = add(
            if payout.currency == definition.settlement {
                payout.count
            } else {
                0
            },
            negate(premium_cost)?,
        )?;
        let after = FinancialPositionV1 {
            lots: if close { 0 } else { old.lots },
            average_entry: if close || old.lots == 0 { 0.0 } else { basis },
            realized_native_count: add(old.realized_native_count, realized)?,
        };
        journal.positions.insert(key, after);
        let basis = CostBasisV1::after_fill(None, definition.product, 0, after.lots, price)?;
        journal.bases.insert(key, basis);
        if journal.retention == FinancialRetentionV1::Audit {
            journal.position_postings.push(PositionPostingV1 {
                operation_id: op.operation_id,
                source_event_id: op.source_event_id,
                economic_at: op.economic_at,
                available_at: op.available_at,
                key,
                before: old,
                after,
            });
        }
        Ok(())
    }
}
