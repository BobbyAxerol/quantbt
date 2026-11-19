//! Session-local safety state; never an accounting or order-state authority.

use std::fmt;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::Instant;

use super::FullSession;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RuntimeErrorCodeV1 {
    Canceled,
    Deadline,
    Invariant,
    Panic,
    OutputIncomplete,
    UnsupportedCheckpoint,
    CheckpointMismatch,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeFailureV1 {
    pub code: RuntimeErrorCodeV1,
    pub message: String,
    pub committed_bar: Option<usize>,
}

impl fmt::Display for RuntimeFailureV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{:?}: {} (committed_bar={:?})",
            self.code, self.message, self.committed_bar
        )
    }
}
impl std::error::Error for RuntimeFailureV1 {}

#[derive(Clone, Debug)]
pub struct CancellationHandleV1(Arc<AtomicBool>);

impl CancellationHandleV1 {
    pub fn cancel(&self) {
        self.0.store(true, Ordering::Release);
    }
    #[must_use]
    pub fn requested(&self) -> bool {
        self.0.load(Ordering::Acquire)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeStatusV1 {
    pub epoch: u64,
    pub committed_bar: Option<usize>,
    pub next_bar: usize,
    pub pending_orders: usize,
    pub tentative_bar: Option<usize>,
    /// Mutation failed within this bar; never replay it as a clean boundary.
    pub uncertain_bar: Option<usize>,
    pub failure: Option<RuntimeFailureV1>,
    /// Ready is not a successful full-run/audit certificate.
    pub ready: bool,
}

pub(super) struct SessionRuntimeV1 {
    epoch: u64,
    committed_bar: Option<usize>,
    failure: Option<RuntimeFailureV1>,
    cancellation: CancellationHandleV1,
    deadline: Option<Instant>,
    uncertain_bar: Option<usize>,
    #[cfg(test)]
    interrupt_at_next_commit: bool,
}

impl Default for SessionRuntimeV1 {
    fn default() -> Self {
        Self {
            epoch: 0,
            committed_bar: None,
            failure: None,
            cancellation: CancellationHandleV1(Arc::new(AtomicBool::new(false))),
            deadline: None,
            uncertain_bar: None,
            #[cfg(test)]
            interrupt_at_next_commit: false,
        }
    }
}

impl SessionRuntimeV1 {
    pub(super) fn ensure_ready(&mut self) -> Result<(), RuntimeFailureV1> {
        if let Some(error) = &self.failure {
            return Err(error.clone());
        }
        let reason = if self.cancellation.requested() {
            Some((
                RuntimeErrorCodeV1::Canceled,
                "canceled at a native bar boundary",
            ))
        } else if self.deadline.is_some_and(|end| Instant::now() >= end) {
            Some((
                RuntimeErrorCodeV1::Deadline,
                "deadline at a native bar boundary",
            ))
        } else {
            None
        };
        if let Some((code, message)) = reason {
            self.fail(code, message.to_owned());
            return Err(self.failure.clone().unwrap());
        }
        Ok(())
    }

    pub(super) fn fail(&mut self, code: RuntimeErrorCodeV1, message: String) {
        if self.failure.is_none() {
            self.failure = Some(RuntimeFailureV1 {
                code,
                message,
                committed_bar: self.committed_bar,
            });
        }
    }
    pub(super) fn commit(&mut self, bar: usize) {
        self.committed_bar = Some(bar);
        #[cfg(test)]
        if self.interrupt_at_next_commit {
            self.interrupt_at_next_commit = false;
            self.cancellation.cancel();
        }
    }
    pub(super) fn deadline(&self) -> Option<Instant> {
        self.deadline
    }
    pub(super) fn uncertain(&mut self, bar: usize) {
        self.uncertain_bar = Some(bar);
    }
    pub(super) fn reset(&mut self) {
        // Old tokens belong to the old candidate; they cannot cancel a reuse.
        let epoch = self.epoch.checked_add(1).expect("session epoch exhausted");
        *self = Self {
            epoch,
            ..Self::default()
        };
    }
    pub(super) fn restore_watermark(&mut self, bar: Option<usize>) {
        self.reset();
        self.committed_bar = bar;
    }
}

impl FullSession {
    #[must_use]
    pub fn deadline(&self) -> Option<Instant> {
        self.runtime.deadline()
    }
    #[must_use]
    pub fn cancellation_handle(&self) -> CancellationHandleV1 {
        self.runtime.cancellation.clone()
    }
    pub fn set_deadline(&mut self, deadline: Option<Instant>) {
        self.runtime.deadline = deadline;
    }
    #[must_use]
    pub fn runtime_status(&self) -> RuntimeStatusV1 {
        RuntimeStatusV1 {
            epoch: self.runtime.epoch,
            committed_bar: self.runtime.committed_bar,
            next_bar: self.next_bar(),
            pending_orders: self.orders_len(),
            tentative_bar: self.active_bar_transaction(),
            uncertain_bar: self.runtime.uncertain_bar,
            failure: self.runtime.failure.clone(),
            ready: self.runtime.failure.is_none()
                && !self.runtime.cancellation.requested()
                && !self
                    .runtime
                    .deadline
                    .is_some_and(|end| Instant::now() >= end),
        }
    }
    /// Called by a required sink that failed after execution. Financial facts
    /// remain committed; the caller must retain partial output and not rerun.
    pub fn mark_output_incomplete(&mut self, message: String) -> RuntimeFailureV1 {
        self.runtime
            .fail(RuntimeErrorCodeV1::OutputIncomplete, message);
        self.runtime.failure.clone().unwrap()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{CODE_WIDTH, FullMarketData};

    fn session() -> FullSession {
        let tape = FullMarketData::new(
            vec![0, 1],
            vec![100.; 2],
            vec![100.; 2],
            vec![100.; 2],
            vec![100.; 2],
            vec![100.; 2],
            vec![0.; 2],
            vec![false; 2],
            1,
        )
        .unwrap();
        FullSession::new(
            Arc::new(tape),
            vec![1.],
            vec![1.],
            vec![0.],
            20_000.,
            0.,
            0.,
            false,
        )
        .unwrap()
    }

    #[test]
    fn panic_is_contained_first_failure_retained_and_reset_required() {
        let mut engine = session();
        engine.step(0, &[], &[], &[], 0).unwrap();
        // Inject a broken internal invariant, not a venue business rejection.
        engine.positions.clear();
        assert!(engine.step(1, &[], &[], &[], 0).is_err());
        let status = engine.runtime_status();
        assert_eq!(
            status.failure.as_ref().unwrap().code,
            RuntimeErrorCodeV1::Panic
        );
        assert_eq!(status.committed_bar, Some(0));
        assert_eq!(status.uncertain_bar, Some(1));
        assert!(engine.step(1, &[], &[], &[], 0).is_err());
        assert_eq!(engine.runtime_status(), status);
        engine.reset();
        engine.step(0, &[], &[], &[], 0).unwrap();
        assert!(engine.runtime_status().ready);
    }

    #[test]
    fn ordinary_order_rejection_is_not_an_atomic_batch_or_poison() {
        let mut engine = session();
        engine.step(0, &[], &[], &[], 0).unwrap();
        let mut code = [0; CODE_WIDTH];
        code[2] = 1;
        code[6] = 123;
        code[7] = -1;
        code[8] = -1;
        code[9] = -1;
        code[10] = -1;
        let step = engine.step(1, &code, &[1e9, 0., 0.], &[-1], 1).unwrap();
        assert_eq!(step.rejected_count, 1);
        assert_eq!(engine.positions, vec![0.]);
        assert!(engine.runtime_status().ready);
        assert_eq!(engine.runtime_status().committed_bar, Some(1));
    }

    #[test]
    fn cancel_arriving_during_final_commit_cannot_publish_success() {
        let mut engine = session();
        engine.step(0, &[], &[], &[], 0).unwrap();
        engine.runtime.interrupt_at_next_commit = true;
        assert!(engine.step(1, &[], &[], &[], 0).is_err());
        let status = engine.runtime_status();
        assert_eq!(status.committed_bar, Some(1));
        assert_eq!(status.next_bar, 2);
        assert_eq!(status.failure.unwrap().code, RuntimeErrorCodeV1::Canceled);
        assert_eq!(engine.equity, 20_000.);
    }

    #[test]
    fn retained_commit_output_survives_a_boundary_cancellation() {
        let mut engine = session();
        engine.step(0, &[], &[], &[], 0).unwrap();
        engine.runtime.interrupt_at_next_commit = true;
        let mut buffers = super::super::StepBuffers::default();
        let (step, boundary_error) = engine
            .step_with_buffers_retaining_commit(
                1,
                &[],
                &[],
                &[],
                0,
                super::super::OUTPUT_ALL,
                false,
                &mut buffers,
            )
            .unwrap();
        assert!(boundary_error.unwrap().contains("Canceled"));
        assert_eq!(step.equity, 20_000.0);
        assert_eq!(step.positions, vec![0.0]);
        assert_eq!(engine.runtime_status().committed_bar, Some(1));
        assert_eq!(engine.next_bar(), 2);
        assert!(!engine.runtime_status().ready);
    }

    #[test]
    fn cancel_arriving_during_explicit_commit_does_not_reopen_or_rollback_transaction() {
        let mut engine = session();
        engine.step(0, &[], &[], &[], 0).unwrap();
        engine.begin_bar_transaction(1).unwrap();
        let mut codes = [0; CODE_WIDTH];
        codes[2] = 1;
        codes[6] = 123;
        codes[7..11].fill(-1);
        engine.step(1, &codes, &[1., 0., 0.], &[-1], 1).unwrap();
        engine.runtime.interrupt_at_next_commit = true;
        assert!(engine.commit_bar_transaction().is_err());
        let status = engine.runtime_status();
        assert_eq!(status.committed_bar, Some(1));
        assert_eq!(status.tentative_bar, None);
        assert_eq!(status.failure.unwrap().code, RuntimeErrorCodeV1::Canceled);
        assert_eq!(engine.positions, vec![1.]);
        assert_eq!(engine.equity, 20_000.);
        assert!(engine.abort_bar_transaction().is_err());
    }
}
