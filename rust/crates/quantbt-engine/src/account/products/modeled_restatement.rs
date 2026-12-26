//! Product metadata composes an existing native correction and claim journal.
use super::*;
use crate::account::{carry::*, native_currency::*};
use std::collections::{BTreeMap, BTreeSet};

pub(crate) struct ModeledCorrectionPacketV3 {
    pub preview: FinancialPreviewV1,
    pub state: CarryStateV1,
    pub operations: Vec<FinancialOperationV1>,
}

impl CarrySessionV1 {
    pub(crate) fn prepare_modeled_product_correction_v3(
        &self,
        op: &FinancialOperationV1,
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<Option<ModeledCorrectionPacketV3>> {
        if self.modeled_correction_authority_v3(op)?.is_none() {
            return Ok(None);
        }
        let key = self.modeled_product_position(op)?;
        let inherited = self.correction_account()?;
        let account = inherited.as_ref().unwrap_or(&self.account);
        let preview =
            account.preview_modeled_correction_v3(op, key, mode, FinancialFaultV1::None)?;
        let (preview, state, tail) =
            self.reprice_modeled_claims(account, preview, &BTreeMap::from([(key, op)]), mode)?;
        let preview = self.local_correction_preview(account, preview)?;
        let mut operations = vec![op.clone()];
        operations.extend(tail);
        Ok(Some(ModeledCorrectionPacketV3 {
            preview,
            state,
            operations,
        }))
    }

    pub(crate) fn prepare_modeled_product_correction_group_v3(
        &self,
        corrections: &[FinancialOperationV1],
        reservations: &[FinancialOperationV1],
    ) -> FinancialResult<Option<(FinancialPreviewV1, CarryStateV1)>> {
        let mut owners = BTreeMap::new();
        for op in corrections {
            if self.modeled_correction_authority_v3(op)?.is_some() {
                // The last authorized member for a physical position names
                // the claim tail. Every fill root remains linked to the batch.
                owners.insert(self.modeled_product_position(op)?, op);
            }
        }
        if owners.is_empty() {
            return Ok(None);
        }
        let inherited = self.correction_account()?;
        let account = inherited.as_ref().unwrap_or(&self.account);
        let preview = account
            .preview_modeled_correction_group_v3(corrections, owners.keys().copied().collect())?;
        let (preview, state, _) = self.reprice_modeled_claims(
            account,
            preview,
            &owners,
            FinancialAdmissionV1::RecordedFact,
        )?;
        let preview = account.extend_modeled_group_reservations_v3(preview, reservations)?;
        let preview = self.local_correction_preview(account, preview)?;
        Ok(Some((preview, state)))
    }

    fn modeled_product_position(
        &self,
        operation: &FinancialOperationV1,
    ) -> FinancialResult<PositionKeyV1> {
        let FinancialOperationKindV1::Correction { replacement, .. } = &operation.kind else {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        };
        let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            ..
        } = replacement.kind
        else {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        };
        let p = self
            .state
            .products
            .profiles
            .get(&instrument)
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        if !self.state.products.managed.contains(&instrument)
            || replacement.economic_at >= p.last_trade
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok((account, instrument))
    }

    fn reprice_modeled_claims(
        &self,
        account: &FinancialAccountV1,
        preview: FinancialPreviewV1,
        owners: &BTreeMap<PositionKeyV1, &FinancialOperationV1>,
        mode: FinancialAdmissionV1,
    ) -> FinancialResult<(FinancialPreviewV1, CarryStateV1, Vec<FinancialOperationV1>)> {
        let positions = account.modeled_settlement_positions_v3(&preview)?;
        if positions.is_empty() {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let mut state = self.state.clone();
        // The original economic ordering remains in the native position replay.
        for key in owners.keys() {
            state.products.trade_basis.insert(
                *key,
                account
                    .opening
                    .positions
                    .get(key)
                    .map_or(0.0, |position| position.average_entry),
            );
        }
        for (fill, before) in account.modeled_fill_positions_v3(&preview)? {
            if let FinancialOperationKindV1::PositionFill {
                account,
                instrument,
                ..
            } = fill.kind
                && owners.contains_key(&(account, instrument))
            {
                self.update_trade_basis_from_position(&mut state, fill, *before)?;
            }
        }
        for key in owners.keys() {
            if let Some(&at) = self.state.products.position_changed_at.get(key) {
                state.products.position_changed_at.insert(*key, at);
            } else {
                state.products.position_changed_at.remove(key);
            }
        }
        let mut ordinal = account.next_modeled_claim_ordinal_v3()?;
        let mut tail = Vec::with_capacity(positions.len());
        let mut revised_owners = BTreeSet::new();
        for (root_id, before, basis) in positions {
            let root = account
                .applied
                .get(root_id)
                .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
            let FinancialOperationKindV1::PositionSettlement {
                account: physical,
                instrument,
                price,
                payout,
                close,
                ..
            } = root.kind
            else {
                return Err(FinancialErrorV1::UnsupportedCorrection);
            };
            let key = (physical, instrument);
            let op = owners
                .get(&key)
                .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
            let p = self
                .state
                .products
                .profiles
                .get(&instrument)
                .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
            revised_owners.insert(key);
            let settlement = root.correlation_id;
            if let std::collections::btree_map::Entry::Vacant(entry) =
                state.products.claims.entry(settlement)
            {
                let dormant = self
                    .dormant_product_claims()
                    .and_then(|rows| rows.get(&settlement))
                    .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
                entry.insert(dormant.clone());
            }
            let claim = state
                .products
                .claims
                .get_mut(&settlement)
                .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
            if (claim.account, claim.instrument, claim.currency)
                != (physical, instrument, payout.currency)
                || account.product_settlement_origin_v2(settlement) != Some(root)
                || claim.revision
                    != account
                        .product_claim_total_revision_v3(settlement)
                        .unwrap_or(root.revision)
            {
                // Includes ambiguous legacy append-cash adjustments.
                return Err(FinancialErrorV1::UnsupportedCorrection);
            }
            let retained_supplied_total = account.has_product_claim_revision_v2(settlement);
            let total = if retained_supplied_total {
                claim.amount
            } else {
                payoff::settlement_count(
                    &self.account.plan.instruments[instrument.0 as usize],
                    p,
                    before.lots,
                    basis.as_ref(),
                    price,
                    close,
                    self.spec(payout.currency)?,
                )?
            };
            let paid = i128::from(claim.amount) - i128::from(claim.remaining);
            let remaining =
                i64::try_from(i128::from(total) - paid).map_err(|_| FinancialErrorV1::Overflow)?;
            let id = CARRY_OPERATION_BASE
                .checked_add(ordinal.checked_mul(16).ok_or(FinancialErrorV1::Capacity)?)
                .and_then(|id| id.checked_add(15))
                .filter(|id| *id <= i64::MAX as u64)
                .ok_or(FinancialErrorV1::Capacity)?;
            ordinal = ordinal.checked_add(1).ok_or(FinancialErrorV1::Capacity)?;
            let revision = claim
                .revision
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
            tail.push(FinancialOperationV1 {
                operation_id: id,
                source_event_id: id,
                causation_id: Some(op.operation_id),
                correlation_id: settlement,
                economic_at: op.available_at,
                available_at: op.available_at,
                definition_revision: 0,
                revision,
                fees: vec![],
                reservation: None,
                kind: FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                    account: physical,
                    instrument,
                    settlement_operation_id: *root_id,
                    settlement_id: settlement,
                    currency: claim.currency,
                    previous_total: claim.amount,
                    revised_total: total,
                    previous_remaining: claim.remaining,
                    revised_remaining: remaining,
                    retained_supplied_total,
                },
            });
            claim.amount = total;
            claim.remaining = remaining;
            claim.revision = revision;
        }
        if revised_owners.len() != owners.len() {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let preview = account.extend_modeled_correction_v3(preview, &tail, mode)?;
        Ok((preview, state, tail))
    }
}
