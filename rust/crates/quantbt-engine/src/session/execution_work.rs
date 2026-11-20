//! Optional observations for one typed output invocation, never account state.

use super::{FullSession, FullStepResult, StepBuffers, TypedCommandScratch};
use quantbt_domain::cancel_creator_scope::CancelCreatorScopeV1;
use quantbt_domain::commands::OrderCommandV5;
use quantbt_domain::execution_work::{
    ExecutionWorkProbeV1, ExecutionWorkRouteV1, ExecutionWorkSnapshotV1,
};

impl FullSession {
    /// Attach immediately after resetting the account and before typed output
    /// execution. Interactive/transactional observation is not qualified here.
    pub fn start_execution_work(
        &mut self,
        mut probe: ExecutionWorkProbeV1,
        request_fingerprint: [u8; 32],
    ) -> Result<(), String> {
        if !probe.is_fresh() {
            return Err("execution work requires a fresh invocation probe".to_owned());
        }
        self.ensure_no_bar_transaction()?;
        if self.execution_work.is_some()
            || self.interactive_work.is_some()
            || self.last_bar.is_some()
            || self.terminal_capture.is_some()
            || self.liquidated
            || self.orders_len() != 0
            || self.equity != self.initial_capital
            || self.positions.iter().any(|position| *position != 0.0)
        {
            return Err(
                "execution work requires a reset session without prior execution".to_owned(),
            );
        }
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        probe
            .start(ExecutionWorkRouteV1::GenericExecution, request_fingerprint)
            .map_err(str::to_owned)?;
        probe.record_account_start();
        self.execution_work = Some(probe);
        Ok(())
    }

    /// Transfer the invocation probe without finishing it. The execution owner
    /// must finish according to the whole invocation result, including errors.
    pub fn take_execution_work(&mut self) -> Option<ExecutionWorkProbeV1> {
        self.execution_work_step_active = false;
        self.execution_work.take()
    }

    /// Detached value: later work, reset and probe finishing cannot change it.
    #[must_use]
    pub fn execution_work_snapshot(&self) -> Option<ExecutionWorkSnapshotV1> {
        self.execution_work
            .as_ref()
            .map(ExecutionWorkProbeV1::snapshot)
    }

    pub(super) fn ensure_execution_work_step_allowed(&self) -> Result<(), String> {
        if self.execution_work.is_some() && !self.execution_work_step_active {
            return Err(
                "execution work only supports typed output loops, not interactive steps".to_owned(),
            );
        }
        Ok(())
    }

    pub(super) fn ensure_execution_work_run_ready(&self) -> Result<(), String> {
        if self.interactive_work.is_some() {
            return Err(
                "interactive physical work cannot observe typed metric output loops".to_owned(),
            );
        }
        if self.execution_work.is_some()
            && (self.last_bar.is_some() || self.execution_work_step_active)
        {
            return Err("execution work requires reset before another typed invocation".to_owned());
        }
        Ok(())
    }

    pub(super) fn enter_execution_work_bar(&mut self, bar: usize) {
        if let Some(probe) = self.execution_work.as_mut() {
            probe.enter_scoring_bar(bar);
        }
    }

    pub(super) fn complete_execution_work_bar(&mut self, bar: usize) {
        if let Some(probe) = self.execution_work.as_mut() {
            // Flag the existing frozen bar-zero observation, not an extra bar.
            probe.complete_scoring_bar(bar, bar == 0);
        }
    }

    pub(super) fn record_execution_work_command(&mut self) {
        self.interactive_work_command();
        if self.execution_work_step_active {
            if let Some(probe) = self.execution_work.as_mut() {
                probe.record_commands(1);
            }
        }
    }

    pub(super) fn record_execution_work_fills(&mut self, count: u64) {
        self.interactive_work_fills(count);
        if self.execution_work_step_active {
            if let Some(probe) = self.execution_work.as_mut() {
                probe.record_fills(count);
            }
        }
    }

    pub(super) fn step_typed_output_with_work(
        &mut self,
        bar: usize,
        commands: &[OrderCommandV5],
        output_mask: u8,
        buffers: &mut StepBuffers,
        scratch: &mut TypedCommandScratch,
    ) -> Result<FullStepResult, String> {
        self.execution_work_step_active = self.execution_work.is_some();
        let result =
            self.step_typed_with_buffers(bar, commands, output_mask, false, buffers, scratch);
        self.execution_work_step_active = false;
        result
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn step_chronological_typed_output_with_work(
        &mut self,
        bar: usize,
        commands: &[OrderCommandV5],
        expiry_ns: &[Option<i64>],
        output_mask: u8,
        buffers: &mut StepBuffers,
        scratch: &mut TypedCommandScratch,
        cancel_scopes: Option<&CancelCreatorScopeV1>,
    ) -> Result<FullStepResult, String> {
        self.execution_work_step_active = self.execution_work.is_some();
        let result = self.step_chronological_typed_with_scopes_buffers(
            bar,
            commands,
            expiry_ns,
            output_mask,
            false,
            buffers,
            scratch,
            cancel_scopes,
        );
        self.execution_work_step_active = false;
        result
    }
}
