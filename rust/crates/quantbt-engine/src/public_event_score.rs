//! Explicit public-event scalar compatibility; never a financial account owner.

use crate::FullMarketData;
use crate::legacy_event_score::work::ReducerWorkReceiptV1;
use crate::legacy_event_score::{ReactiveOnlineScoreV1, ReactiveScoreSnapshotV1};
use std::sync::Arc;

pub const PUBLIC_EVENT_SCORE_SCHEMA_V1: &str = "public-event-scalar-score-v1";
const NS_PER_DAY: i64 = 86_400_000_000_000;

/// Prepared once for the exact visible calendar, then bound by its caller's
/// immutable template identity. Activity/side statistics are legacy bar-based.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PublicEventScorePolicyV1 {
    trading_days: i64,
    bar_annualization: f64,
    elapsed_days: f64,
    first_ns: i64,
    last_ns: i64,
    bars: usize,
}

impl PublicEventScorePolicyV1 {
    pub fn from_timestamps(closing_ns: &[i64], trading_days: i64) -> Result<Self, String> {
        if closing_ns.is_empty() || trading_days <= 0 || closing_ns.contains(&i64::MIN) {
            return Err(
                "public event score requires valid nonempty clocks/trading days".to_owned(),
            );
        }
        let first_ns = closing_ns[0];
        let last_ns = closing_ns[closing_ns.len() - 1];
        let span = last_ns
            .checked_sub(first_ns)
            .filter(|value| *value >= 0)
            .ok_or_else(|| "public event score elapsed duration is not representable".to_owned())?;
        let mut seconds = Vec::with_capacity(closing_ns.len().saturating_sub(1));
        for pair in closing_ns.windows(2) {
            let delta = pair[1]
                .checked_sub(pair[0])
                .filter(|value| *value > 0)
                .ok_or_else(|| {
                    "public event score clocks must increase without overflow".to_owned()
                })?;
            seconds.push(delta as f64 / 1_000_000_000.0);
        }
        seconds.sort_by(f64::total_cmp);
        let median = if seconds.is_empty() {
            None
        } else if seconds.len() % 2 == 0 {
            Some((seconds[seconds.len() / 2 - 1] + seconds[seconds.len() / 2]) / 2.0)
        } else {
            Some(seconds[seconds.len() / 2])
        };
        let bar_annualization = median.map_or(trading_days as f64, |value| 31_557_600.0 / value);
        // pandas Timedelta.total_seconds() includes whole microseconds, not
        // the submicrosecond remainder. Preserve its operation order as well.
        let whole_seconds = span / NS_PER_DAY * 86_400 + span % NS_PER_DAY / 1_000_000_000;
        let microseconds = span % 1_000_000_000 / 1_000;
        let elapsed_days = (whole_seconds as f64 + microseconds as f64 / 1_000_000.0) / 86_400.0;
        if !bar_annualization.is_finite() || bar_annualization <= 0.0 {
            return Err("public event score annualization is not representable".to_owned());
        }
        Ok(Self {
            trading_days,
            bar_annualization,
            elapsed_days,
            first_ns,
            last_ns,
            bars: closing_ns.len(),
        })
    }

    #[must_use]
    pub const fn trading_days(self) -> i64 {
        self.trading_days
    }
    #[must_use]
    pub const fn bar_annualization(self) -> f64 {
        self.bar_annualization
    }
    #[must_use]
    pub const fn elapsed_days(self) -> f64 {
        self.elapsed_days
    }
    #[must_use]
    pub const fn first_ns(self) -> i64 {
        self.first_ns
    }
    #[must_use]
    pub const fn last_ns(self) -> i64 {
        self.last_ns
    }
    #[must_use]
    pub const fn bars(self) -> usize {
        self.bars
    }

    pub fn fresh_reducer(
        self,
        initial_capital: f64,
        n_symbols: usize,
    ) -> Result<ReactiveOnlineScoreV1, String> {
        if n_symbols == 0 {
            return Err("public event score requires at least one symbol".to_owned());
        }
        let mut reducer = ReactiveOnlineScoreV1::new(
            initial_capital,
            n_symbols,
            self.trading_days,
            self.bar_annualization,
            self.first_ns,
            self.last_ns,
        )?
        .with_elapsed_days(self.elapsed_days)?;
        reducer.enable_work_capture();
        Ok(reducer)
    }

    pub fn finish(
        self,
        reducer: &mut ReactiveOnlineScoreV1,
    ) -> Result<PublicEventScoreOutputV1, String> {
        let metrics = reducer.finish();
        let work = reducer
            .work_snapshot()
            .ok_or_else(|| "public event score work capture is missing".to_owned())?;
        if work.invalid_reason.is_some()
            || !work.finalized
            || work.completed_marks != self.bars as u64
        {
            return Err(
                "public event score observation/finalization work is incomplete".to_owned(),
            );
        }
        Ok(PublicEventScoreOutputV1 {
            policy: self,
            metrics,
            work,
        })
    }
}

/// Immutable source/view certificate avoids rescanning a calendar per candidate.
#[derive(Clone)]
pub struct PublicEventScorePreparationV1 {
    market: Arc<FullMarketData>,
    range: (usize, usize),
    policy: PublicEventScorePolicyV1,
}

impl PublicEventScorePreparationV1 {
    pub fn new(
        market: Arc<FullMarketData>,
        start: usize,
        end: usize,
        trading_days: i64,
    ) -> Result<Self, String> {
        if start >= end || end > market.timestamps_ns.len() {
            return Err("public event score preparation window is invalid".to_owned());
        }
        let policy = PublicEventScorePolicyV1::from_timestamps(
            &market.timestamps_ns[start..end],
            trading_days,
        )?;
        Ok(Self {
            market,
            range: (start, end),
            policy,
        })
    }

    #[must_use]
    pub const fn policy(&self) -> PublicEventScorePolicyV1 {
        self.policy
    }

    pub fn validate_source(
        &self,
        market: &Arc<FullMarketData>,
        range: (usize, usize),
    ) -> Result<(), String> {
        if !Arc::ptr_eq(&self.market, market) || self.range != range {
            return Err("public event score preparation source/view mismatch".to_owned());
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PublicEventScoreOutputV1 {
    pub policy: PublicEventScorePolicyV1,
    pub metrics: ReactiveScoreSnapshotV1,
    pub work: ReducerWorkReceiptV1,
}

#[cfg(test)]
#[path = "public_event_score_tests.rs"]
mod tests;
