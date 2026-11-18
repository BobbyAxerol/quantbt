//! Optional event-clock control on the existing session owner. Bar fast paths
//! keep their registered legacy timing; no new financial executor is hidden here.

use super::FullSession;
use super::causal_clock::{ActorV1, CausalClock, ClockConfigV1, ClockEventV1};
use quantbt_domain::ids::TimestampNs;

impl FullSession {
    pub fn configure_causal_clock(&mut self, config: ClockConfigV1) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.causal_clock.is_some()
            || self.chronology.is_some()
        {
            return Err("causal clock must be configured once on a pristine session".to_owned());
        }
        self.causal_clock = Some(CausalClock::new(config).map_err(|error| error.to_string())?);
        Ok(())
    }

    #[must_use]
    pub fn causal_clock(&self) -> Option<&CausalClock> {
        self.causal_clock.as_ref()
    }

    fn clock_mut(&mut self) -> Result<&mut CausalClock, String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        self.causal_clock
            .as_mut()
            .ok_or_else(|| "causal clock is not configured for this workload".to_owned())
    }

    pub fn admit_causal_events(&mut self, events: &[ClockEventV1]) -> Result<(), String> {
        self.clock_mut()?
            .admit_batch(events)
            .map_err(|error| error.to_string())
    }
    pub fn seal_causal_inputs(&mut self, cutoff: TimestampNs) -> Result<(), String> {
        self.clock_mut()?
            .seal_through(cutoff)
            .map_err(|error| error.to_string())
    }
    pub fn schedule_causal_event(
        &mut self,
        by: ActorV1,
        event: ClockEventV1,
    ) -> Result<(), String> {
        self.clock_mut()?
            .schedule_generated(by, event)
            .map_err(|error| error.to_string())
    }
    /// The caller handles the returned typed event through the existing
    /// domain operation. Dispatch metadata alone is not a financial commit.
    pub fn next_causal_event(&mut self) -> Result<Option<ClockEventV1>, String> {
        self.clock_mut()?
            .pop_next()
            .map_err(|error| error.to_string())
    }
}
