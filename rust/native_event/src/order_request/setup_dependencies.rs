//! Causal initialization edges, shared by every modeled order composition.
use super::{guards::SETUP_ID, *};

pub(super) const LIQUIDITY_SETUP_ID: u64 = LIQUIDITY_SETUP_EVENT_ID;
pub(super) const ALGORITHM_SETUP_ID: u64 = SETUP_ID + (1 << 53);

pub(super) fn bind(
    added: &mut [CarryEventV1],
    risk: Option<OrderRiskObservationSourceV1>,
    liquidity: bool,
    algorithm: bool,
) {
    let risk_id = risk_observations::setup_id(risk);
    for event in added {
        let id = event.event_id;
        if risk.is_some() && id != SETUP_ID && id != risk_id {
            add(event, risk_id);
        }
        if liquidity
            && id != SETUP_ID
            && id != LIQUIDITY_SETUP_ID
            && !(risk.is_some() && id == risk_id)
        {
            add(event, LIQUIDITY_SETUP_ID);
        }
        if algorithm
            && id != SETUP_ID
            && id != LIQUIDITY_SETUP_ID
            && id != ALGORITHM_SETUP_ID
            && !(risk.is_some() && id == risk_id)
        {
            add(event, ALGORITHM_SETUP_ID);
        }
    }
}

fn add(event: &mut CarryEventV1, dependency: u64) {
    if !event.causes.contains(&dependency) {
        event.causes.push(dependency);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;

    fn acyclic(events: &[CarryEventV1]) -> bool {
        let mut visited = BTreeSet::new();
        loop {
            let before = visited.len();
            for event in events {
                if event.causes.iter().all(|id| visited.contains(id)) {
                    visited.insert(event.event_id);
                }
            }
            if visited.len() == events.len() {
                return true;
            }
            if visited.len() == before {
                return false;
            }
        }
    }

    #[test]
    fn v2_combined_setup_is_acyclic_idempotent_and_preserves_all_clocks() {
        let source = Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2);
        let risk_id = risk_observations::setup_id(source);
        let package_id = SETUP_ID + (1 << 52);
        assert_ne!(risk_id, package_id);
        let mut events = vec![
            internal(SETUP_ID, 7, OrderActionV1::Decision { decision_id: 0 }),
            internal(
                risk_id,
                7,
                OrderActionV1::ConfigureRiskObservations(source.unwrap()),
            ),
            internal(
                LIQUIDITY_SETUP_ID,
                7,
                OrderActionV1::Decision { decision_id: 1 },
            ),
            internal(
                ALGORITHM_SETUP_ID,
                7,
                OrderActionV1::Decision { decision_id: 2 },
            ),
            internal(package_id, 7, OrderActionV1::ConfigurePackages(Vec::new())),
            internal(10, 8, OrderActionV1::Decision { decision_id: 3 }),
        ];
        assert!(packages::configuration(&events[1]));
        // This is the actual package merge rule: depend on preceding configs.
        events[4].causes = vec![SETUP_ID, risk_id, LIQUIDITY_SETUP_ID, ALGORITHM_SETUP_ID];
        events[5].causes.push(package_id);
        let original = events.clone();
        bind(&mut events, source, true, true);
        let once = events.clone();
        bind(&mut events, source, true, true);
        assert_eq!(events, once);
        assert!(acyclic(&events));
        for (before, after) in original.iter().zip(&events) {
            let mut expected = after.clone();
            expected.causes = before.causes.clone();
            assert_eq!(*before, expected);
            assert_eq!(
                after.causes.len(),
                after.causes.iter().collect::<BTreeSet<_>>().len()
            );
        }
        assert_eq!(events[1].causes, vec![SETUP_ID]);
    }

    #[test]
    fn ordinary_v1_keeps_its_original_namespace_and_edges() {
        let source = Some(OrderRiskObservationSourceV1::CommittedCarryPricesV1);
        let risk_id = risk_observations::setup_id(source);
        assert_eq!(risk_id, SETUP_ID + (1 << 52));
        let mut events = vec![
            internal(SETUP_ID, 7, OrderActionV1::Decision { decision_id: 0 }),
            internal(
                risk_id,
                7,
                OrderActionV1::ConfigureRiskObservations(source.unwrap()),
            ),
            internal(10, 8, OrderActionV1::Decision { decision_id: 1 }),
        ];
        let mut expected = events.clone();
        expected[2].causes.push(risk_id);
        bind(&mut events, source, false, false);
        assert_eq!(events, expected);
        assert!(acyclic(&events));
    }

    #[test]
    fn absent_risk_does_not_relabel_existing_liquidity_algorithm_dependencies() {
        let mut events = vec![
            internal(SETUP_ID, 7, OrderActionV1::Decision { decision_id: 0 }),
            internal(
                LIQUIDITY_SETUP_ID,
                7,
                OrderActionV1::Decision { decision_id: 1 },
            ),
            internal(
                ALGORITHM_SETUP_ID,
                7,
                OrderActionV1::Decision { decision_id: 2 },
            ),
            internal(10, 8, OrderActionV1::Decision { decision_id: 3 }),
        ];
        bind(&mut events, None, true, true);
        assert_eq!(events[0].causes, Vec::<u64>::new());
        assert_eq!(events[1].causes, vec![SETUP_ID]);
        assert_eq!(events[2].causes, vec![SETUP_ID, LIQUIDITY_SETUP_ID]);
        assert_eq!(
            events[3].causes,
            vec![SETUP_ID, LIQUIDITY_SETUP_ID, ALGORITHM_SETUP_ID]
        );
        assert!(acyclic(&events));
    }
}
