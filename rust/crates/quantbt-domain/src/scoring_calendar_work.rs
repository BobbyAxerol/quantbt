//! Opt-in observations of actual reducer bar visits, never requested work.

pub const SCORING_CALENDAR_SCHEMA_V1: &str = "quantbt.reactive.scoring_calendar.v1";
pub const REACTIVE_SCORING_CALENDAR_UNIT_V1: &str =
    "reactive_scalar_reducer_calendar_bar_visits_v1";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ScoringCalendarReceiptV1 {
    pub window_start_bar: usize,
    pub window_end_bar: usize,
    pub entered_scoring_bars: Option<u64>,
    pub scored_bars: Option<u64>,
    pub last_entered_bar: Option<usize>,
    pub last_completed_bar: Option<usize>,
    pub pending_bar: Option<usize>,
    pub invalid_reason: Option<&'static str>,
    pub finalized: bool,
    pub coverage_complete: bool,
}

#[derive(Clone, Debug)]
pub struct ScoringCalendarProbeV1 {
    value: ScoringCalendarReceiptV1,
}

impl ScoringCalendarProbeV1 {
    pub fn new(start_bar: usize, end_bar: usize) -> Result<Self, &'static str> {
        if start_bar >= end_bar || u64::try_from(end_bar - start_bar).is_err() {
            return Err("scoring calendar requires a bounded nonempty window");
        }
        Ok(Self {
            value: ScoringCalendarReceiptV1 {
                window_start_bar: start_bar,
                window_end_bar: end_bar,
                entered_scoring_bars: Some(0),
                scored_bars: Some(0),
                last_entered_bar: None,
                last_completed_bar: None,
                pending_bar: None,
                invalid_reason: None,
                finalized: false,
                coverage_complete: false,
            },
        })
    }

    #[must_use]
    pub fn snapshot(&self) -> ScoringCalendarReceiptV1 {
        self.value
    }

    fn invalidate(&mut self, reason: &'static str) {
        self.value.invalid_reason.get_or_insert(reason);
        self.value.coverage_complete = false;
    }

    pub fn enter(&mut self, bar: usize) {
        if self.value.finalized {
            self.invalidate("SCORING_AFTER_FINALIZATION");
            return;
        }
        if self.value.invalid_reason.is_some() {
            return;
        }
        let expected = self
            .value
            .last_completed_bar
            .map_or(Some(self.value.window_start_bar), |last| {
                last.checked_add(1)
            });
        if self.value.pending_bar.is_some()
            || bar < self.value.window_start_bar
            || bar >= self.value.window_end_bar
            || expected != Some(bar)
        {
            self.invalidate("SCORING_CALENDAR_ENTRY_MISMATCH");
            return;
        }
        self.value.entered_scoring_bars = self
            .value
            .entered_scoring_bars
            .and_then(|value| value.checked_add(1));
        if self.value.entered_scoring_bars.is_none() {
            self.invalidate("COUNTER_OVERFLOW");
            return;
        }
        self.value.last_entered_bar = Some(bar);
        self.value.pending_bar = Some(bar);
    }

    pub fn complete(&mut self, bar: usize, succeeded: bool) {
        if self.value.finalized {
            self.invalidate("SCORING_AFTER_FINALIZATION");
            return;
        }
        if self.value.invalid_reason.is_some() {
            return;
        }
        if self.value.pending_bar != Some(bar) || self.value.last_entered_bar != Some(bar) {
            self.invalidate("SCORING_CALENDAR_COMPLETION_MISMATCH");
            return;
        }
        if !succeeded {
            self.invalidate("SCORING_BAR_REDUCTION_FAILED");
            return;
        }
        self.value.scored_bars = self
            .value
            .scored_bars
            .and_then(|value| value.checked_add(1));
        if self.value.scored_bars.is_none() {
            self.invalidate("COUNTER_OVERFLOW");
            return;
        }
        self.value.last_completed_bar = Some(bar);
        self.value.pending_bar = None;
    }

    pub fn finish(&mut self, succeeded: bool) {
        if self.value.finalized {
            self.invalidate("DUPLICATE_CALENDAR_FINALIZATION");
            return;
        }
        self.value.finalized = true;
        let width = u64::try_from(self.value.window_end_bar - self.value.window_start_bar).ok();
        self.value.coverage_complete = succeeded
            && self.value.invalid_reason.is_none()
            && self.value.pending_bar.is_none()
            && self.value.entered_scoring_bars == width
            && self.value.scored_bars == width
            && self.value.last_completed_bar == self.value.window_end_bar.checked_sub(1);
    }
}

#[cfg(test)]
mod tests {
    use super::ScoringCalendarProbeV1;

    #[test]
    fn actual_offset_visits_include_first_bar_once() {
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        assert_eq!(probe.snapshot().scored_bars, Some(0));
        for bar in 5..9 {
            probe.enter(bar);
            probe.complete(bar, true);
        }
        probe.finish(true);
        let value = probe.snapshot();
        assert_eq!(
            (value.entered_scoring_bars, value.scored_bars),
            (Some(4), Some(4))
        );
        assert_eq!(
            (value.last_entered_bar, value.last_completed_bar),
            (Some(8), Some(8))
        );
        assert!(value.finalized && value.coverage_complete);
    }

    #[test]
    fn invalid_empty_or_reversed_window_is_rejected() {
        assert!(ScoringCalendarProbeV1::new(1, 1).is_err());
        assert!(ScoringCalendarProbeV1::new(2, 1).is_err());
    }

    #[test]
    fn early_success_has_only_the_actual_prefix_not_requested_length() {
        let mut probe = ScoringCalendarProbeV1::new(10, 15).unwrap();
        for bar in 10..12 {
            probe.enter(bar);
            probe.complete(bar, true);
        }
        probe.finish(true);
        assert_eq!(probe.snapshot().scored_bars, Some(2));
        assert!(!probe.snapshot().coverage_complete);
        assert!(probe.snapshot().invalid_reason.is_none());
    }

    #[test]
    fn failed_reduction_keeps_entered_pending_and_completed_prefix() {
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.enter(5);
        probe.complete(5, true);
        probe.enter(6);
        probe.complete(6, false);
        probe.finish(false);
        let value = probe.snapshot();
        assert_eq!(
            (value.entered_scoring_bars, value.scored_bars),
            (Some(2), Some(1))
        );
        assert_eq!(value.pending_bar, Some(6));
        assert_eq!(value.invalid_reason, Some("SCORING_BAR_REDUCTION_FAILED"));
        assert!(value.finalized && !value.coverage_complete);
    }

    #[test]
    fn failed_final_callback_cannot_certify_successful_calendar() {
        let mut probe = ScoringCalendarProbeV1::new(7, 8).unwrap();
        probe.enter(7);
        probe.complete(7, true);
        probe.finish(false);
        assert_eq!(probe.snapshot().scored_bars, Some(1));
        assert!(!probe.snapshot().coverage_complete);
        assert!(probe.snapshot().invalid_reason.is_none());
    }

    #[test]
    fn duplicate_skipped_and_outside_entries_do_not_create_work() {
        for bad in [4, 6, 9] {
            let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
            probe.enter(bad);
            assert_eq!(probe.snapshot().entered_scoring_bars, Some(0));
            assert!(probe.snapshot().invalid_reason.is_some());
        }
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.enter(5);
        probe.enter(5);
        assert_eq!(probe.snapshot().entered_scoring_bars, Some(1));
        assert!(probe.snapshot().invalid_reason.is_some());
    }

    #[test]
    fn completion_requires_the_actual_pending_bar() {
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.complete(5, true);
        assert_eq!(probe.snapshot().scored_bars, Some(0));
        assert!(probe.snapshot().invalid_reason.is_some());
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.enter(5);
        probe.complete(6, true);
        assert_eq!(probe.snapshot().pending_bar, Some(5));
        assert_eq!(probe.snapshot().scored_bars, Some(0));
    }

    #[test]
    fn entry_overflow_is_null_and_not_saturated_or_zero() {
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.value.entered_scoring_bars = Some(u64::MAX);
        probe.enter(5);
        assert_eq!(probe.snapshot().entered_scoring_bars, None);
        assert_eq!(probe.snapshot().invalid_reason, Some("COUNTER_OVERFLOW"));
    }

    #[test]
    fn completion_overflow_preserves_pending_prefix() {
        let mut probe = ScoringCalendarProbeV1::new(5, 9).unwrap();
        probe.enter(5);
        probe.value.scored_bars = Some(u64::MAX);
        probe.complete(5, true);
        assert_eq!(probe.snapshot().scored_bars, None);
        assert_eq!(probe.snapshot().pending_bar, Some(5));
        assert!(!probe.snapshot().coverage_complete);
    }

    #[test]
    fn snapshot_is_a_detached_value_and_finalize_is_not_reusable() {
        let mut probe = ScoringCalendarProbeV1::new(5, 6).unwrap();
        let before = probe.snapshot();
        probe.enter(5);
        probe.complete(5, true);
        probe.finish(true);
        assert_eq!(before.scored_bars, Some(0));
        probe.finish(true);
        assert_eq!(probe.snapshot().scored_bars, Some(1));
        assert_eq!(
            probe.snapshot().invalid_reason,
            Some("DUPLICATE_CALENDAR_FINALIZATION")
        );
        assert!(!probe.snapshot().coverage_complete);
    }

    #[test]
    fn observation_after_finalization_does_not_add_an_unseen_bar() {
        let mut probe = ScoringCalendarProbeV1::new(5, 7).unwrap();
        probe.finish(false);
        probe.enter(5);
        probe.complete(5, true);
        assert_eq!(probe.snapshot().scored_bars, Some(0));
        assert_eq!(
            probe.snapshot().invalid_reason,
            Some("SCORING_AFTER_FINALIZATION")
        );
    }
}
