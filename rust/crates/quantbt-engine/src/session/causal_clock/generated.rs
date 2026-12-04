use super::{ActorV1, CausalClock, ClockErrorV1, ClockEventV1};

impl CausalClock {
    /// Generate only from dispatched facts known at the generating actor's own
    /// frontier. Later microstep OR positive latency is mandatory relative to the
    /// current clock, not just an old cause. The target actor may be different.
    pub fn schedule_generated(
        &mut self,
        by: ActorV1,
        event: ClockEventV1,
    ) -> Result<(), ClockErrorV1> {
        self.schedule_generated_batch(by, std::slice::from_ref(&event))
    }

    /// Atomically generate a batch from facts dispatched and known to `by`
    /// before this call. New batch members cannot serve as generated causes.
    /// Every event must follow the current clock; an empty batch is a no-op.
    pub fn schedule_generated_batch(
        &mut self,
        by: ActorV1,
        events: &[ClockEventV1],
    ) -> Result<(), ClockErrorV1> {
        if events.is_empty() {
            return Ok(());
        }
        for event in events {
            self.validate_generated(by, event)?;
        }
        self.admit(events, true)
    }

    /// Immutable preflight for a financial owner before committing effects.
    /// Publication repeats the same bounded checks on the unchanged clock.
    pub(crate) fn preflight_generated_batch(
        &self,
        by: ActorV1,
        events: &[ClockEventV1],
    ) -> Result<(), ClockErrorV1> {
        if events.is_empty() {
            return Ok(());
        }
        for event in events {
            self.validate_generated(by, event)?;
        }
        self.validate_admission_header(events, true)?;
        if self.prepare_generated_append(events).is_some() {
            return Ok(());
        }
        self.clone().admit_full(events)
    }

    fn validate_generated(&self, by: ActorV1, event: &ClockEventV1) -> Result<(), ClockErrorV1> {
        if event.causes.len() > self.config.max_causes_per_event {
            return Err(ClockErrorV1::CauseCapacityExceeded(event.id));
        }
        if event.causes.is_empty() {
            return Err(ClockErrorV1::GeneratedWithoutCause(event.id));
        }
        let frontier = self
            .actor_frontier(by)
            .ok_or(ClockErrorV1::UnknownActorFrontier(by))?;
        for cause in &event.causes {
            let entry = self
                .entries
                .get(cause)
                .ok_or(ClockErrorV1::UnknownCause(*cause))?;
            if !entry.dispatched {
                return Err(ClockErrorV1::UndispatchedCause(*cause));
            }
            if entry.event.times.known_at(by) > frontier.ts
                || entry.dispatch_order > self.actor_knowledge_watermarks[by.index()]
            {
                return Err(ClockErrorV1::CauseNotKnown {
                    cause: *cause,
                    actor: by,
                });
            }
        }
        if self.last.is_none_or(|last| event.at <= last) {
            return Err(ClockErrorV1::GeneratedNotLater(event.id));
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "generated_tests.rs"]
mod tests;
