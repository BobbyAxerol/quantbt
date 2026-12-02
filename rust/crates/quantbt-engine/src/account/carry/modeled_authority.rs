//! Source authority for one atomic correction, separate from supplied payouts.
use super::*;
use crate::account::{native_currency::*, products::*};
use crate::orders::execution_v1::OrderActionV1;

impl CarrySessionV1 {
    pub(crate) fn modeled_correction_authority_v3(
        &self,
        op: &FinancialOperationV1,
    ) -> FinancialResult<Option<u64>> {
        if !matches!(op.kind, FinancialOperationKindV1::Correction { .. }) {
            return Ok(None);
        }
        let matching: Vec<_> = self.economic.values().filter(|event|
            matches!(event.action, CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 { correction_operation_id })
                if correction_operation_id == op.operation_id)).collect();
        if matching.is_empty() {
            return Ok(None);
        }
        if matching.len() != 1 {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let event = matching[0];
        let grouped = op
            .causation_id
            .and_then(|cause| self.economic.get(&cause))
            .is_some_and(|source| {
                let CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs)) =
                    &source.action
                else {
                    return false;
                };
                if !self.account.external_cause_completed_v3(source.event_id) {
                    return false;
                }
                let mut original = op.clone();
                original.causation_id = Some(event.event_id);
                legs.iter()
                    .flat_map(|leg| &leg.members)
                    .any(|member| member.operation == original)
            });
        if event.available_at != op.available_at
            || (op.causation_id != Some(event.event_id) && !grouped)
            || !event.fees.is_empty()
            || event.revision != 0
            || !self.account.external_cause_completed_v3(event.event_id)
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok(Some(event.event_id))
    }

    pub(crate) fn validate_modeled_authorization_v3(
        &self,
        event: &CarryEventV1,
        correction: u64,
    ) -> FinancialResult<()> {
        if !event.fees.is_empty() || event.revision != 0 {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let matches: Vec<_> = self.economic.values().filter(|v|
            matches!(v.action, CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 { correction_operation_id })
                if correction_operation_id == correction)).collect();
        if matches.len() != 1 || matches[0] != event {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        let op = self
            .financial
            .get(&correction)
            .or_else(|| {
                self.economic
                    .values()
                    .find_map(|source| match &source.action {
                        CarryActionV1::Order(OrderActionV1::ObservedReport {
                            operation: Some(op),
                            ..
                        }) if op.operation_id == correction => Some(op),
                        CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs)) => legs
                            .iter()
                            .flat_map(|leg| &leg.members)
                            .map(|member| &member.operation)
                            .find(|op| op.operation_id == correction),
                        _ => None,
                    })
            })
            .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
        if !matches!(op.kind, FinancialOperationKindV1::Correction { .. })
            || op.causation_id != Some(event.event_id)
            || op.available_at != event.available_at
            || self.account.applied.contains_key(&correction)
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        Ok(())
    }
}
