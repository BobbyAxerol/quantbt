//! Invocation-local execution observations, independent of account state.
//!
//! This probe never controls economics. Consumers must qualify route mappings
//! and terminal/receive ownership before exporting these internal snapshots.

pub const EXECUTION_WORK_SCHEMA_V1: &str = "quantbt.execution.actual_work.v1";
pub const TARGET_SCORING_WORK_UNIT_V1: &str = "target_metric_calendar_steps_including_opening_v1";
pub const FULL_SESSION_SCORING_WORK_UNIT_V1: &str =
    "full_session_metric_calendar_steps_including_opening_v1";
pub const INTRABAR_SCORING_WORK_UNIT_V1: &str =
    "intrabar_delayed_metric_calendar_steps_including_opening_v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExecutionWorkRouteV1 {
    DirectTarget,
    SharedPortfolioTarget,
    GenericExecution,
    Intrabar,
}

impl ExecutionWorkRouteV1 {
    #[must_use]
    pub const fn scoring_unit(self) -> &'static str {
        match self {
            Self::DirectTarget | Self::SharedPortfolioTarget => TARGET_SCORING_WORK_UNIT_V1,
            Self::GenericExecution => FULL_SESSION_SCORING_WORK_UNIT_V1,
            Self::Intrabar => INTRABAR_SCORING_WORK_UNIT_V1,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExecutionWorkStatusV1 {
    Ready,
    Active,
    Complete,
    Failed,
    Unwound,
    Abandoned,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExecutionWorkSnapshotV1 {
    pub schema: &'static str,
    pub route: Option<ExecutionWorkRouteV1>,
    pub scoring_unit: Option<&'static str>,
    pub request_fingerprint: [u8; 32],
    pub status: ExecutionWorkStatusV1,
    pub account_starts: Option<u64>,
    pub entered_scoring_bars: Option<u64>,
    pub scored_bars: Option<u64>,
    pub opening_baseline_observations: Option<u64>,
    pub commands: Option<u64>,
    pub fills: Option<u64>,
    pub last_entered_bar: Option<usize>,
    pub last_completed_bar: Option<usize>,
    pub progress_valid: bool,
    pub capture_complete: bool,
}

#[derive(Debug)]
pub struct ExecutionWorkProbeV1 {
    value: ExecutionWorkSnapshotV1,
}

impl Default for ExecutionWorkProbeV1 {
    fn default() -> Self {
        Self::new()
    }
}

impl ExecutionWorkProbeV1 {
    #[must_use]
    pub const fn new() -> Self {
        Self {
            value: ExecutionWorkSnapshotV1 {
                schema: EXECUTION_WORK_SCHEMA_V1,
                route: None,
                scoring_unit: None,
                request_fingerprint: [0; 32],
                status: ExecutionWorkStatusV1::Ready,
                account_starts: Some(0),
                entered_scoring_bars: Some(0),
                scored_bars: Some(0),
                opening_baseline_observations: Some(0),
                commands: Some(0),
                fills: Some(0),
                last_entered_bar: None,
                last_completed_bar: None,
                progress_valid: true,
                capture_complete: false,
            },
        }
    }

    pub fn begin(
        &mut self,
        route: ExecutionWorkRouteV1,
        request_fingerprint: [u8; 32],
    ) -> Result<ExecutionWorkRunV1<'_>, &'static str> {
        self.start(route, request_fingerprint)?;
        Ok(ExecutionWorkRunV1 {
            probe: self,
            finished: false,
        })
    }

    #[must_use]
    pub fn is_fresh(&self) -> bool {
        self.value.status == ExecutionWorkStatusV1::Ready && self.value.progress_valid
    }

    /// Owned session probes use explicit start/finish; borrowed callers use `begin`.
    pub fn start(
        &mut self,
        route: ExecutionWorkRouteV1,
        request_fingerprint: [u8; 32],
    ) -> Result<(), &'static str> {
        if !self.is_fresh() {
            return Err("execution work requires a fresh invocation probe");
        }
        self.value.route = Some(route);
        self.value.scoring_unit = Some(route.scoring_unit());
        self.value.request_fingerprint = request_fingerprint;
        self.value.status = ExecutionWorkStatusV1::Active;
        Ok(())
    }

    #[must_use]
    pub fn snapshot(&self) -> ExecutionWorkSnapshotV1 {
        self.value.clone()
    }

    fn active(&mut self) -> bool {
        let active = self.value.status == ExecutionWorkStatusV1::Active;
        self.value.progress_valid &= active;
        self.value.capture_complete &= active;
        active
    }

    fn add(value: &mut Option<u64>, amount: u64, active: bool) {
        *value = if active {
            value.and_then(|previous| previous.checked_add(amount))
        } else {
            None
        };
    }

    pub fn record_account_start(&mut self) {
        let active = self.active();
        self.value.progress_valid &= self.value.account_starts == Some(0);
        Self::add(&mut self.value.account_starts, 1, active);
    }

    pub fn enter_scoring_bar(&mut self, bar: usize) {
        let active = self.active();
        let expected = self
            .value
            .last_completed_bar
            .map_or(Some(0), |last| last.checked_add(1));
        self.value.progress_valid &= self.value.account_starts == Some(1)
            && self.value.last_entered_bar == self.value.last_completed_bar
            && expected == Some(bar);
        Self::add(&mut self.value.entered_scoring_bars, 1, active);
        self.value.last_entered_bar = Some(bar);
    }

    pub fn complete_scoring_bar(&mut self, bar: usize, opening_baseline: bool) {
        let active = self.active();
        self.value.progress_valid &= self.value.last_entered_bar == Some(bar)
            && self.value.last_completed_bar != Some(bar)
            && opening_baseline == (bar == 0);
        Self::add(&mut self.value.scored_bars, 1, active);
        if opening_baseline {
            Self::add(&mut self.value.opening_baseline_observations, 1, active);
        }
        self.value.last_completed_bar = Some(bar);
    }

    pub fn record_commands(&mut self, count: u64) {
        let active = self.active();
        Self::add(&mut self.value.commands, count, active);
    }

    pub fn record_fills(&mut self, count: u64) {
        let active = self.active();
        Self::add(&mut self.value.fills, count, active);
    }

    pub fn finish(&mut self, succeeded: bool) {
        let counts = [
            self.value.account_starts,
            self.value.entered_scoring_bars,
            self.value.scored_bars,
            self.value.opening_baseline_observations,
            self.value.commands,
            self.value.fills,
        ];
        let success_progress = !succeeded
            || (self.value.account_starts == Some(1)
                && self
                    .value
                    .entered_scoring_bars
                    .is_some_and(|count| count > 0)
                && self.value.entered_scoring_bars == self.value.scored_bars
                && self.value.opening_baseline_observations == Some(1)
                && self.value.last_completed_bar.is_some()
                && self.value.last_entered_bar == self.value.last_completed_bar);
        self.value.capture_complete = self.value.status == ExecutionWorkStatusV1::Active
            && self.value.progress_valid
            && success_progress
            && counts.iter().all(Option::is_some);
        self.value.status = if succeeded {
            ExecutionWorkStatusV1::Complete
        } else {
            ExecutionWorkStatusV1::Failed
        };
    }

    pub fn abandon(&mut self, unwound: bool) {
        self.value.status = if unwound {
            ExecutionWorkStatusV1::Unwound
        } else {
            ExecutionWorkStatusV1::Abandoned
        };
        self.value.capture_complete = false;
    }
}

pub struct ExecutionWorkRunV1<'a> {
    probe: &'a mut ExecutionWorkProbeV1,
    finished: bool,
}

impl ExecutionWorkRunV1<'_> {
    pub fn probe(&mut self) -> &mut ExecutionWorkProbeV1 {
        self.probe
    }

    pub fn finish(mut self, succeeded: bool) {
        self.probe.finish(succeeded);
        self.finished = true;
    }
}

impl Drop for ExecutionWorkRunV1<'_> {
    fn drop(&mut self) {
        if !self.finished {
            self.probe.abandon(std::thread::panicking());
        }
    }
}

#[cfg(test)]
#[path = "execution_work_tests.rs"]
mod tests;
