use super::super::*;

fn config() -> ClockConfigV1 {
    ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: 64,
        max_causes_per_event: 8,
        max_events_per_timestamp: 32,
        max_microstep: 32,
    }
}

fn event(id: u64, ts: i64, microstep: u32) -> ClockEventV1 {
    ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1(id),
        source_sequence: 1,
        actor: ActorV1::Exchange,
        times: EventTimesV1 {
            economic: TimestampNs(ts),
            available: TimestampNs(ts),
            received: TimestampNs(ts),
        },
        at: ClockInstantV1 {
            ts: TimestampNs(ts),
            microstep,
        },
        phase: ClockPhaseV1::Execution,
        causes: vec![EventIdV1(1)],
    }
}

fn ready(limits: ClockConfigV1, actor: ActorV1) -> CausalClock {
    let mut root = event(1, 10, 0);
    root.actor = actor;
    root.phase = ClockPhaseV1::Observation;
    root.causes.clear();
    let mut clock = CausalClock::new(limits).unwrap();
    clock.admit_batch(&[root]).unwrap();
    clock.seal_through(TimestampNs(30)).unwrap();
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(1));
    clock
}

fn rejected(original: &CausalClock, by: ActorV1, events: &[ClockEventV1], expected: ClockErrorV1) {
    let mut clock = original.clone();
    assert_eq!(
        clock.schedule_generated_batch(by, events),
        Err(expected.clone())
    );
    assert_eq!(&clock, original);
    if let [event] = events {
        assert_eq!(clock.schedule_generated(by, event.clone()), Err(expected));
        assert_eq!(&clock, original);
    }
}

fn drain(clock: &mut CausalClock) -> Vec<ClockEventV1> {
    let mut trace = Vec::new();
    while let Some(event) = clock.pop_next().unwrap() {
        trace.push(event);
    }
    trace
}

#[test]
fn empty_generated_batch_is_a_noop_without_frontiers_or_spare_capacity() {
    let mut limits = config();
    limits.max_events = 1;
    for mut clock in [
        CausalClock::new(limits).unwrap(),
        ready(limits, ActorV1::Exchange),
    ] {
        let original = clock.clone();
        for by in [ActorV1::Exchange, ActorV1::Native, ActorV1::Client] {
            assert_eq!(clock.schedule_generated_batch(by, &[]), Ok(()));
            assert_eq!(clock, original);
        }
    }
}

#[test]
fn generated_batch_matches_sequential_admission_and_exact_dispatch_trace() {
    let mut decision = event(20, 10, 1);
    decision.phase = ClockPhaseV1::Decision;
    decision.source_sequence = 2;
    let mut observation = event(21, 10, 1);
    observation.phase = ClockPhaseV1::Observation;
    observation.source = decision.source;
    let mut arrival = event(23, 10, 2);
    arrival.phase = ClockPhaseV1::CommandArrival;
    arrival.actor = ActorV1::Native;
    let mut later = event(22, 12, 0);
    later.actor = ActorV1::Client;
    let events = [decision, later, arrival, observation];
    for by in [ActorV1::Exchange, ActorV1::Native, ActorV1::Client] {
        for rotation in 0..events.len() {
            let mut events = events.to_vec();
            events.rotate_left(rotation);
            let mut batched = ready(config(), by);
            let mut sequential = batched.clone();
            for event in &events {
                sequential.schedule_generated(by, event.clone()).unwrap();
            }
            batched.schedule_generated_batch(by, &events).unwrap();
            assert_eq!(batched, sequential);
            assert_eq!(batched.pending_len(), 4);
            assert_eq!(batched.dispatched_count(), 1);
            let batched_trace = drain(&mut batched);
            assert_eq!(
                batched_trace
                    .iter()
                    .map(|event| event.id.0)
                    .collect::<Vec<_>>(),
                vec![21, 20, 23, 22]
            );
            assert_eq!(batched_trace, drain(&mut sequential));
            assert_eq!(batched, sequential);
            assert_eq!(batched.dispatched_count(), 5);
            batched.reset();
            assert_eq!(batched.dispatched_count(), 0);
        }
    }
}

#[test]
fn generated_batch_rejects_unknown_pending_and_new_batch_causes_atomically() {
    let mut clock = ready(config(), ActorV1::Exchange);
    let mut pending = event(2, 31, 0);
    pending.causes.clear();
    clock.admit_batch(&[pending]).unwrap();
    let first = event(10, 11, 0);
    for (cause, expected) in [
        (99, ClockErrorV1::UnknownCause(EventIdV1(99))),
        (2, ClockErrorV1::UndispatchedCause(EventIdV1(2))),
        (10, ClockErrorV1::UnknownCause(EventIdV1(10))),
        (11, ClockErrorV1::UnknownCause(EventIdV1(11))),
    ] {
        let mut second = event(11, 12, 0);
        second.causes.push(EventIdV1(cause));
        rejected(
            &clock,
            ActorV1::Exchange,
            &[first.clone(), second.clone()],
            expected.clone(),
        );
        rejected(
            &clock,
            ActorV1::Exchange,
            &[second, first.clone()],
            expected,
        );
    }
}

#[test]
fn singleton_generated_error_precedence_is_unchanged() {
    let mut limits = config();
    limits.max_events = 1;
    limits.max_causes_per_event = 2;
    let fresh = CausalClock::new(limits).unwrap();
    let full = ready(limits, ActorV1::Exchange);
    let mut child = event(2, 10, 0);
    child.phase = ClockPhaseV1::Auction;
    child.causes.clear();
    rejected(
        &fresh,
        ActorV1::Native,
        &[child.clone()],
        ClockErrorV1::GeneratedWithoutCause(child.id),
    );
    child.causes = vec![EventIdV1(99); 3];
    rejected(
        &fresh,
        ActorV1::Native,
        &[child.clone()],
        ClockErrorV1::CauseCapacityExceeded(child.id),
    );
    child.causes.truncate(1);
    rejected(
        &fresh,
        ActorV1::Native,
        &[child.clone()],
        ClockErrorV1::UnknownActorFrontier(ActorV1::Native),
    );
    rejected(
        &full,
        ActorV1::Exchange,
        &[child.clone()],
        ClockErrorV1::UnknownCause(EventIdV1(99)),
    );
    child.causes = vec![EventIdV1(1)];
    rejected(
        &full,
        ActorV1::Exchange,
        &[child.clone()],
        ClockErrorV1::GeneratedNotLater(child.id),
    );
    child.at.microstep = 1;
    rejected(
        &full,
        ActorV1::Exchange,
        &[child],
        ClockErrorV1::CapacityExceeded,
    );
}

#[test]
fn malformed_generated_suffixes_leave_no_valid_prefix_admitted() {
    let clock = ready(config(), ActorV1::Exchange);
    let first = event(10, 11, 0);
    let mut cases = Vec::new();
    let mut bad = event(11, 12, 0);
    bad.phase = ClockPhaseV1::Auction;
    cases.push((bad, ClockErrorV1::UnsupportedPhase(ClockPhaseV1::Auction)));
    let mut bad = event(11, 12, 33);
    cases.push((bad.clone(), ClockErrorV1::MicrostepLimitExceeded(bad.id)));
    bad.at.microstep = 0;
    bad.times.received = TimestampNs(11);
    cases.push((bad.clone(), ClockErrorV1::InvalidReceiveTime(bad.id)));
    bad.times.available = TimestampNs(13);
    bad.times.received = TimestampNs(13);
    cases.push((bad.clone(), ClockErrorV1::BeforeAvailability(bad.id)));
    bad = event(11, 12, 0);
    bad.times.economic = TimestampNs(13);
    cases.push((bad.clone(), ClockErrorV1::BeforeEconomicTime(bad.id)));
    bad = event(11, 12, 0);
    bad.causes.clear();
    cases.push((bad.clone(), ClockErrorV1::GeneratedWithoutCause(bad.id)));
    bad.causes = vec![EventIdV1(1); 9];
    cases.push((bad.clone(), ClockErrorV1::CauseCapacityExceeded(bad.id)));
    bad = event(11, 10, 0);
    cases.push((bad.clone(), ClockErrorV1::GeneratedNotLater(bad.id)));
    cases.push((first.clone(), ClockErrorV1::DuplicateEvent(first.id)));
    cases.push((event(1, 12, 0), ClockErrorV1::DuplicateEvent(EventIdV1(1))));
    bad = event(11, 12, 0);
    bad.source = first.source;
    cases.push((
        bad.clone(),
        ClockErrorV1::DuplicateSourceSequence(first.source, 1),
    ));
    bad.source = SourceIdV1(1);
    cases.push((
        bad.clone(),
        ClockErrorV1::DuplicateSourceSequence(bad.source, 1),
    ));
    bad.source_sequence = 0;
    cases.push((
        bad,
        ClockErrorV1::RetrogradeDependency {
            cause: EventIdV1(11),
            event: EventIdV1(1),
        },
    ));
    for (bad, expected) in cases {
        let mut sequential = clock.clone();
        sequential
            .schedule_generated(ActorV1::Exchange, first.clone())
            .unwrap();
        rejected(
            &sequential,
            ActorV1::Exchange,
            std::slice::from_ref(&bad),
            expected.clone(),
        );
        let mut retried = clock.clone();
        assert_eq!(
            retried.schedule_generated_batch(ActorV1::Exchange, &[first.clone(), bad]),
            Err(expected)
        );
        assert_eq!(retried, clock);
        retried
            .schedule_generated_batch(ActorV1::Exchange, std::slice::from_ref(&first))
            .unwrap();
        assert_eq!(retried, sequential);
        assert_eq!(drain(&mut retried), drain(&mut sequential));
    }
}

#[test]
fn aggregate_generated_limits_are_atomic_and_retry_matches_sequential_prefix() {
    for timestamp_limit in [false, true] {
        let mut limits = config();
        let expected = if timestamp_limit {
            limits.max_events_per_timestamp = 2;
            ClockErrorV1::TimestampCapacityExceeded(TimestampNs(10))
        } else {
            limits.max_events = 2;
            ClockErrorV1::CapacityExceeded
        };
        let original = ready(limits, ActorV1::Exchange);
        let events = [event(10, 10, 1), event(11, 10, 1)];
        let mut clock = original.clone();
        assert_eq!(
            clock.schedule_generated_batch(ActorV1::Exchange, &events),
            Err(expected.clone())
        );
        assert_eq!(clock, original);
        let mut sequential = original.clone();
        sequential
            .schedule_generated(ActorV1::Exchange, events[0].clone())
            .unwrap();
        assert_eq!(
            sequential.schedule_generated(ActorV1::Exchange, events[1].clone()),
            Err(expected)
        );
        clock
            .schedule_generated_batch(ActorV1::Exchange, &events[..1])
            .unwrap();
        assert_eq!(clock, sequential);
        assert_eq!(drain(&mut clock), drain(&mut sequential));
    }
}

#[test]
fn generated_batch_checks_generator_receipt_and_target_actor_visibility() {
    let mut wake = event(1, 10, 0);
    wake.actor = ActorV1::Client;
    wake.phase = ClockPhaseV1::Observation;
    wake.causes.clear();
    let mut fill = event(2, 10, 0);
    fill.times.received = TimestampNs(12);
    fill.causes.clear();
    let mut later_wake = event(3, 10, 0);
    later_wake.actor = ActorV1::Client;
    later_wake.phase = ClockPhaseV1::Decision;
    later_wake.causes.clear();
    let mut clock = CausalClock::new(config()).unwrap();
    clock.admit_batch(&[wake, fill, later_wake]).unwrap();
    clock.seal_through(TimestampNs(30)).unwrap();
    assert_eq!(
        drain(&mut clock)
            .iter()
            .map(|event| event.id.0)
            .collect::<Vec<_>>(),
        vec![1, 2, 3]
    );
    let first = event(10, 11, 0);
    let mut second = event(11, 12, 0);
    second.actor = ActorV1::Client;
    second.causes = vec![EventIdV1(2)];
    rejected(
        &clock,
        ActorV1::Client,
        &[first.clone(), second.clone()],
        ClockErrorV1::CauseNotKnown {
            cause: EventIdV1(2),
            actor: ActorV1::Client,
        },
    );
    let mut too_early = second.clone();
    too_early.at.ts = TimestampNs(11);
    too_early.times = first.times;
    rejected(
        &clock,
        ActorV1::Exchange,
        &[first.clone(), too_early],
        ClockErrorV1::CauseBeforeAvailability {
            cause: EventIdV1(2),
            event: second.id,
            actor: ActorV1::Client,
        },
    );
    clock
        .schedule_generated_batch(ActorV1::Exchange, &[first, second])
        .unwrap();
    assert_eq!(clock.pending_len(), 2);
}

#[test]
fn generated_batch_respects_same_instant_actor_knowledge_watermark() {
    let mut wake = event(1, 10, 0);
    wake.actor = ActorV1::Client;
    wake.phase = ClockPhaseV1::Observation;
    wake.causes.clear();
    let mut fill = event(2, 10, 0);
    fill.causes.clear();
    let mut clock = CausalClock::new(config()).unwrap();
    clock.admit_batch(&[wake, fill]).unwrap();
    clock.seal_through(TimestampNs(30)).unwrap();
    drain(&mut clock);
    let first = event(10, 11, 0);
    let mut second = event(11, 11, 0);
    second.causes = vec![EventIdV1(2)];
    rejected(
        &clock,
        ActorV1::Client,
        &[first.clone(), second.clone()],
        ClockErrorV1::CauseNotKnown {
            cause: EventIdV1(2),
            actor: ActorV1::Client,
        },
    );
    clock
        .schedule_generated_batch(ActorV1::Exchange, &[first, second])
        .unwrap();
    assert_eq!(clock.pending_len(), 2);
}
