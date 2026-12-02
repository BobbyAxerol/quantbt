//! Invocation-local candidate/fold custody shared by the two WFO owners.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};

use quantbt_domain::execution_work::{
    EXECUTION_WORK_SCHEMA_V1, ExecutionWorkProbeV1, ExecutionWorkRouteV1, ExecutionWorkSnapshotV1,
    ExecutionWorkStatusV1,
};

pub const TARGET_WFO_WORK_SCHEMA_V1: &str = "quantbt.target_wfo.actual_work_capture.v1";
pub const SIGNAL_WFO_WORK_SCHEMA_V1: &str = "quantbt.signal_wfo.actual_work_capture.v1";
pub const MAX_TARGET_WFO_WORK_ROWS: usize = 65_536;
static NEXT_WORK_ID: AtomicU64 = AtomicU64::new(1);

pub(crate) fn next_work_id() -> Result<u64, String> {
    NEXT_WORK_ID
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |id| id.checked_add(1))
        .map_err(|_| "target WFO work identity exhausted".to_owned())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TargetWfoWorkIdentityV1 {
    pub runtime_id: u64,
    pub runtime_generation: u64,
    pub plan_fingerprint: [u8; 32],
    pub intent_fingerprint: [u8; 32],
    pub audit: bool,
    pub route: ExecutionWorkRouteV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TargetWfoWorkOutcomeV1 {
    QueuedCanceled,
    DeadlineExceeded,
    ConstructionFailed,
    BudgetExceeded,
    NativeSuccess,
    NativeFailed,
    NativeUnwound,
    NativeAbandoned,
}

impl TargetWfoWorkOutcomeV1 {
    #[must_use]
    pub const fn nonexecution(self) -> bool {
        matches!(
            self,
            Self::QueuedCanceled
                | Self::DeadlineExceeded
                | Self::ConstructionFailed
                | Self::BudgetExceeded
        )
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TargetWfoWorkRowV1 {
    pub input_ordinal: usize,
    pub output_ordinal: Option<usize>,
    pub candidate_id: u64,
    pub fold_id: u32,
    pub scenario_id: u32,
    pub request_fingerprint: Option<[u8; 32]>,
    pub received: bool,
    pub outcome: Option<TargetWfoWorkOutcomeV1>,
    pub native_work: Option<ExecutionWorkSnapshotV1>,
}

impl TargetWfoWorkRowV1 {
    fn complete(&self, identity: &TargetWfoWorkIdentityV1, require_mapping: bool) -> bool {
        if !self.received || (require_mapping && self.output_ordinal.is_none()) {
            return false;
        }
        if self
            .outcome
            .is_some_and(TargetWfoWorkOutcomeV1::nonexecution)
        {
            return self.request_fingerprint.is_none() && self.native_work.is_none();
        }
        self.native_work.as_ref().is_some_and(|probe| {
            probe.capture_complete
                && probe.schema == EXECUTION_WORK_SCHEMA_V1
                && probe.scoring_unit == Some(identity.route.scoring_unit())
                && probe.progress_valid
                && probe.route == Some(identity.route)
                && Some(probe.request_fingerprint) == self.request_fingerprint
                && matches!(
                    (self.outcome, probe.status),
                    (
                        Some(TargetWfoWorkOutcomeV1::NativeSuccess),
                        ExecutionWorkStatusV1::Complete
                    ) | (
                        Some(TargetWfoWorkOutcomeV1::NativeFailed),
                        ExecutionWorkStatusV1::Failed
                    )
                )
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TargetWfoWorkSnapshotV1 {
    pub call_id: u64,
    pub call_status: &'static str,
    pub identity: TargetWfoWorkIdentityV1,
    pub capture_complete: bool,
    pub invalid_reason: Option<&'static str>,
    pub rows: Vec<TargetWfoWorkRowV1>,
}

impl TargetWfoWorkSnapshotV1 {
    #[must_use]
    pub fn received_rows(&self) -> usize {
        self.rows.iter().filter(|row| row.received).count()
    }
}

struct ActiveCapture {
    call_id: u64,
    identity: TargetWfoWorkIdentityV1,
    rows: Vec<TargetWfoWorkRowV1>,
    invalid_reason: Option<&'static str>,
}

enum CaptureState {
    Ready,
    Active(ActiveCapture),
    Frozen(Arc<TargetWfoWorkSnapshotV1>),
}

pub struct TargetWfoWorkCaptureV1 {
    max_rows: usize,
    state: Arc<Mutex<CaptureState>>,
}

fn lock_state(state: &Mutex<CaptureState>) -> MutexGuard<'_, CaptureState> {
    match state.lock() {
        Ok(state) => state,
        Err(poisoned) => {
            let mut state = poisoned.into_inner();
            if let CaptureState::Active(active) = &mut *state {
                active.invalid_reason.get_or_insert("LOCK_POISONED");
            }
            state
        }
    }
}

impl TargetWfoWorkCaptureV1 {
    pub fn new(max_rows: usize) -> Result<Self, String> {
        if !(1..=MAX_TARGET_WFO_WORK_ROWS).contains(&max_rows) {
            return Err("target WFO work max_rows must be in 1..=65536".to_owned());
        }
        Ok(Self {
            max_rows,
            state: Arc::new(Mutex::new(CaptureState::Ready)),
        })
    }

    #[must_use]
    pub const fn max_rows(&self) -> usize {
        self.max_rows
    }

    fn lock(&self) -> MutexGuard<'_, CaptureState> {
        lock_state(&self.state)
    }

    pub fn snapshot(&self) -> Result<Arc<TargetWfoWorkSnapshotV1>, String> {
        match &*self.lock() {
            CaptureState::Frozen(snapshot) => Ok(Arc::clone(snapshot)),
            _ => Err("target WFO work snapshot requires a terminated invocation".to_owned()),
        }
    }

    pub(crate) fn begin(
        &self,
        identity: TargetWfoWorkIdentityV1,
        roster: Vec<(u64, u32)>,
    ) -> Result<TargetWfoWorkCallV1<'_>, String> {
        let mut state = self.lock();
        if !matches!(&*state, CaptureState::Ready) {
            return Err("target WFO work requires a fresh capture".to_owned());
        }
        if roster.is_empty() || roster.len() > self.max_rows {
            return Err(
                "target WFO work roster exceeds capture capacity before execution".to_owned(),
            );
        }
        let unique = roster
            .iter()
            .copied()
            .collect::<std::collections::BTreeSet<_>>();
        if unique.len() != roster.len() {
            return Err("target WFO work roster requires unique physical rows".to_owned());
        }
        *state = CaptureState::Active(ActiveCapture {
            call_id: next_work_id()?,
            identity,
            rows: roster
                .into_iter()
                .enumerate()
                .map(
                    |(input_ordinal, (candidate_id, fold_id))| TargetWfoWorkRowV1 {
                        input_ordinal,
                        output_ordinal: None,
                        candidate_id,
                        fold_id,
                        scenario_id: 0,
                        request_fingerprint: None,
                        received: false,
                        outcome: None,
                        native_work: None,
                    },
                )
                .collect(),
            invalid_reason: None,
        });
        Ok(TargetWfoWorkCallV1 {
            capture: self,
            finished: false,
        })
    }

    fn freeze(&self, call_status: &'static str) -> Arc<TargetWfoWorkSnapshotV1> {
        let mut state = self.lock();
        if let CaptureState::Frozen(snapshot) = &*state {
            return Arc::clone(snapshot);
        }
        let CaptureState::Active(active) = &*state else {
            unreachable!("only an admitted target WFO call can freeze capture");
        };
        let mut rows = active.rows.clone();
        if call_status != "COMPLETE" {
            for row in &mut rows {
                row.output_ordinal = None;
            }
        }
        let snapshot = Arc::new(TargetWfoWorkSnapshotV1 {
            call_id: active.call_id,
            call_status,
            identity: active.identity.clone(),
            capture_complete: active.invalid_reason.is_none()
                && rows
                    .iter()
                    .all(|row| row.complete(&active.identity, call_status == "COMPLETE")),
            invalid_reason: active.invalid_reason,
            rows,
        });
        *state = CaptureState::Frozen(Arc::clone(&snapshot));
        snapshot
    }
}

pub(crate) struct TargetWfoWorkCallV1<'a> {
    capture: &'a TargetWfoWorkCaptureV1,
    finished: bool,
}

impl TargetWfoWorkCallV1<'_> {
    pub(crate) fn row(&self, ordinal: usize) -> TargetWfoRowWorkV1 {
        TargetWfoRowWorkV1::new(self.sink(), ordinal)
    }

    pub(crate) fn sink(&self) -> WfoWorkPublicationSinkV1 {
        WfoWorkPublicationSinkV1 {
            state: Arc::clone(&self.capture.state),
        }
    }

    pub(crate) fn map_outputs(&self, keys: impl Iterator<Item = (u64, u32)>) {
        let mut state = self.capture.lock();
        let CaptureState::Active(active) = &mut *state else {
            return;
        };
        let inputs = active
            .rows
            .iter()
            .map(|row| ((row.candidate_id, row.fold_id), row.input_ordinal))
            .collect::<BTreeMap<_, _>>();
        for (output_ordinal, key) in keys.enumerate() {
            let Some(input_ordinal) = inputs.get(&key).copied() else {
                active.invalid_reason.get_or_insert("FOREIGN_OUTPUT_ROW");
                continue;
            };
            let row = &mut active.rows[input_ordinal];
            if !row.received || row.output_ordinal.is_some() {
                active
                    .invalid_reason
                    .get_or_insert("INVALID_OUTPUT_MAPPING");
            } else {
                row.output_ordinal = Some(output_ordinal);
            }
        }
    }

    pub(crate) fn finish(mut self, succeeded: bool) -> Arc<TargetWfoWorkSnapshotV1> {
        let snapshot = self
            .capture
            .freeze(if succeeded { "COMPLETE" } else { "FAILED" });
        self.finished = true;
        snapshot
    }
}

impl Drop for TargetWfoWorkCallV1<'_> {
    fn drop(&mut self) {
        if !self.finished {
            self.capture.freeze(if std::thread::panicking() {
                "UNWOUND"
            } else {
                "ABANDONED"
            });
        }
    }
}

#[derive(Clone)]
pub(crate) struct WfoWorkPublicationSinkV1 {
    state: Arc<Mutex<CaptureState>>,
}

impl WfoWorkPublicationSinkV1 {
    pub(crate) fn row(&self, ordinal: usize) -> TargetWfoRowWorkV1 {
        TargetWfoRowWorkV1::new(self.clone(), ordinal)
    }

    fn record(
        &self,
        ordinal: usize,
        outcome: TargetWfoWorkOutcomeV1,
        request_fingerprint: Option<[u8; 32]>,
        native_work: Option<ExecutionWorkSnapshotV1>,
    ) {
        let mut state = lock_state(&self.state);
        // Late workers cannot reopen a failed caller's frozen prefix.
        let CaptureState::Active(active) = &mut *state else {
            return;
        };
        let Some(row) = active.rows.get_mut(ordinal) else {
            active
                .invalid_reason
                .get_or_insert("ROW_ORDINAL_OUT_OF_RANGE");
            return;
        };
        if row.received {
            active
                .invalid_reason
                .get_or_insert("DUPLICATE_ROW_PUBLICATION");
            return;
        }
        row.request_fingerprint = request_fingerprint;
        row.native_work = native_work;
        row.outcome = Some(outcome);
        row.received = true;
    }
}

pub(crate) struct TargetWfoRowWorkV1 {
    sink: WfoWorkPublicationSinkV1,
    ordinal: usize,
    request_fingerprint: Option<[u8; 32]>,
    probe: ExecutionWorkProbeV1,
    published: bool,
}

impl TargetWfoRowWorkV1 {
    fn new(sink: WfoWorkPublicationSinkV1, ordinal: usize) -> Self {
        Self {
            sink,
            ordinal,
            request_fingerprint: None,
            probe: ExecutionWorkProbeV1::new(),
            published: false,
        }
    }
    pub(crate) fn bind_request(&mut self, fingerprint: [u8; 32]) {
        self.request_fingerprint = Some(fingerprint);
    }

    pub(crate) fn probe(&mut self) -> &mut ExecutionWorkProbeV1 {
        &mut self.probe
    }

    pub(crate) fn snapshot(&self) -> ExecutionWorkSnapshotV1 {
        self.probe.snapshot()
    }

    pub(crate) fn nonexecution(&mut self, outcome: TargetWfoWorkOutcomeV1) {
        self.sink.record(self.ordinal, outcome, None, None);
        self.published = true;
    }

    pub(crate) fn native(&mut self, snapshot: ExecutionWorkSnapshotV1) {
        let outcome = match snapshot.status {
            ExecutionWorkStatusV1::Complete => TargetWfoWorkOutcomeV1::NativeSuccess,
            ExecutionWorkStatusV1::Failed => TargetWfoWorkOutcomeV1::NativeFailed,
            ExecutionWorkStatusV1::Unwound => TargetWfoWorkOutcomeV1::NativeUnwound,
            _ => TargetWfoWorkOutcomeV1::NativeAbandoned,
        };
        self.sink.record(
            self.ordinal,
            outcome,
            self.request_fingerprint,
            Some(snapshot),
        );
        self.published = true;
    }
}

impl Drop for TargetWfoRowWorkV1 {
    fn drop(&mut self) {
        if !self.published && self.request_fingerprint.is_some() {
            // Keep the probe outside account/request state, including unwind prefixes.
            let snapshot = self.probe.snapshot();
            self.native(snapshot);
        }
    }
}

#[cfg(test)]
#[path = "target_wfo_work_tests.rs"]
mod tests;
