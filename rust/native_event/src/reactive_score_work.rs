//! Actual reducer progress, not a conversion of observations into scored bars.

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) struct ReducerWorkReceiptV1 {
    pub entered_marks: u64,
    pub completed_marks: u64,
    pub bar_samples: u64,
    pub daily_samples: u64,
    pub finalization_attempts: u64,
    pub finalized: bool,
    pub selected_population: Option<&'static str>,
    pub selected_samples: Option<u64>,
    pub invalid_reason: Option<&'static str>,
}

impl ReducerWorkReceiptV1 {
    fn add(value: &mut u64, invalid: &mut Option<&'static str>) {
        if let Some(next) = value.checked_add(1) {
            *value = next;
        } else {
            invalid.get_or_insert("COUNTER_OVERFLOW");
        }
    }

    pub(crate) fn enter_mark(&mut self) {
        if self.finalization_attempts != 0 {
            self.invalid_reason
                .get_or_insert("OBSERVATION_AFTER_FINALIZATION");
        }
        Self::add(&mut self.entered_marks, &mut self.invalid_reason);
    }

    pub(crate) fn complete_mark(&mut self) {
        Self::add(&mut self.completed_marks, &mut self.invalid_reason);
    }

    pub(crate) fn accept_bar(&mut self) {
        Self::add(&mut self.bar_samples, &mut self.invalid_reason);
    }

    pub(crate) fn accept_daily(&mut self) {
        Self::add(&mut self.daily_samples, &mut self.invalid_reason);
    }

    pub(crate) fn finish(&mut self, daily: bool) {
        Self::add(&mut self.finalization_attempts, &mut self.invalid_reason);
        if self.finalization_attempts != 1 {
            self.invalid_reason.get_or_insert("DUPLICATE_FINALIZATION");
            return;
        }
        if self.entered_marks != self.completed_marks {
            self.invalid_reason
                .get_or_insert("INCOMPLETE_MARK_REDUCTION");
        }
        self.finalized = true;
        self.selected_population = Some(if daily {
            "daily_returns"
        } else {
            "bar_returns"
        });
        self.selected_samples = Some(if daily {
            self.daily_samples
        } else {
            self.bar_samples
        });
    }
}

#[cfg(test)]
mod tests {
    use super::ReducerWorkReceiptV1;

    #[test]
    fn overflow_is_explicit_and_does_not_wrap() {
        let mut work = ReducerWorkReceiptV1 {
            entered_marks: u64::MAX,
            ..Default::default()
        };
        work.enter_mark();
        assert_eq!(work.entered_marks, u64::MAX);
        assert_eq!(work.invalid_reason, Some("COUNTER_OVERFLOW"));
    }

    #[test]
    fn duplicate_finish_does_not_reseal_population() {
        let mut work = ReducerWorkReceiptV1::default();
        work.accept_bar();
        work.finish(false);
        work.finish(true);
        assert_eq!(work.selected_population, Some("bar_returns"));
        assert_eq!(work.selected_samples, Some(1));
        assert_eq!(work.invalid_reason, Some("DUPLICATE_FINALIZATION"));
    }

    #[test]
    fn finalization_cannot_hide_an_incomplete_mark() {
        let mut work = ReducerWorkReceiptV1::default();
        work.enter_mark();
        work.finish(false);
        assert_eq!(work.invalid_reason, Some("INCOMPLETE_MARK_REDUCTION"));
    }
}

#[cfg(test)]
mod reducer_tests {
    use super::super::ReactiveOnlineScoreV1;

    fn reducer() -> ReactiveOnlineScoreV1 {
        let mut value =
            ReactiveOnlineScoreV1::new(1000., 1, 365, 8760., 0, 3 * 86_400_000_000_000).unwrap();
        value.enable_work_capture();
        value
    }

    #[test]
    fn intraday_marks_and_bar_samples_include_actual_first_zero() {
        let mut value = reducer();
        for t in 0..3 {
            value.observe(t, 1000., &[0.], 0., 0.).unwrap();
        }
        let before = value.work_snapshot().unwrap();
        assert_eq!(
            (
                before.entered_marks,
                before.completed_marks,
                before.bar_samples,
                before.daily_samples
            ),
            (3, 3, 3, 0)
        );
        assert!(!before.finalized);
        value.finish();
        let after = value.work_snapshot().unwrap();
        assert_eq!(after.selected_population, Some("bar_returns"));
        assert_eq!(after.selected_samples, Some(3));
    }

    #[test]
    fn terminal_day_flush_selects_actual_daily_samples_not_marks_minus_one() {
        let mut value = reducer();
        for t in [
            0,
            1,
            86_400_000_000_000,
            86_400_000_000_001,
            172_800_000_000_000,
        ] {
            value.observe(t, 1000., &[0.], 0., 0.).unwrap();
        }
        assert_eq!(value.work_snapshot().unwrap().daily_samples, 1);
        value.finish();
        let receipt = value.work_snapshot().unwrap();
        assert_eq!(receipt.completed_marks, 5);
        assert_eq!(receipt.bar_samples, 5);
        assert_eq!(receipt.daily_samples, 2);
        assert_eq!(receipt.selected_population, Some("daily_returns"));
        assert_eq!(receipt.selected_samples, Some(2));
    }

    #[test]
    fn invalid_mark_preserves_entered_not_completed_prefix() {
        let mut value = reducer();
        assert!(value.observe(0, f64::NAN, &[0.], 0., 0.).is_err());
        let receipt = value.work_snapshot().unwrap();
        assert_eq!(
            (
                receipt.entered_marks,
                receipt.completed_marks,
                receipt.bar_samples
            ),
            (1, 0, 0)
        );
        assert!(!receipt.finalized);
        assert_eq!(receipt.selected_population, None);
    }

    #[test]
    fn late_enable_is_explicitly_invalid_not_a_complete_zero_history() {
        let mut value = ReactiveOnlineScoreV1::new(1000., 1, 365, 8760., 0, 1).unwrap();
        value.observe(0, 1000., &[0.], 0., 0.).unwrap();
        value.enable_work_capture();
        assert_eq!(
            value.work_snapshot().unwrap().invalid_reason,
            Some("CAPTURE_ENABLED_AFTER_FIRST_MARK")
        );
    }

    #[test]
    fn actual_reducer_detects_duplicate_finish_without_resealing_work() {
        let mut value = reducer();
        value.observe(0, 1000., &[0.], 0., 0.).unwrap();
        value.finish();
        value.finish();
        let receipt = value.work_snapshot().unwrap();
        assert_eq!(receipt.finalization_attempts, 2);
        assert_eq!(receipt.selected_population, Some("bar_returns"));
        assert_eq!(receipt.selected_samples, Some(1));
        assert_eq!(receipt.invalid_reason, Some("DUPLICATE_FINALIZATION"));
    }

    #[test]
    fn actual_reducer_marks_observation_after_finish_invalid() {
        let mut value = reducer();
        value.observe(0, 1000., &[0.], 0., 0.).unwrap();
        value.finish();
        value.observe(1, 1000., &[0.], 0., 0.).unwrap();
        let receipt = value.work_snapshot().unwrap();
        assert_eq!(receipt.completed_marks, 2);
        assert_eq!(
            receipt.invalid_reason,
            Some("OBSERVATION_AFTER_FINALIZATION")
        );
    }
}
