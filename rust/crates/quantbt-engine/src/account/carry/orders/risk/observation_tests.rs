use super::{test_support::*, *};
use crate::account::carry::*;
use crate::orders::execution_v1::OrderRiskObservationSourceV1;

fn model(cash: i64, lots: i64) -> (CarrySessionV1, NativeOrderV1) {
    let (mut session, candidate) = fixture(cash, lots);
    let risk = session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap();
    risk.horizons.clear();
    risk.frame.instrument_marks[0]
        .as_mut()
        .unwrap()
        .maximum_age_ns = 10;
    session.frame = risk.frame.clone();
    (session, candidate)
}

fn enable(session: &mut CarrySessionV1) {
    session
        .configure_order_risk_observations(
            OrderRiskObservationSourceV1::CommittedCarryPricesV1,
            100,
        )
        .unwrap();
}

fn observation(value: f64, economic_at: i64, available_at: i64) -> CarryEventV1 {
    CarryEventV1 {
        event_id: 77,
        source_id: 1,
        source_sequence: 0,
        economic_at,
        available_at,
        received_at: available_at + 1,
        microstep: 0,
        revision: 9,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::MarkObservation {
            instrument: quantbt_domain::ids::InstrumentId(0),
            value,
            maximum_age_ns: 1000,
        },
    }
}

fn current(session: &CarrySessionV1, at: i64) -> RiskRequestV1 {
    let risk = session
        .order_execution
        .as_ref()
        .unwrap()
        .risk
        .as_ref()
        .unwrap();
    session.current_order_risk_request(risk, at).unwrap()
}

#[test]
fn committed_risk_default_is_fixed_and_opt_in_uses_actual_new_price() {
    let (mut session, _) = model(100, 1);
    session.process(&observation(150., 120, 120)).unwrap();
    let candidate = working_order(90, 1, 1);
    let operations = [proposed(&session, &candidate, 121)];
    assert!(
        session
            .check_order_risk(&candidate, &operations, 121)
            .is_err()
    );
    enable(&mut session);
    assert_eq!(
        session.check_order_risk(&candidate, &operations, 121),
        Ok(())
    );
    // Same cash, fill packet and margin parameters, only the committed mark
    // changes: post-fill equity 0 versus initial margin 10 must reject.
    session.process(&observation(50., 121, 121)).unwrap();
    assert!(
        session
            .check_order_risk(&candidate, &operations, 121)
            .is_err()
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn committed_risk_preserves_economic_available_revision_and_both_age_limits() {
    let (mut session, candidate) = model(20000, 0);
    enable(&mut session);
    session.process(&observation(100., 120, 125)).unwrap();
    let price = current(&session, 130).frame.instrument_marks[0].unwrap();
    assert_eq!(
        (
            price.economic_at,
            price.available_at,
            price.revision,
            price.maximum_age_ns
        ),
        (120, 125, 9, 10)
    );
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 130)], 130),
        Ok(())
    );
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 131)], 131)
            .is_err()
    );
    let mut event = observation(100., 140, 140);
    if let CarryActionV1::MarkObservation {
        ref mut maximum_age_ns,
        ..
    } = event.action
    {
        *maximum_age_ns = 2;
    }
    session.process(&event).unwrap();
    assert_eq!(
        current(&session, 142).frame.instrument_marks[0]
            .unwrap()
            .maximum_age_ns,
        2
    );
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 143)], 143)
            .is_err()
    );
}

#[test]
fn committed_risk_future_or_missing_prices_do_not_fallback() {
    let (mut session, candidate) = model(20000, 0);
    enable(&mut session);
    session.frame.instrument_marks[0]
        .as_mut()
        .unwrap()
        .available_at = 121;
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 110)], 110)
            .is_err()
    );
    session.frame.instrument_marks[0] = None;
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 110)], 110)
            .is_err()
    );
    session.frame.instrument_marks[0] = Some(FinancialPriceV1 {
        value: 100.,
        economic_at: 110,
        available_at: 110,
        revision: 5,
        maximum_age_ns: 20,
    });
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .frame
        .instrument_marks[0] = None;
    assert!(current(&session, 110).frame.instrument_marks[0].is_none());
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 110)], 110)
            .is_err()
    );
}

#[test]
fn committed_prices_do_not_refresh_rules_or_reinterpret_numeraire() {
    let (mut session, candidate) = model(20000, 0);
    session.frame.reporting_currency = ALT;
    assert!(
        session
            .configure_order_risk_observations(
                OrderRiskObservationSourceV1::CommittedCarryPricesV1,
                100
            )
            .is_err()
    );
    assert!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .risk_observations
            .is_none()
    );
    session.frame.reporting_currency = USD;
    enable(&mut session);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .maximum_age_ns = 10;
    session.process(&observation(100., 120, 120)).unwrap();
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 120)], 120)
            .is_err()
    );
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .available_at = 121;
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 120)], 120)
            .is_err()
    );
}

#[test]
fn risk_observation_rejection_and_checkpoint_leave_authority_isolated() {
    let (mut session, _) = model(20000, 0);
    enable(&mut session);
    let before = session.frame.clone();
    let account = session.account.state().clone();
    let generation = session.order_execution.as_ref().unwrap().generation;
    let mut invalid = observation(50., 120, 120);
    invalid.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 1,
        source_id: 99,
    });
    assert!(session.process(&invalid).is_err());
    assert_eq!(session.frame, before);
    assert_eq!(session.account.state(), &account);
    assert_eq!(
        session.order_execution.as_ref().unwrap().generation,
        generation
    );
    let mut checkpoint = session.checkpoint().unwrap();
    session.process(&observation(150., 120, 120)).unwrap();
    assert_eq!(
        current(&checkpoint, 120).frame.instrument_marks[0],
        before.instrument_marks[0]
    );
    checkpoint.process(&observation(150., 120, 120)).unwrap();
    assert_eq!(current(&session, 120), current(&checkpoint, 120));
    assert_eq!(session.account.state(), checkpoint.account.state());
}

#[test]
fn advanced_risk_and_duplicate_configuration_fail_before_mutation() {
    let (mut session, _) = model(20000, 0);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .horizons
        .push(200);
    assert!(
        session
            .configure_order_risk_observations(
                OrderRiskObservationSourceV1::CommittedCarryPricesV1,
                100
            )
            .is_err()
    );
    assert!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .risk_observations
            .is_none()
    );
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .horizons
        .clear();
    enable(&mut session);
    assert!(
        session
            .configure_order_risk_observations(
                OrderRiskObservationSourceV1::CommittedCarryPricesV1,
                100
            )
            .is_err()
    );
}

#[test]
fn v2_live_due_horizons_preserve_policy_and_actual_price_clocks() {
    let (mut session, candidate) = model(20000, 0);
    let risk = session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap();
    risk.horizons = vec![150, 200];
    risk.obligations.push(RiskObligationV1 {
        obligation_id: 19,
        account: A,
        currency: USD,
        count: 10,
        due_at: 150,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    session
        .configure_order_risk_observations(
            OrderRiskObservationSourceV1::CommittedCarryPricesV2,
            100,
        )
        .unwrap();
    session.process(&observation(105., 120, 125)).unwrap();
    let projected = current(&session, 130);
    assert_eq!(projected.horizons, vec![150, 200]);
    assert_eq!(projected.obligations[0].due_at, 150);
    assert_eq!(projected.obligations[0].available_at, 100);
    let price = projected.frame.instrument_marks[0].unwrap();
    assert_eq!(
        (
            price.value,
            price.economic_at,
            price.available_at,
            price.revision,
            price.maximum_age_ns
        ),
        (105., 120, 125, 9, 10)
    );
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 130)], 130),
        Ok(())
    );
    assert!(
        session
            .check_order_risk(&candidate, &[proposed(&session, &candidate, 131)], 131)
            .is_err()
    );
    assert_eq!(current(&session, 201).horizons, vec![201]);
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn v2_cannot_reinterpret_scenario_profiles_or_mutate_on_refusal() {
    let (mut session, _) = model(20000, 0);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .method = RiskMethodV1::Scenario;
    let before = session.account.state().clone();
    assert!(
        session
            .configure_order_risk_observations(
                OrderRiskObservationSourceV1::CommittedCarryPricesV2,
                100
            )
            .is_err()
    );
    assert!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .risk_observations
            .is_none()
    );
    assert_eq!(session.account.state(), &before);
}

#[test]
fn v1_and_v2_share_price_law_without_changing_existing_v1_state() {
    let (mut legacy, _) = model(20000, 0);
    let (mut extended, _) = model(20000, 0);
    enable(&mut legacy);
    extended
        .configure_order_risk_observations(
            OrderRiskObservationSourceV1::CommittedCarryPricesV2,
            100,
        )
        .unwrap();
    legacy.process(&observation(99., 120, 125)).unwrap();
    extended.process(&observation(99., 120, 125)).unwrap();
    assert_eq!(current(&legacy, 130), current(&extended, 130));
    let saved = extended.checkpoint().unwrap();
    extended.process(&observation(80., 131, 132)).unwrap();
    assert_eq!(current(&saved, 130), current(&legacy, 130));
    assert_ne!(current(&saved, 132), current(&extended, 132));
    assert_eq!(legacy.account.operation_count(), 0);
    assert_eq!(extended.account.operation_count(), 0);
}

#[test]
fn v2_package_native_and_received_prices_have_separate_authority() {
    let (mut session, _) = model(20000, 0);
    let original = session.frame.clone();
    // A physical observation can precede package initialization while its
    // receipt is still delayed. Initialization must use saved original inputs.
    session.process(&observation(150., 120, 120)).unwrap();
    session
        .configure_order_risk_observations_v2(&original, 100)
        .unwrap();
    let policy = session
        .order_execution
        .as_ref()
        .unwrap()
        .risk
        .as_ref()
        .unwrap()
        .as_ref()
        .clone();
    let native = session
        .package_live_risk_v2(&policy, 125, true)
        .unwrap()
        .unwrap();
    let client = session
        .package_live_risk_v2(&policy, 125, false)
        .unwrap()
        .unwrap();
    assert_eq!(native.frame.instrument_marks[0].unwrap().value, 150.);
    assert_eq!(client.frame.instrument_marks[0].unwrap().value, 100.);
    assert_eq!(client.frame.instrument_marks[0].unwrap().economic_at, 100);
    assert_eq!(client.frame.instrument_marks[0].unwrap().maximum_age_ns, 10);
    // Receiving the real source allows that same source quote, not hidden data.
    session
        .order_execution
        .as_mut()
        .unwrap()
        .package_client_display_frame = Some(session.frame.clone());
    let received = session
        .package_live_risk_v2(&policy, 125, false)
        .unwrap()
        .unwrap();
    assert_eq!(received.frame, native.frame);
    assert_eq!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .risk
            .as_ref()
            .unwrap()
            .as_ref(),
        &policy
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn v2_package_price_projection_never_overwrites_age_policy_or_due_horizons() {
    let (mut session, _) = model(20000, 0);
    let original = session.frame.clone();
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .horizons = vec![150, 200];
    session
        .configure_order_risk_observations_v2(&original, 100)
        .unwrap();
    let policy = session
        .order_execution
        .as_ref()
        .unwrap()
        .risk
        .as_ref()
        .unwrap()
        .as_ref()
        .clone();
    let mut first = observation(105., 120, 120);
    if let CarryActionV1::MarkObservation {
        ref mut maximum_age_ns,
        ..
    } = first.action
    {
        *maximum_age_ns = 2;
    }
    session.process(&first).unwrap();
    assert_eq!(
        session
            .package_live_risk_v2(&policy, 122, true)
            .unwrap()
            .unwrap()
            .frame
            .instrument_marks[0]
            .unwrap()
            .maximum_age_ns,
        2
    );
    let mut next = observation(110., 123, 123);
    next.event_id = 78;
    next.source_sequence = 1;
    session.process(&next).unwrap();
    let current = session
        .package_live_risk_v2(&policy, 130, true)
        .unwrap()
        .unwrap();
    assert_eq!(
        current.frame.instrument_marks[0].unwrap().maximum_age_ns,
        10
    );
    assert_eq!(current.horizons, vec![150, 200]);
    assert_eq!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .risk
            .as_ref()
            .unwrap()
            .as_ref(),
        &policy
    );
    let mut unsupported = policy.clone();
    unsupported.profiles[0].method = RiskMethodV1::Scenario;
    assert!(
        session
            .package_live_risk_v2(&unsupported, 130, true)
            .is_err()
    );
    assert_eq!(session.account.operation_count(), 0);
}
