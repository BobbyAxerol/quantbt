//! Exact UTC expiry transport and bounded chronological audit over FullSession.

use quantbt_domain::chronological_commands::ChronologicalCommandTapeV1;

use super::chronology::{
    ChronologicalCommandDispositionV1, ChronologicalOrderTransitionV1, ChronologyRecordV1,
};
use super::*;

#[derive(Clone, Copy)]
pub(super) enum CommandExpiryV1<'a> {
    Legacy(&'a [i64]),
    Exact(&'a [Option<i64>]),
}

impl CommandExpiryV1<'_> {
    pub(super) fn len(self) -> usize {
        match self {
            Self::Legacy(values) => values.len(),
            Self::Exact(values) => values.len(),
        }
    }

    pub(super) fn at(self, index: usize) -> CommandExpiryValueV1 {
        match self {
            Self::Legacy(values) => CommandExpiryValueV1::Legacy(values[index]),
            Self::Exact(values) => CommandExpiryValueV1::Exact(values[index]),
        }
    }
}

#[derive(Clone, Copy)]
pub(super) enum CommandExpiryValueV1 {
    Legacy(i64),
    Exact(Option<i64>),
}

impl CommandExpiryValueV1 {
    pub(super) fn exact_ns(self) -> Option<i64> {
        match self {
            Self::Legacy(-1) => None,
            Self::Legacy(value) => Some(value),
            Self::Exact(value) => value,
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct ChronologicalBarAuditV1 {
    pub bar: usize,
    /// Offsets inside these records refer to this bar's canonical event/fill slice.
    pub records: Vec<ChronologyRecordV1>,
    pub commands: Vec<ChronologicalCommandDispositionV1>,
    pub orders: Vec<ChronologicalOrderTransitionV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ChronologicalAuditV1 {
    /// Separate bound for this sidecar; each bar header and fact consumes a row.
    pub retention: AuditRetentionV1,
    pub bars: Vec<ChronologicalBarAuditV1>,
}

impl ChronologicalAuditV1 {
    pub(super) fn new(limit: usize) -> Self {
        Self {
            retention: AuditRetentionV1::new(limit),
            bars: Vec::new(),
        }
    }

    pub(super) fn append(&mut self, session: &FullSession, bar: usize) {
        let keep_bar = self.retention.retain_next();
        let mut output = keep_bar.then(|| ChronologicalBarAuditV1 {
            bar,
            records: Vec::new(),
            commands: Vec::new(),
            orders: Vec::new(),
        });
        for fact in session.chronological_records() {
            if self.retention.retain_next() {
                if let Some(output) = &mut output {
                    output.records.push(fact.clone());
                }
            }
        }
        for fact in session.chronological_command_dispositions().unwrap_or(&[]) {
            if self.retention.retain_next() {
                if let Some(output) = &mut output {
                    output.commands.push(fact.clone());
                }
            }
        }
        for fact in session.chronological_order_journal().unwrap_or(&[]) {
            if self.retention.retain_next() {
                if let Some(output) = &mut output {
                    output.orders.push(fact.clone());
                }
            }
        }
        if let Some(output) = output {
            self.bars.push(output);
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct NativeChronologicalOutputV1 {
    pub accounting: NativeExecutionOutputV1,
    pub chronology: Option<ChronologicalAuditV1>,
}

impl NativeChronologicalOutputV1 {
    /// Non-audit profiles do not claim trace completeness. Audit requires both
    /// the canonical fill/event sink and the chronological sidecar to be whole.
    #[must_use]
    pub fn audit_complete(&self) -> Option<bool> {
        match &self.accounting {
            NativeExecutionOutputV1::Audit(output) => Some(
                !output.detail_retention.truncated()
                    && self
                        .chronology
                        .as_ref()
                        .is_some_and(|trace| !trace.retention.truncated()),
            ),
            _ => None,
        }
    }
}

impl FullSession {
    /// Submit exact UTC expiries, including -1ns, without the raw ABI sentinel.
    #[allow(clippy::too_many_arguments)]
    pub fn step_chronological_typed_with_buffers(
        &mut self,
        bar: usize,
        commands: &[OrderCommandV5],
        expiry_ns: &[Option<i64>],
        output_mask: u8,
        materialize_rows: bool,
        buffers: &mut StepBuffers,
        scratch: &mut TypedCommandScratch,
    ) -> Result<FullStepResult, String> {
        self.step_chronological_typed_with_scopes_buffers(
            bar,
            commands,
            expiry_ns,
            output_mask,
            materialize_rows,
            buffers,
            scratch,
            None,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub fn step_chronological_typed_with_scopes_buffers(
        &mut self,
        bar: usize,
        commands: &[OrderCommandV5],
        expiry_ns: &[Option<i64>],
        output_mask: u8,
        materialize_rows: bool,
        buffers: &mut StepBuffers,
        scratch: &mut TypedCommandScratch,
        cancel_scopes: Option<&CancelCreatorScopeV1>,
    ) -> Result<FullStepResult, String> {
        if self.chronology.is_none()
            || commands.len() != expiry_ns.len()
            || commands.iter().any(|command| command.expire_bar.is_some())
        {
            return Err(
                "typed chronology requires an exact-expiry tape and configured owner".to_owned(),
            );
        }
        for &expiry in expiry_ns {
            self.validate_chronological_expiry(expiry)?;
        }
        scratch.encode(commands);
        let (step, boundary_error) = self.step_with_expiry_buffers_retaining_commit(
            bar,
            &scratch.codes,
            &scratch.values,
            CommandExpiryV1::Exact(expiry_ns),
            commands.len(),
            output_mask,
            materialize_rows,
            buffers,
            cancel_scopes,
        )?;
        match boundary_error {
            Some(error) => Err(error),
            None => Ok(step),
        }
    }

    pub fn run_chronological_output_with_requirements_v1(
        &mut self,
        tape: &ChronologicalCommandTapeV1,
        requirements: OutputRequirementsV1,
    ) -> Result<NativeChronologicalOutputV1, String> {
        self.run_chronological_collector_v1(tape, requirements, None)
    }

    pub fn run_chronological_output_with_public_event_score_v1(
        &mut self,
        tape: &ChronologicalCommandTapeV1,
        requirements: OutputRequirementsV1,
        preparation: &crate::public_event_score::PublicEventScorePreparationV1,
    ) -> Result<
        (
            NativeChronologicalOutputV1,
            crate::public_event_score::PublicEventScoreOutputV1,
        ),
        String,
    > {
        preparation.validate_source(&self.market, self.market_range())?;
        let policy = preparation.policy();
        let mut reducer = policy.fresh_reducer(self.equity, self.market.n_symbols)?;
        let output = self.run_chronological_collector_v1(tape, requirements, Some(&mut reducer))?;
        let public_score = policy.finish(&mut reducer)?;
        Ok((output, public_score))
    }

    fn run_chronological_collector_v1(
        &mut self,
        tape: &ChronologicalCommandTapeV1,
        requirements: OutputRequirementsV1,
        public_score: Option<&mut crate::legacy_event_score::ReactiveOnlineScoreV1>,
    ) -> Result<NativeChronologicalOutputV1, String> {
        requirements.validate()?;
        self.ensure_no_bar_transaction()?;
        self.ensure_execution_work_run_ready()?;
        self.validate_chronological_contract()?;
        if self.chronology.is_none()
            || tape.bars() != self.n_bars()
            || !tape.commands_at(0).is_empty()
            || self.last_bar.is_some()
        {
            return Err(
                "typed chronology requires a fresh matching owner and empty snapshot commands"
                    .to_owned(),
            );
        }
        // Validate the entire immutable tape before even its first snapshot commits.
        for &expiry in tape.expiry_ns() {
            self.validate_chronological_expiry(expiry)?;
        }
        self.set_chronological_order_views(requirements.retain_detail)?;
        self.set_chronological_order_journal(requirements.retain_detail)?;
        let (accounting, chronology) = self.run_static_output_with_public_score_v1(
            tape.shape_tape(),
            Some(tape),
            requirements,
            public_score,
        )?;
        Ok(NativeChronologicalOutputV1 {
            accounting,
            chronology,
        })
    }
}

#[cfg(test)]
#[path = "chronological_tape_tests.rs"]
mod tests;
