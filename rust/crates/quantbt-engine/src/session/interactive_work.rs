//! Physical interactive execution, deliberately not a metric-calendar probe.

use super::FullSession;

pub const INTERACTIVE_WORK_SCHEMA_V1: &str = "quantbt.session.physical_work.v1";

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct InteractiveWorkSnapshotV1 {
    pub schema: &'static str,
    pub request_fingerprint: [u8; 32],
    pub status: &'static str,
    pub account_starts: Option<u64>,
    pub execution_attempts: Option<u64>,
    pub successful_attempts: Option<u64>,
    pub committed_steps: Option<u64>,
    pub commands: Option<u64>,
    pub committed_fills: Option<u64>,
    pub pending_fills: Option<u64>,
    pub last_committed_bar: Option<usize>,
    pub transaction_active: bool,
    pub uncertain_step: bool,
    pub physical_capture_complete: bool,
}

pub(super) struct InteractiveExecutionWorkV1 {
    value: InteractiveWorkSnapshotV1,
    step_active: bool,
}

fn add(value: &mut Option<u64>, amount: u64) {
    *value = value.and_then(|previous| previous.checked_add(amount));
}

impl InteractiveExecutionWorkV1 {
    fn new(request_fingerprint: [u8; 32]) -> Self {
        Self {
            value: InteractiveWorkSnapshotV1 {
                schema: INTERACTIVE_WORK_SCHEMA_V1,
                request_fingerprint,
                status: "ACTIVE",
                account_starts: Some(0),
                execution_attempts: Some(0),
                successful_attempts: Some(0),
                committed_steps: Some(0),
                commands: Some(0),
                committed_fills: Some(0),
                pending_fills: Some(0),
                last_committed_bar: None,
                transaction_active: false,
                uncertain_step: false,
                physical_capture_complete: false,
            },
            step_active: false,
        }
    }

    fn active(&self) -> bool {
        self.value.status == "ACTIVE"
    }

    fn enter(&mut self) {
        if self.active() {
            self.step_active = true;
            self.value.account_starts = Some(1);
            add(&mut self.value.execution_attempts, 1);
        }
    }

    fn command(&mut self) {
        if self.step_active {
            add(&mut self.value.commands, 1);
        }
    }

    fn fills(&mut self, count: u64) {
        if self.step_active {
            if self.value.transaction_active {
                add(&mut self.value.pending_fills, count);
            } else {
                add(&mut self.value.committed_fills, count);
            }
        }
    }

    fn completed(&mut self, bar: usize, succeeded: bool) {
        if !self.step_active {
            return;
        }
        self.step_active = false;
        if succeeded {
            add(&mut self.value.successful_attempts, 1);
            if !self.value.transaction_active {
                add(&mut self.value.committed_steps, 1);
                self.value.last_committed_bar = Some(bar);
            }
        } else {
            self.value.uncertain_step = true;
        }
    }

    fn begin_transaction(&mut self) {
        if self.active() {
            self.value.transaction_active = true;
            self.value.pending_fills = Some(0);
        }
    }

    fn discard_tentative(&mut self, remains_active: bool) {
        if self.active() {
            self.value.pending_fills = Some(0);
            self.value.transaction_active = remains_active;
        }
    }

    fn commit_transaction(&mut self, bar: usize) {
        if self.active() {
            self.value.committed_fills = match self.value.pending_fills {
                Some(count) => self
                    .value
                    .committed_fills
                    .and_then(|old| old.checked_add(count)),
                None => None,
            };
            self.value.pending_fills = Some(0);
            self.value.transaction_active = false;
            add(&mut self.value.committed_steps, 1);
            self.value.last_committed_bar = Some(bar);
        }
    }

    fn finish(&mut self, succeeded: bool) -> Result<InteractiveWorkSnapshotV1, String> {
        if !self.active() {
            return Err("interactive physical work is already finished; reset required".to_owned());
        }
        if self.step_active || (succeeded && self.value.transaction_active) {
            return Err(
                "interactive physical work cannot finish successfully with pending execution"
                    .to_owned(),
            );
        }
        self.value.status = if succeeded { "COMPLETE" } else { "FAILED" };
        self.value.physical_capture_complete = !self.value.uncertain_step
            && !self.value.transaction_active
            && [
                self.value.account_starts,
                self.value.execution_attempts,
                self.value.successful_attempts,
                self.value.committed_steps,
                self.value.commands,
                self.value.committed_fills,
                self.value.pending_fills,
            ]
            .iter()
            .all(Option::is_some);
        Ok(self.value.clone())
    }
}

impl FullSession {
    pub fn start_interactive_execution_work(
        &mut self,
        fingerprint: [u8; 32],
    ) -> Result<(), String> {
        self.ensure_no_bar_transaction()?;
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if self.interactive_work.is_some()
            || self.execution_work.is_some()
            || self.last_bar.is_some()
            || self.terminal_capture.is_some()
            || self.liquidated
            || self.orders_len() != 0
            || self.equity != self.initial_capital
            || self.positions.iter().any(|v| *v != 0.0)
        {
            return Err(
                "interactive physical work requires a pristine independent session".to_owned(),
            );
        }
        self.interactive_work = Some(InteractiveExecutionWorkV1::new(fingerprint));
        Ok(())
    }

    #[must_use]
    pub fn interactive_execution_work_snapshot(&self) -> Option<InteractiveWorkSnapshotV1> {
        self.interactive_work
            .as_ref()
            .map(|work| work.value.clone())
    }

    pub fn finish_interactive_execution_work(
        &mut self,
        succeeded: bool,
    ) -> Result<InteractiveWorkSnapshotV1, String> {
        if succeeded {
            self.runtime
                .ensure_ready()
                .map_err(|error| error.to_string())?;
        }
        self.interactive_work
            .as_mut()
            .ok_or_else(|| "interactive physical work was not started".to_owned())?
            .finish(succeeded)
    }

    pub(super) fn enter_interactive_work(&mut self) {
        if let Some(work) = &mut self.interactive_work {
            work.enter();
        }
    }

    pub(super) fn complete_interactive_work(&mut self, bar: usize, succeeded: bool) {
        if let Some(work) = &mut self.interactive_work {
            work.completed(bar, succeeded);
        }
    }

    pub(super) fn interactive_work_command(&mut self) {
        if let Some(work) = &mut self.interactive_work {
            work.command();
        }
    }

    pub(super) fn interactive_work_fills(&mut self, count: u64) {
        if let Some(work) = &mut self.interactive_work {
            work.fills(count);
        }
    }

    pub(super) fn begin_interactive_work_transaction(&mut self) {
        if let Some(work) = &mut self.interactive_work {
            work.begin_transaction();
        }
    }

    pub(super) fn discard_interactive_work_transaction(&mut self, remains_active: bool) {
        if let Some(work) = &mut self.interactive_work {
            work.discard_tentative(remains_active);
        }
    }

    pub(super) fn commit_interactive_work_transaction(&mut self, bar: usize) {
        if let Some(work) = &mut self.interactive_work {
            work.commit_transaction(bar);
        }
    }
}

#[cfg(test)]
#[path = "interactive_work_tests.rs"]
mod tests;
