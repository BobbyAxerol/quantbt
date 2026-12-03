//! Borrowed per-call cancellation predicates; never cached account/order state.

use std::collections::BTreeSet;

use quantbt_domain::cancel_creator_scope::CancelCreatorScopeV1;

use super::*;

impl FullSession {
    #[allow(clippy::too_many_arguments)]
    pub fn step_with_cancel_creator_scopes_retaining_commit(
        &mut self,
        bar: usize,
        codes: &[i64],
        values: &[f64],
        expiry: &[i64],
        command_count: usize,
        output_mask: u8,
        materialize_rows: bool,
        buffers: &mut StepBuffers,
        scopes: &CancelCreatorScopeV1,
    ) -> Result<(FullStepResult, Option<String>), String> {
        self.step_with_expiry_buffers_retaining_commit(
            bar,
            codes,
            values,
            CommandExpiryV1::Legacy(expiry),
            command_count,
            output_mask,
            materialize_rows,
            buffers,
            Some(scopes),
        )
    }

    pub(super) fn validate_cancel_creator_scope_step(
        &self,
        codes: &[i64],
        scopes: Option<&CancelCreatorScopeV1>,
    ) -> Result<(), String> {
        let Some(scopes) = scopes else { return Ok(()) };
        if self.chronology.is_none() {
            return Err("cancel creator scopes require the chronological owner".to_owned());
        }
        let (rows, _) = codes.as_chunks::<CODE_WIDTH>();
        if !rows
            .iter()
            .any(|row| scopes.creators_for(row[12]).is_some())
        {
            return Ok(());
        }
        let mut identities = BTreeSet::new();
        for (_, order) in self.orders.iter() {
            if order.status == STATUS_PENDING
                && (order.active || order.waiting_parent)
                && u32::try_from(order.command_index).is_ok()
                && !identities.insert(order.command_index)
            {
                return Err("scoped cancellation requires unique live creator indices".to_owned());
            }
        }
        for row in rows {
            if u32::try_from(row[12]).is_err() || !identities.insert(row[12]) {
                return Err(
                    "scoped cancellation source indices must be unique and exact".to_owned(),
                );
            }
            if scopes.creators_for(row[12]).is_some() && row[0] != ACTION_CANCEL_ALL {
                return Err("cancel creator scope must name a CANCEL_ALL command".to_owned());
            }
        }
        Ok(())
    }
}
