use super::{CarrySessionV1, types::*};
use crate::account::native_currency::*;

impl CarrySessionV1 {
    pub(crate) fn process_financial(
        &mut self,
        operation: FinancialOperationV1,
    ) -> FinancialResult<()> {
        self.validate_raw_order_correction(&operation)?;
        use FinancialOperationKindV1 as K;
        if let K::Borrow { account, amount } = operation.kind
            && self
                .state
                .borrow
                .get(&(account, amount.currency))
                .is_some_and(|loan| loan.terms.law.order_quota().is_some())
        {
            return Err(FinancialErrorV1::BorrowCapacity);
        }
        self.validate_financial_dependency(&operation)?;
        if let Some(packet) = self.prepare_modeled_product_correction_v3(&operation, self.mode)? {
            self.commit_prepared_account_effects_v3(
                operation.operation_id,
                operation.economic_at,
                operation.available_at,
                None,
                &packet.operations,
                packet.preview,
            )?;
            self.state = packet.state;
            return Ok(());
        }
        let key = match operation.kind {
            K::Borrow { account, amount }
            | K::Repay { account, amount }
            | K::PayInterest { account, amount }
            | K::CapitalizeInterest { account, amount } => Some((account, amount.currency)),
            K::AccrueInterest { account, amount }
                if self.state.borrow.contains_key(&(account, amount.currency)) =>
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "direct and derived interest require separate interval ownership",
                ));
            }
            _ => None,
        };
        let mut state = self.state.clone();
        self.update_trade_basis(&mut state, &operation)?;
        let mut operations = Vec::new();
        if let Some((account, currency)) = key
            && state.borrow.contains_key(&(account, currency))
        {
            // Accrue the old principal before applying the supplied financial
            // fact. The cursor and both mutations commit as one transaction.
            let event = CarryEventV1 {
                event_id: operation.operation_id,
                source_id: 0,
                source_sequence: 0,
                economic_at: operation.economic_at,
                available_at: operation.available_at,
                received_at: operation.available_at,
                microstep: 0,
                revision: operation.revision,
                causes: vec![],
                fees: vec![],
                action: CarryActionV1::Accrue {
                    account,
                    currency,
                    capitalize: false,
                },
            };
            self.accrue_into(&event, &mut state, account, currency, &mut operations)?;
            if let K::Borrow { amount, .. } = operation.kind
                && self.mode == FinancialAdmissionV1::ModelProposal
            {
                let loan = &state.borrow[&(account, currency)];
                if loan.recalled
                    || add(self.balance(account, currency)?.principal, amount.count)?
                        > loan.terms.capacity
                {
                    return Err(FinancialErrorV1::BorrowCapacity);
                }
            }
        }
        let (source, economic, available) = (
            operation.operation_id,
            operation.economic_at,
            operation.available_at,
        );
        operations.push(operation);
        if matches!(
            operations.last().map(|op| &op.kind),
            Some(K::Correction { .. })
        ) && let Some(view) = self.correction_account()?
        {
            let preview = view.preview_batch(&operations, self.mode, FinancialFaultV1::None)?;
            let local = self.local_correction_preview(&view, preview)?;
            self.commit_prepared_account_effects_v3(
                source,
                economic,
                available,
                None,
                &operations,
                local,
            )?;
        } else {
            self.commit_account_effects(source, economic, available, None, &operations)?;
        }
        self.bind_corrected_product_trade_basis(&mut state, &operations, None);
        self.state = state;
        Ok(())
    }
}
