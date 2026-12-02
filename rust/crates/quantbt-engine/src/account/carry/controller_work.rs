//! Physical controller phases, separate from Python NAV samples and V1 counters.
use super::CarrySessionV1;
use crate::orders::bar_controller_v1::BarControllerConfigV1;

pub const CONTROLLER_WORK_SCHEMA_V1: u32 = 1;
pub const CONTROLLER_WORK_UNIT_V1: &str = "native_bar_controller_completed_ohlc_range_phases_v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BarControllerWorkSnapshotV1 {
    pub schema_version: u32,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub unit: crate::checkpoint_codec::labels::Label,
    pub account_owner: u64,
    pub account_generation: u64,
    pub request_declares_controller: bool,
    pub configured: bool,
    pub controller_state_present: bool,
    pub policy_id: Option<u64>,
    pub policy_account: Option<u32>,
    pub symbol: Option<u32>,
    pub instrument: Option<u32>,
    pub open_dispatch_attempts: Option<u64>,
    pub range_dispatch_attempts: Option<u64>,
    pub opened_bar_phases: Option<u64>,
    pub started_range_phases: Option<u64>,
    pub completed_range_phases: Option<u64>,
    pub duplicate_open_dispatches: Option<u64>,
    pub duplicate_range_dispatches: Option<u64>,
    pub last_open_bar_id: Option<u64>,
    pub last_range_bar_id: Option<u64>,
    pub last_completed_bar_id: Option<u64>,
    pub failed_event: Option<u64>,
    pub uncertain_event: Option<u64>,
    pub capture_complete: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct ControllerWorkV1 {
    relevant: bool,
    policy_id: Option<u64>,
    policy_account: Option<u32>,
    symbol: Option<u32>,
    instrument: Option<u32>,
    open_dispatch_attempts: Option<u64>,
    range_dispatch_attempts: Option<u64>,
    opened_bar_phases: Option<u64>,
    started_range_phases: Option<u64>,
    completed_range_phases: Option<u64>,
    duplicate_open_dispatches: Option<u64>,
    duplicate_range_dispatches: Option<u64>,
    last_open_bar_id: Option<u64>,
    last_range_bar_id: Option<u64>,
    last_completed_bar_id: Option<u64>,
}

impl Default for ControllerWorkV1 {
    fn default() -> Self {
        Self {
            relevant: false,
            policy_id: None,
            policy_account: None,
            symbol: None,
            instrument: None,
            open_dispatch_attempts: Some(0),
            range_dispatch_attempts: Some(0),
            opened_bar_phases: Some(0),
            started_range_phases: Some(0),
            completed_range_phases: Some(0),
            duplicate_open_dispatches: Some(0),
            duplicate_range_dispatches: Some(0),
            last_open_bar_id: None,
            last_range_bar_id: None,
            last_completed_bar_id: None,
        }
    }
}

fn increment(value: &mut Option<u64>) {
    *value = value.and_then(|n| n.checked_add(1));
}

impl ControllerWorkV1 {
    pub(super) fn configure(&mut self, config: &BarControllerConfigV1) {
        self.relevant = true;
        self.policy_id = Some(config.policy_id);
        self.policy_account = Some(config.account.0);
        self.symbol = Some(config.symbol);
        self.instrument = Some(config.instrument.0);
    }

    pub(super) fn open_attempt(&mut self) {
        self.relevant = true;
        increment(&mut self.open_dispatch_attempts);
    }
    pub(super) fn range_attempt(&mut self) {
        self.relevant = true;
        increment(&mut self.range_dispatch_attempts);
    }
    pub(super) fn duplicate_open(&mut self) {
        increment(&mut self.duplicate_open_dispatches);
    }
    pub(super) fn duplicate_range(&mut self) {
        increment(&mut self.duplicate_range_dispatches);
    }
    pub(super) fn open_started(&mut self, bar: u64) {
        increment(&mut self.opened_bar_phases);
        self.last_open_bar_id = Some(bar);
    }
    pub(super) fn range_started(&mut self, bar: u64) {
        increment(&mut self.started_range_phases);
        self.last_range_bar_id = Some(bar);
    }
    pub(super) fn range_completed(&mut self, bar: u64) {
        if self.last_completed_bar_id == Some(bar) {
            return;
        }
        increment(&mut self.completed_range_phases);
        self.last_completed_bar_id = Some(bar);
    }

    fn complete(&self) -> bool {
        [
            self.open_dispatch_attempts,
            self.range_dispatch_attempts,
            self.opened_bar_phases,
            self.started_range_phases,
            self.completed_range_phases,
            self.duplicate_open_dispatches,
            self.duplicate_range_dispatches,
        ]
        .iter()
        .all(Option::is_some)
    }
}

impl CarrySessionV1 {
    /// Non-advancing; an absent producer is not a manufactured zero.
    pub fn bar_controller_actual_work_snapshot(&self) -> Option<BarControllerWorkSnapshotV1> {
        let work = self.controller_work;
        if !self.work_bar_controller_contract && !work.relevant {
            return None;
        }
        let configured = work.policy_id.is_some();
        let present = self.bar_controller.is_some();
        Some(BarControllerWorkSnapshotV1 {
            schema_version: CONTROLLER_WORK_SCHEMA_V1,
            unit: CONTROLLER_WORK_UNIT_V1,
            account_owner: self.account.owner,
            account_generation: self.account.generation,
            request_declares_controller: self.work_bar_controller_contract,
            configured,
            controller_state_present: present,
            policy_id: work.policy_id,
            policy_account: work.policy_account,
            symbol: work.symbol,
            instrument: work.instrument,
            open_dispatch_attempts: work.open_dispatch_attempts,
            range_dispatch_attempts: work.range_dispatch_attempts,
            opened_bar_phases: work.opened_bar_phases,
            started_range_phases: work.started_range_phases,
            completed_range_phases: work.completed_range_phases,
            duplicate_open_dispatches: work.duplicate_open_dispatches,
            duplicate_range_dispatches: work.duplicate_range_dispatches,
            last_open_bar_id: work.last_open_bar_id,
            last_range_bar_id: work.last_range_bar_id,
            last_completed_bar_id: work.last_completed_bar_id,
            failed_event: self.failed_event.filter(|_| self.poisoned),
            uncertain_event: self.uncertain_event,
            capture_complete: work.complete()
                && self.uncertain_event.is_none()
                && (!configured || present),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn overflow_stays_unavailable_and_completion_retry_does_not_inflate_work() {
        let mut work = ControllerWorkV1 {
            open_dispatch_attempts: Some(u64::MAX),
            ..ControllerWorkV1::default()
        };
        work.open_attempt();
        work.open_attempt();
        assert_eq!(work.open_dispatch_attempts, None);
        work.range_completed(0);
        work.range_completed(0);
        assert_eq!(work.completed_range_phases, Some(1));
        assert_eq!(work.last_completed_bar_id, Some(0));
        assert!(!work.complete());
        let saved = work;
        work.range_completed(3_600_000_000_000);
        assert_eq!(saved.completed_range_phases, Some(1));
        assert_eq!(work.completed_range_phases, Some(2));
    }
}
