//! Sampling shares the dispatch owner; it is never a client strategy view.
use super::CarrySessionV1;
use crate::{account::native_currency::*, session::causal_clock::*};

impl CarrySessionV1 {
    pub fn enable_observations(&mut self, plan: FinancialObservationPlanV1) -> FinancialResult<()> {
        self.enable_budgeted_observations(FinancialObservationPlan::V1(plan))
    }

    pub fn enable_budgeted_observations(
        &mut self,
        plan: FinancialObservationPlan,
    ) -> FinancialResult<()> {
        if self.frontier.is_some()
            || self.observations.is_some()
            || self.poisoned
            || self.durable_identity.is_some()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "observations before session advance only",
            ));
        }
        plan.validate(self.frame.as_of)?;
        let opening = plan.clocks().opening_at;
        if self.financial.values().any(|op| op.available_at < opening)
            || self
                .economic
                .values()
                .any(|event| event.available_at < opening)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "observation opening after input event",
            ));
        }
        self.observations = Some(FinancialObservationHistoryV1::new_budgeted(
            plan,
            self.frame.as_of,
        )?);
        self.capture_observation(FinancialObservationClockV1::boundary(opening, 0))
    }

    pub fn observation_history(&self) -> Option<&FinancialObservationHistoryV1> {
        self.observations.as_ref()
    }

    pub(crate) fn capture_observation(
        &mut self,
        clock: FinancialObservationClockV1,
    ) -> FinancialResult<()> {
        #[cfg(feature = "runtime-profiling")]
        let _profile = crate::runtime_profile::Span::new("financial.observation_capture", 1);
        let Some(mut history) = self.observations.take() else {
            return Ok(());
        };
        let frame = self.product_frame(&self.state, &self.frame, clock.sampled_at);
        let result = history.capture(&self.account, &frame, clock);
        self.observations = Some(history);
        if result.is_err() && self.frontier.is_some() {
            self.poisoned = true;
            Err(FinancialErrorV1::CommittedOutputIncomplete)
        } else {
            result
        }
    }

    pub(crate) fn flush_observation_grids(
        &mut self,
        cutoff: i64,
        inclusive: bool,
    ) -> FinancialResult<()> {
        while let Some(at) = self.observations.as_ref().and_then(|h| h.next_grid()) {
            if at > cutoff || (!inclusive && at == cutoff) {
                break;
            }
            self.capture_observation(FinancialObservationClockV1::boundary(at, 4))?;
            self.observations
                .as_mut()
                .expect("observation owner")
                .grid_cursor += 1;
        }
        Ok(())
    }

    pub fn finish_observations(&mut self, horizon: i64) -> FinancialResult<()> {
        if self.observations.as_ref().is_none_or(|h| h.complete) {
            return Ok(());
        }
        if self.poisoned || self.frontier != Some(horizon) {
            return Err(FinancialErrorV1::InvalidInput(
                "observation completion frontier",
            ));
        }
        self.flush_observation_grids(horizon, true)?;
        self.capture_observation(FinancialObservationClockV1::boundary(horizon, 5))?;
        self.observations
            .as_mut()
            .expect("observation owner")
            .complete = true;
        Ok(())
    }

    pub(super) fn observation_dispatch_start(
        &mut self,
        node: &ClockEventV1,
    ) -> FinancialResult<bool> {
        if self.observations.is_none() {
            return Ok(false);
        }
        self.flush_observation_grids(node.at.ts.0, false)?;
        let flow = self.financial.get(&node.id.0).is_some_and(|op| {
            matches!(op.kind, FinancialOperationKindV1::Capital { .. })
                && !self.account.applied.contains_key(&op.operation_id)
        });
        if flow {
            self.capture_observation(observation_clock(node, 2))?;
        }
        Ok(flow)
    }

    pub(super) fn observation_dispatch_end(
        &mut self,
        node: &ClockEventV1,
        flow: bool,
    ) -> FinancialResult<()> {
        if flow
            || self
                .observations
                .as_ref()
                .is_some_and(|h| h.plan.capture_events)
        {
            if self
                .capture_observation(observation_clock(node, if flow { 3 } else { 1 }))
                .is_err()
            {
                self.poisoned = true;
                return Err(FinancialErrorV1::CommittedOutputIncomplete);
            }
        }
        Ok(())
    }
}

fn observation_clock(node: &ClockEventV1, kind: u8) -> FinancialObservationClockV1 {
    FinancialObservationClockV1 {
        sampled_at: node.at.ts.0,
        economic_at: node.times.economic.0,
        available_at: node.times.available.0,
        received_at: node.times.received.0,
        event_id: node.id.0,
        source_id: node.source.0,
        source_sequence: node.source_sequence,
        kind,
    }
}
