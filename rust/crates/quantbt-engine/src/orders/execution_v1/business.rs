//! Declared modeled venue responses: identities and clocks, never executions.
use crate::account::native_currency::{FinancialErrorV1, FinancialResult};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum OrderBusinessOutcomeV1 {
    PlaceAccepted,
    PlaceRejected,
    CancelRejected,
    CancelAccepted,
    // Append variants to keep the encoded values of existing responses stable.
    AmendAccepted,
    AmendRejected,
    PlaceRateLimited,
}

#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderBusinessResponseV1 {
    pub event_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
    pub economic_at: i64,
    pub effective_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub microstep: u32,
    pub command_id: u64,
    pub order_id: u64,
    pub revision_id: u64,
    pub outcome: OrderBusinessOutcomeV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct OrderBusinessResponsePlanV1 {
    pub responses: Vec<OrderBusinessResponseV1>,
    pub capture_frontiers: bool,
    pub maximum_frontiers: usize,
}

impl OrderBusinessResponsePlanV1 {
    pub fn validate(&self) -> FinancialResult<()> {
        if self.responses.len() > 4096
            || self.maximum_frontiers == 0
            || self.maximum_frontiers > 4096
            || (self.responses.is_empty() && !self.capture_frontiers)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "business response plan bounds",
            ));
        }
        let mut events = std::collections::BTreeMap::new();
        let mut commands = std::collections::BTreeMap::new();
        let mut sequences = std::collections::BTreeMap::new();
        for row in &self.responses {
            if row.event_id >= (1 << 56)
                || row.source_id == 0
                || row.source_id >= (1 << 63)
                || row.order_id > i64::MAX as u64
                || row.economic_at > row.effective_at
                || row.effective_at != row.available_at
                || row.available_at > row.received_at
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "business response identity/clocks",
                ));
            }
            for old in [
                events.insert(row.event_id, row),
                commands.insert(row.command_id, row),
                sequences.insert((row.source_id, row.source_sequence), row),
            ] {
                if old.is_some_and(|old| old != row) {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn response() -> OrderBusinessResponseV1 {
        OrderBusinessResponseV1 {
            event_id: 1,
            source_id: 2,
            source_sequence: 0,
            economic_at: 4,
            effective_at: 5,
            available_at: 5,
            received_at: 6,
            microstep: 0,
            command_id: 10,
            order_id: 20,
            revision_id: 0,
            outcome: OrderBusinessOutcomeV1::PlaceRejected,
        }
    }

    #[test]
    fn modeled_response_identity_and_clocks_fail_closed() {
        let mut plan = OrderBusinessResponsePlanV1 {
            responses: vec![response()],
            capture_frontiers: true,
            maximum_frontiers: 16,
        };
        assert_eq!(plan.validate(), Ok(()));
        plan.responses.push(response());
        assert_eq!(plan.validate(), Ok(()));
        plan.responses[1].outcome = OrderBusinessOutcomeV1::PlaceAccepted;
        assert_eq!(plan.validate(), Err(FinancialErrorV1::DuplicateConflict));
        plan.responses.truncate(1);
        plan.responses[0].received_at = 4;
        assert!(plan.validate().is_err());
    }
}
