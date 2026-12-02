use super::*;

fn config() -> ClockConfigV1 {
    ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: 512,
        max_causes_per_event: 8,
        max_events_per_timestamp: 128,
        max_microstep: 32,
    }
}

fn instant(ts: i64, microstep: u32) -> ClockInstantV1 {
    ClockInstantV1 {
        ts: TimestampNs(ts),
        microstep,
    }
}

fn times(economic: i64, available: i64, received: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(economic),
        available: TimestampNs(available),
        received: TimestampNs(received),
    }
}

fn event(id: u64, source: u64, seq: u64, ts: i64, phase: ClockPhaseV1) -> ClockEventV1 {
    ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1(source),
        source_sequence: seq,
        actor: ActorV1::Exchange,
        times: times(ts, ts, ts),
        at: instant(ts, 0),
        phase,
        causes: Vec::new(),
    }
}

fn loaded(events: &[ClockEventV1], cutoff: i64) -> CausalClock {
    let mut clock = CausalClock::new(config()).unwrap();
    clock.admit_batch(events).unwrap();
    clock.seal_through(TimestampNs(cutoff)).unwrap();
    clock
}

fn drain(clock: &mut CausalClock) -> Vec<u64> {
    let mut ids = Vec::new();
    while let Some(event) = clock.pop_next().unwrap() {
        ids.push(event.id.0);
    }
    ids
}

#[test]
fn typed_policy_and_unknown_or_unsupported_phases_fail_closed() {
    assert_eq!(
        PhasePolicyIdV1::try_from(1),
        Ok(PhasePolicyIdV1::BoundaryFirstV1)
    );
    assert_eq!(
        PhasePolicyIdV1::try_from(0),
        Err(ClockErrorV1::UnknownPhasePolicy(0))
    );
    assert_eq!(
        ClockPhaseV1::try_from(999),
        Err(ClockErrorV1::UnknownPhase(999))
    );
    assert_eq!(ClockPhaseV1::try_from(10), Ok(ClockPhaseV1::Auction));
    let mut clock = CausalClock::new(config()).unwrap();
    let original = clock.clone();
    assert_eq!(
        clock.admit_batch(&[
            event(1, 1, 0, 10, ClockPhaseV1::Execution),
            event(2, 2, 0, 10, ClockPhaseV1::Auction),
        ]),
        Err(ClockErrorV1::UnsupportedPhase(ClockPhaseV1::Auction))
    );
    assert_eq!(clock, original);
    assert_eq!(clock.version(), 1);
}

#[test]
fn boundary_policy_has_an_independent_exact_golden_not_source_or_id_order() {
    let events = [
        event(1, 1, 0, 10, ClockPhaseV1::Execution),
        event(22, 10, 0, 10, ClockPhaseV1::CancelEffective),
        event(21, 20, 0, 10, ClockPhaseV1::ExpiryBoundary),
        event(20, 30, 0, 10, ClockPhaseV1::FundingBoundary),
    ];
    assert_eq!(drain(&mut loaded(&events, 10)), vec![20, 21, 22, 1]);
}

#[test]
fn physical_phases_reject_dispatch_before_economic_time_for_every_actor_atomically() {
    for phase in [
        ClockPhaseV1::Execution,
        ClockPhaseV1::FundingBoundary,
        ClockPhaseV1::ExpiryBoundary,
        ClockPhaseV1::CancelEffective,
        ClockPhaseV1::CommandArrival,
    ] {
        for actor in [ActorV1::Exchange, ActorV1::Native, ActorV1::Client] {
            for microstep in [0, 32] {
                let mut physical = event(1, 1, 1, 9, phase);
                physical.actor = actor;
                physical.times = times(10, 9, 9);
                physical.at.microstep = microstep;
                let mut announcement = event(100, 100, 1, 9, ClockPhaseV1::Observation);
                announcement.times = times(10, 9, 9);
                let mut clock = CausalClock::new(config()).unwrap();
                let original = clock.clone();
                assert_eq!(
                    clock.admit_batch(&[announcement, physical]),
                    Err(ClockErrorV1::BeforeEconomicTime(EventIdV1(1))),
                    "phase {phase:?}, actor {actor:?}, microstep {microstep}"
                );
                assert_eq!(clock, original);
            }
        }
    }
}

#[test]
fn generated_physical_phases_cannot_substitute_knowledge_or_microsteps_for_effective_time() {
    for phase in [
        ClockPhaseV1::Execution,
        ClockPhaseV1::FundingBoundary,
        ClockPhaseV1::ExpiryBoundary,
        ClockPhaseV1::CancelEffective,
        ClockPhaseV1::CommandArrival,
    ] {
        for actor in [ActorV1::Exchange, ActorV1::Native, ActorV1::Client] {
            let mut cause = event(1, 1, 1, 8, ClockPhaseV1::Execution);
            cause.actor = actor;
            let mut clock = loaded(&[cause], 10);
            assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(1));
            let mut child = event(2, 2, 1, 9, phase);
            child.actor = actor;
            child.times = times(10, 9, 9);
            child.causes = vec![EventIdV1(1)];
            let original = clock.clone();
            assert_eq!(
                clock.schedule_generated(actor, child.clone()),
                Err(ClockErrorV1::BeforeEconomicTime(EventIdV1(2)))
            );
            assert_eq!(clock, original);
            child.at = instant(10, 0);
            clock.schedule_generated(actor, child).unwrap();
            let dispatched = clock.pop_next().unwrap().unwrap();
            assert_eq!(dispatched.id, EventIdV1(2));
            assert_eq!(dispatched.at, instant(10, 0));
        }
    }
}

#[test]
fn future_effective_announcement_precedes_physical_boundaries_without_early_execution() {
    let mut announcement = event(100, 100, 1, 9, ClockPhaseV1::Observation);
    announcement.actor = ActorV1::Client;
    announcement.times = times(20, 9, 9);
    let row = ObservationV1 {
        id: announcement.id,
        times: announcement.times,
        revision: 0,
        corrects: None,
    };
    let mut tape = vec![announcement];
    for (id, phase) in [
        (1, ClockPhaseV1::Execution),
        (2, ClockPhaseV1::FundingBoundary),
        (3, ClockPhaseV1::ExpiryBoundary),
        (4, ClockPhaseV1::CancelEffective),
        (5, ClockPhaseV1::CommandArrival),
    ] {
        let mut physical = event(id, id, 1, 10, phase);
        physical.times = times(10, 9, 9);
        tape.push(physical);
    }
    let mut clock = loaded(&tape, 9);
    assert_eq!(drain(&mut clock), vec![100]);
    assert_eq!(
        clock
            .known_observations(ActorV1::Client, &[row])
            .map(|row| row.id.0)
            .collect::<Vec<_>>(),
        vec![100]
    );
    assert_eq!(clock.pending_len(), 5);
    clock.seal_through(TimestampNs(10)).unwrap();
    assert_eq!(drain(&mut clock), vec![2, 3, 4, 5, 1]);

    let mut late = event(6, 6, 1, 13, ClockPhaseV1::Execution);
    late.actor = ActorV1::Client;
    late.times = times(10, 12, 13);
    clock.admit_batch(&[late]).unwrap();
    clock.seal_through(TimestampNs(12)).unwrap();
    assert_eq!(clock.pop_next(), Ok(None));
    clock.seal_through(TimestampNs(13)).unwrap();
    let dispatched = clock.pop_next().unwrap().unwrap();
    assert_eq!(dispatched.id, EventIdV1(6));
    assert_eq!(dispatched.at, instant(13, 0));
    assert_eq!(dispatched.times.economic, TimestampNs(10));
}

#[test]
fn cause_and_source_sequence_override_opposing_phase_priorities() {
    let mut feedback = event(2, 1, 1, 10, ClockPhaseV1::Feedback);
    feedback.causes = vec![EventIdV1(1)];
    let mut decision = event(3, 1, 2, 10, ClockPhaseV1::Decision);
    decision.causes = vec![EventIdV1(2)];
    let mut hedge_arrival = event(4, 2, 1, 10, ClockPhaseV1::CommandArrival);
    hedge_arrival.causes = vec![EventIdV1(3)];
    let mut hedge_fill = event(5, 2, 2, 10, ClockPhaseV1::Execution);
    hedge_fill.causes = vec![EventIdV1(4)];
    let events = [
        hedge_fill,
        hedge_arrival,
        decision,
        feedback,
        event(1, 99, 1, 10, ClockPhaseV1::Execution),
    ];
    assert_eq!(drain(&mut loaded(&events, 10)), vec![1, 2, 3, 4, 5]);

    let events = [
        event(12, 7, 2, 10, ClockPhaseV1::Observation),
        event(11, 7, 1, 10, ClockPhaseV1::Decision),
    ];
    assert_eq!(drain(&mut loaded(&events, 10)), vec![11, 12]);
}

#[test]
fn explicit_source_and_self_cycles_and_unknown_causes_are_atomic_errors() {
    let mut first = event(1, 1, 1, 10, ClockPhaseV1::Execution);
    let mut second = event(2, 2, 1, 10, ClockPhaseV1::Execution);
    first.causes = vec![second.id];
    second.causes = vec![first.id];
    let mut clock = CausalClock::new(config()).unwrap();
    let original = clock.clone();
    assert_eq!(
        clock.admit_batch(&[first.clone(), second.clone()]),
        Err(ClockErrorV1::Cycle)
    );
    assert_eq!(clock, original);

    second.causes.clear();
    second.source = first.source;
    second.source_sequence = 2;
    assert_eq!(
        clock.admit_batch(&[first.clone(), second]),
        Err(ClockErrorV1::Cycle)
    );
    first.causes = vec![first.id];
    assert_eq!(
        clock.admit_batch(&[first.clone()]),
        Err(ClockErrorV1::Cycle)
    );
    first.causes = vec![EventIdV1(99)];
    assert_eq!(
        clock.admit_batch(&[first]),
        Err(ClockErrorV1::UnknownCause(EventIdV1(99)))
    );
    assert_eq!(clock, original);
}

#[test]
fn retrograde_source_or_cause_time_is_not_fixed_by_sorting() {
    let later = event(1, 1, 1, 11, ClockPhaseV1::Execution);
    let mut earlier = event(2, 2, 1, 10, ClockPhaseV1::Execution);
    earlier.causes = vec![later.id];
    let mut clock = CausalClock::new(config()).unwrap();
    let expected = Err(ClockErrorV1::RetrogradeDependency {
        cause: later.id,
        event: earlier.id,
    });
    assert_eq!(
        clock.admit_batch(&[later.clone(), earlier.clone()]),
        expected
    );
    earlier.causes.clear();
    earlier.source = later.source;
    earlier.source_sequence = 2;
    assert_eq!(clock.admit_batch(&[earlier, later]), expected);
    assert_eq!(clock.pending_len(), 0);
}

#[test]
fn external_inputs_inside_sealed_interval_are_rejected_even_before_dispatch() {
    let mut clock = loaded(&[event(1, 1, 1, 10, ClockPhaseV1::Execution)], 10);
    let sealed = clock.clone();
    for ts in [9, 10] {
        assert_eq!(
            clock.admit_batch(&[event(2, 2, 1, ts, ClockPhaseV1::Observation)]),
            Err(ClockErrorV1::SealedInput(EventIdV1(2)))
        );
        assert_eq!(clock, sealed);
    }
    assert_eq!(
        clock.seal_through(TimestampNs(9)),
        Err(ClockErrorV1::RetrogradeSeal)
    );
    assert_eq!(clock, sealed);
    clock
        .admit_batch(&[event(3, 3, 1, 11, ClockPhaseV1::Observation)])
        .unwrap();
    assert_eq!(drain(&mut clock), vec![1]);
    assert_eq!(clock.pending_len(), 1);
    clock.seal_through(TimestampNs(11)).unwrap();
    assert_eq!(drain(&mut clock), vec![3]);
    let completed = clock.clone();
    assert_eq!(
        clock.admit_batch(&[event(4, 4, 1, 10, ClockPhaseV1::Observation)]),
        Err(ClockErrorV1::RetrogradeInsertion(EventIdV1(4)))
    );
    assert_eq!(clock, completed);
}

#[test]
fn no_dispatch_without_an_owner_certified_input_horizon() {
    let mut clock = CausalClock::new(config()).unwrap();
    clock
        .admit_batch(&[event(1, 1, 1, 10, ClockPhaseV1::Execution)])
        .unwrap();
    assert_eq!(clock.pop_next(), Err(ClockErrorV1::UnsealedClock));
    clock.seal_through(TimestampNs(9)).unwrap();
    assert_eq!(clock.pop_next(), Ok(None));
    assert_eq!(clock.pending_len(), 1);
}

#[test]
fn actor_clocks_and_generated_hedges_respect_native_and_client_knowledge() {
    let mut client_wake = event(90, 90, 1, 9, ClockPhaseV1::Decision);
    client_wake.actor = ActorV1::Client;
    let mut fill = event(1, 99, 1, 10, ClockPhaseV1::Execution);
    fill.times = times(10, 10, 12);
    let mut native_feedback = event(2, 2, 1, 10, ClockPhaseV1::Feedback);
    native_feedback.actor = ActorV1::Native;
    native_feedback.times = fill.times;
    native_feedback.causes = vec![fill.id];
    let mut client_feedback = event(3, 3, 1, 12, ClockPhaseV1::Feedback);
    client_feedback.actor = ActorV1::Client;
    client_feedback.times = fill.times;
    client_feedback.causes = vec![fill.id];
    let mut clock = loaded(&[client_wake, fill, native_feedback, client_feedback], 13);
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(90));
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(1));
    let mut native_hedge = event(4, 1, 1, 10, ClockPhaseV1::CommandArrival);
    native_hedge.causes = vec![EventIdV1(1)];
    native_hedge.at.microstep = 1;
    assert_eq!(
        clock.schedule_generated(ActorV1::Native, native_hedge.clone()),
        Err(ClockErrorV1::UnknownActorFrontier(ActorV1::Native))
    );
    assert_eq!(
        clock.schedule_generated(ActorV1::Client, native_hedge.clone()),
        Err(ClockErrorV1::CauseNotKnown {
            cause: EventIdV1(1),
            actor: ActorV1::Client
        })
    );
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(2));
    clock
        .schedule_generated(ActorV1::Native, native_hedge)
        .unwrap();
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(4));
    assert_eq!(clock.actor_frontier(ActorV1::Native), Some(instant(10, 0)));
    assert_eq!(
        clock.actor_frontier(ActorV1::Exchange),
        Some(instant(10, 1))
    );
    assert_eq!(clock.actor_frontier(ActorV1::Client), Some(instant(9, 0)));
    assert_eq!(clock.pop_next().unwrap().unwrap().id, EventIdV1(3));
    let mut client_hedge = event(5, 1, 2, 13, ClockPhaseV1::CommandArrival);
    client_hedge.causes = vec![EventIdV1(3)];
    clock
        .schedule_generated(ActorV1::Client, client_hedge)
        .unwrap();
    assert_eq!(drain(&mut clock), vec![5]);
    assert_eq!(clock.actor_frontier(ActorV1::Client), Some(instant(12, 0)));
}

#[test]
fn generated_events_need_dispatched_causes_and_later_round_or_latency() {
    let mut clock = loaded(
        &[
            event(1, 1, 1, 10, ClockPhaseV1::Execution),
            event(2, 2, 1, 11, ClockPhaseV1::Execution),
        ],
        12,
    );
    clock.pop_next().unwrap();
    let mut generated = event(3, 3, 1, 10, ClockPhaseV1::Decision);
    assert_eq!(
        clock.schedule_generated(ActorV1::Exchange, generated.clone()),
        Err(ClockErrorV1::GeneratedWithoutCause(generated.id))
    );
    generated.causes = vec![EventIdV1(2)];
    assert_eq!(
        clock.schedule_generated(ActorV1::Exchange, generated.clone()),
        Err(ClockErrorV1::UndispatchedCause(EventIdV1(2)))
    );
    generated.causes = vec![EventIdV1(1)];
    assert_eq!(
        clock.schedule_generated(ActorV1::Exchange, generated.clone()),
        Err(ClockErrorV1::GeneratedNotLater(generated.id))
    );
    generated.at.microstep = 1;
    clock
        .schedule_generated(ActorV1::Exchange, generated.clone())
        .unwrap();
    assert_eq!(drain(&mut clock), vec![3, 2]);
    generated.id = EventIdV1(4);
    generated.source_sequence = 2;
    generated.at = instant(10, 2);
    assert_eq!(
        clock.schedule_generated(ActorV1::Exchange, generated.clone()),
        Err(ClockErrorV1::GeneratedNotLater(generated.id))
    );
    generated.at = instant(12, 0);
    generated.times = times(12, 12, 12);
    clock
        .schedule_generated(ActorV1::Exchange, generated)
        .unwrap();
    assert_eq!(drain(&mut clock), vec![4]);
}

#[test]
fn generated_source_insertion_cannot_reorder_a_dispatched_stream_prefix() {
    let mut clock = loaded(&[event(1, 1, 2, 10, ClockPhaseV1::Execution)], 11);
    clock.pop_next().unwrap();
    let mut generated = event(2, 1, 1, 11, ClockPhaseV1::Execution);
    generated.causes = vec![EventIdV1(1)];
    let original = clock.clone();
    assert_eq!(
        clock.schedule_generated(ActorV1::Exchange, generated),
        Err(ClockErrorV1::RetrogradeDependency {
            cause: EventIdV1(2),
            event: EventIdV1(1)
        })
    );
    assert_eq!(clock, original);
}

#[test]
fn a_prior_same_instant_actor_wake_does_not_authorize_a_later_dispatched_fact() {
    let mut wake = event(1, 1, 1, 10, ClockPhaseV1::Observation);
    wake.actor = ActorV1::Client;
    let fill = event(2, 2, 1, 10, ClockPhaseV1::Execution);
    let mut clock = loaded(&[wake, fill], 10);
    assert_eq!(drain(&mut clock), vec![1, 2]);
    let mut hedge = event(3, 3, 1, 10, ClockPhaseV1::CommandArrival);
    hedge.at.microstep = 1;
    hedge.causes = vec![EventIdV1(2)];
    let original = clock.clone();
    let rows = [ObservationV1 {
        id: EventIdV1(2),
        times: times(10, 10, 10),
        revision: 0,
        corrects: None,
    }];
    assert_eq!(clock.known_observations(ActorV1::Client, &rows).count(), 0);
    assert_eq!(
        clock
            .known_observations(ActorV1::Exchange, &rows)
            .map(|row| row.id.0)
            .collect::<Vec<_>>(),
        vec![2]
    );
    assert_eq!(
        clock.schedule_generated(ActorV1::Client, hedge),
        Err(ClockErrorV1::CauseNotKnown {
            cause: EventIdV1(2),
            actor: ActorV1::Client
        })
    );
    assert_eq!(clock, original);
}

#[test]
fn static_causal_edges_cannot_deliver_a_fill_to_client_before_its_received_time() {
    let mut fill = event(1, 1, 1, 10, ClockPhaseV1::Execution);
    fill.times = times(10, 10, 12);
    let mut feedback = event(2, 2, 1, 11, ClockPhaseV1::Feedback);
    feedback.actor = ActorV1::Client;
    feedback.causes = vec![EventIdV1(1)];
    let mut clock = CausalClock::new(config()).unwrap();
    let original = clock.clone();
    assert_eq!(
        clock.admit_batch(&[fill, feedback]),
        Err(ClockErrorV1::CauseBeforeAvailability {
            cause: EventIdV1(1),
            event: EventIdV1(2),
            actor: ActorV1::Client,
        })
    );
    assert_eq!(clock, original);
}

#[test]
fn observations_do_not_leak_late_reports_corrections_or_completed_bar_fields() {
    let rows = [
        ObservationV1 {
            id: EventIdV1(1),
            times: times(10, 10, 12),
            revision: 0,
            corrects: None,
        },
        ObservationV1 {
            id: EventIdV1(2),
            times: times(100, 5, 6),
            revision: 0,
            corrects: None,
        },
        ObservationV1 {
            id: EventIdV1(3),
            times: times(10, 30, 32),
            revision: 1,
            corrects: Some(EventIdV1(1)),
        },
        ObservationV1 {
            id: EventIdV1(4),
            times: times(0, 60, 61),
            revision: 0,
            corrects: None,
        },
    ];
    let known = |actor, cutoff| {
        rows.iter()
            .filter(|row| row.is_known_at(actor, TimestampNs(cutoff)))
            .map(|row| row.id.0)
            .collect::<Vec<_>>()
    };
    assert_eq!(known(ActorV1::Exchange, 10), vec![1, 2]);
    assert_eq!(known(ActorV1::Native, 10), vec![1, 2]);
    assert_eq!(known(ActorV1::Client, 10), vec![2]);
    assert_eq!(known(ActorV1::Client, 12), vec![1, 2]);
    assert_eq!(known(ActorV1::Client, 31), vec![1, 2]);
    assert_eq!(known(ActorV1::Client, 32), vec![1, 2, 3]);
    assert_eq!(known(ActorV1::Client, 60), vec![1, 2, 3]);
    assert_eq!(known(ActorV1::Client, 61), vec![1, 2, 3, 4]);
    assert_eq!(rows[0].revision, 0);
    assert_eq!(rows[0].times.economic, TimestampNs(10));
    assert_eq!(rows[2].times.received, TimestampNs(32));
    assert_eq!(rows[2].corrects, Some(rows[0].id));

    let mut wake = event(9, 9, 1, 12, ClockPhaseV1::Decision);
    wake.actor = ActorV1::Client;
    let mut clock = loaded(&[wake], 12);
    assert_eq!(clock.known_observations(ActorV1::Client, &rows).count(), 0);
    clock.pop_next().unwrap();
    assert_eq!(
        clock
            .known_observations(ActorV1::Client, &rows)
            .map(|row| row.id.0)
            .collect::<Vec<_>>(),
        vec![1, 2]
    );
    assert_eq!(clock.known_observations(ActorV1::Native, &rows).count(), 0);
}

#[test]
fn receipt_order_is_not_forced_to_ack_before_fill() {
    let mut fill_report = event(1, 1, 1, 12, ClockPhaseV1::Feedback);
    fill_report.actor = ActorV1::Client;
    fill_report.times = times(10, 10, 12);
    let mut ack = event(2, 1, 2, 14, ClockPhaseV1::Feedback);
    ack.actor = ActorV1::Client;
    ack.times = times(9, 9, 14);
    assert_eq!(drain(&mut loaded(&[ack, fill_report], 14)), vec![1, 2]);
}

fn shuffle<T>(values: &mut [T], mut seed: u64) {
    for index in (1..values.len()).rev() {
        seed = seed
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        values.swap(index, (seed % (index as u64 + 1)) as usize);
    }
}

#[test]
fn generated_worker_arrival_and_provider_alias_permutations_have_exact_oracle_order() {
    // These are provider-supplied semantic IDs; labels are deliberately renamed
    // across alphabetical order. Neither ID allocation nor priority uses labels.
    let aliases = [
        [(1, "Z-primary"), (2, "B-hedge"), (3, "Y"), (4, "A")],
        [(1, "A-renamed"), (2, "Z-renamed"), (3, "B"), (4, "Y")],
    ];
    let mut expected = Vec::new();
    for tick in 0..3u64 {
        for source in 1..=4u64 {
            for sequence in 0..4u64 {
                expected.push(1000 + tick * 100 + source * 10 + sequence);
            }
        }
    }
    for providers in aliases {
        for seed in 1..=24 {
            let mut tape = Vec::new();
            for tick in 0..3u64 {
                for (semantic_id, alias) in providers {
                    assert!(!alias.is_empty());
                    for sequence in 0..4u64 {
                        tape.push(event(
                            1000 + tick * 100 + semantic_id * 10 + sequence,
                            semantic_id,
                            tick * 4 + sequence,
                            tick as i64,
                            ClockPhaseV1::Execution,
                        ));
                    }
                }
            }
            shuffle(&mut tape, seed);
            let mut clock = CausalClock::new(config()).unwrap();
            for chunk in tape.chunks((seed as usize % 7) + 1) {
                clock.admit_batch(chunk).unwrap();
            }
            clock.seal_through(TimestampNs(2)).unwrap();
            assert_eq!(
                drain(&mut clock),
                expected,
                "provider alias/worker permutation seed {seed}"
            );
        }
    }
}

#[test]
fn generated_unseen_suffix_mutations_preserve_an_exact_actor_decision_prefix() {
    for seed in 1..=40u64 {
        let mut first = event(10, 1, 1, 6, ClockPhaseV1::Decision);
        first.actor = ActorV1::Client;
        first.times = times(100, 5, 6); // Announced future-effective parameter.
        let mut second = event(20, 1, 2, 12, ClockPhaseV1::Decision);
        second.actor = ActorV1::Client;
        let mut tape = vec![first, second];
        let mut rows = vec![
            ObservationV1 {
                id: EventIdV1(101),
                times: times(100, 5, 6),
                revision: 0,
                corrects: None,
            },
            ObservationV1 {
                id: EventIdV1(102),
                times: times(10, 10, 12),
                revision: 0,
                corrects: None,
            },
        ];
        for index in 0..(seed % 9) {
            let ts = 21 + seed as i64 + index as i64;
            let mut suffix = event(1000 + index, 2, index, ts, ClockPhaseV1::Observation);
            suffix.times = times(if seed % 2 == 0 { 1 } else { 1000 }, ts, ts + 1);
            tape.push(suffix.clone());
            rows.push(ObservationV1 {
                id: suffix.id,
                times: suffix.times,
                revision: 1,
                corrects: Some(EventIdV1(102)),
            });
        }
        shuffle(&mut tape, seed);
        let mut clock = loaded(&tape, 12);
        let mut decisions = Vec::new();
        while let Some(wake) = clock.pop_next().unwrap() {
            decisions.push((
                wake.id.0,
                clock
                    .known_observations(ActorV1::Client, &rows)
                    .map(|row| row.id.0)
                    .collect::<Vec<_>>(),
            ));
        }
        assert_eq!(
            decisions,
            vec![(10, vec![101]), (20, vec![101, 102])],
            "suffix seed {seed}"
        );
        assert_eq!(clock.pending_len(), (seed % 9) as usize);
    }
}

#[test]
fn capacity_microstep_and_timestamp_guards_bound_generated_loops_without_state_loss() {
    for (max_events, per_timestamp, max_microstep, expected) in [
        (
            64,
            64,
            3,
            ClockErrorV1::MicrostepLimitExceeded(EventIdV1(5)),
        ),
        (
            64,
            4,
            20,
            ClockErrorV1::TimestampCapacityExceeded(TimestampNs(0)),
        ),
        (4, 64, 20, ClockErrorV1::CapacityExceeded),
    ] {
        let mut limits = config();
        limits.max_events = max_events;
        limits.max_events_per_timestamp = per_timestamp;
        limits.max_microstep = max_microstep;
        let mut clock = CausalClock::new(limits).unwrap();
        clock
            .admit_batch(&[event(1, 1, 1, 0, ClockPhaseV1::Execution)])
            .unwrap();
        clock.seal_through(TimestampNs(100)).unwrap();
        clock.pop_next().unwrap();
        for step in 1..=4u32 {
            let mut child = event(
                step as u64 + 1,
                1,
                step as u64 + 1,
                0,
                ClockPhaseV1::Execution,
            );
            child.at.microstep = step;
            child.causes = vec![EventIdV1(step as u64)];
            let original = clock.clone();
            let result = clock.schedule_generated(ActorV1::Exchange, child);
            if step == 4 {
                assert_eq!(result, Err(expected.clone()));
                assert_eq!(clock, original);
            } else {
                result.unwrap();
                assert_eq!(
                    clock.pop_next().unwrap().unwrap().id,
                    EventIdV1(step as u64 + 1)
                );
            }
        }
    }
    let mut limits = config();
    limits.max_events = 3;
    limits.max_microstep = 0;
    let mut clock = CausalClock::new(limits).unwrap();
    clock
        .admit_batch(&[event(1, 1, 1, 0, ClockPhaseV1::Execution)])
        .unwrap();
    clock.seal_through(TimestampNs(100)).unwrap();
    clock.pop_next().unwrap();
    for ts in 1..=3i64 {
        let mut child = event(ts as u64 + 1, 1, ts as u64 + 1, ts, ClockPhaseV1::Execution);
        child.causes = vec![EventIdV1(ts as u64)];
        if ts == 3 {
            assert_eq!(
                clock.schedule_generated(ActorV1::Exchange, child),
                Err(ClockErrorV1::CapacityExceeded)
            );
        } else {
            clock.schedule_generated(ActorV1::Exchange, child).unwrap();
            clock.pop_next().unwrap();
        }
    }
}

#[test]
fn malformed_headers_duplicate_identity_and_cause_capacity_are_atomic() {
    let mut invalid_config = config();
    invalid_config.max_events = 0;
    assert_eq!(
        CausalClock::new(invalid_config),
        Err(ClockErrorV1::InvalidLimits)
    );
    let root = event(1, 1, 1, 10, ClockPhaseV1::Execution);
    let mut clock = CausalClock::new(config()).unwrap();
    clock.admit_batch(std::slice::from_ref(&root)).unwrap();
    let original = clock.clone();
    assert_eq!(
        clock.admit_batch(std::slice::from_ref(&root)),
        Err(ClockErrorV1::DuplicateEvent(root.id))
    );
    let mut bad = event(2, 1, 1, 10, ClockPhaseV1::Execution);
    assert_eq!(
        clock.admit_batch(&[bad.clone()]),
        Err(ClockErrorV1::DuplicateSourceSequence(SourceIdV1(1), 1))
    );
    bad.source_sequence = 2;
    bad.times.received = TimestampNs(9);
    assert_eq!(
        clock.admit_batch(&[bad.clone()]),
        Err(ClockErrorV1::InvalidReceiveTime(bad.id))
    );
    bad.times = times(10, 11, 12);
    assert_eq!(
        clock.admit_batch(&[bad.clone()]),
        Err(ClockErrorV1::BeforeAvailability(bad.id))
    );
    bad.actor = ActorV1::Client;
    bad.times = times(10, 10, 12);
    assert_eq!(
        clock.admit_batch(&[bad.clone()]),
        Err(ClockErrorV1::BeforeAvailability(bad.id))
    );
    bad.times = times(10, 10, 10);
    bad.causes = vec![root.id; 9];
    assert_eq!(
        clock.admit_batch(&[bad]),
        Err(ClockErrorV1::CauseCapacityExceeded(EventIdV1(2)))
    );
    assert_eq!(clock, original);
}

const DAY_NS: i64 = 86_400_000_000_000;

fn sparse_120_day_tape() -> (Vec<ClockEventV1>, Vec<u64>) {
    let mut tape = Vec::new();
    let mut expected = Vec::new();
    for day in 1..=120u64 {
        if day == 30 {
            let mut announcement = event(1001, 10, 1, 30 * DAY_NS, ClockPhaseV1::Observation);
            announcement.actor = ActorV1::Client;
            announcement.times.economic = TimestampNs(60 * DAY_NS);
            tape.push(announcement);
            expected.push(1001);
        }
        if day == 90 {
            let mut correction = event(1005, 11, 1, 90 * DAY_NS, ClockPhaseV1::Observation);
            correction.actor = ActorV1::Client;
            correction.times.economic = TimestampNs(10 * DAY_NS);
            tape.push(correction);
            expected.push(1005);
        }
        tape.push(event(
            day,
            1,
            day,
            day as i64 * DAY_NS,
            ClockPhaseV1::Scheduled,
        ));
        expected.push(day);
        if day == 60 {
            tape.extend([
                event(1004, 4, 1, 60 * DAY_NS, ClockPhaseV1::CancelEffective),
                event(1003, 3, 1, 60 * DAY_NS, ClockPhaseV1::ExpiryBoundary),
                event(1002, 2, 1, 60 * DAY_NS, ClockPhaseV1::FundingBoundary),
            ]);
            expected.extend([1002, 1003, 1004]);
        }
        if day == 120 {
            let mut feedback = event(1006, 20, 1, 120 * DAY_NS, ClockPhaseV1::Feedback);
            feedback.actor = ActorV1::Client;
            feedback.times = times(119 * DAY_NS, 119 * DAY_NS, 120 * DAY_NS);
            tape.push(feedback);
            expected.push(1006);
        }
    }
    tape.reverse();
    (tape, expected)
}

#[test]
fn sparse_120_day_ordering_and_in_process_checkpoint_splits_have_exact_expected_trace() {
    // Ordering only. No invented accrual, debt, payment, or ledger calculation.
    let (tape, expected) = sparse_120_day_tape();
    assert_eq!(tape.len(), 126);
    assert_eq!(drain(&mut loaded(&tape, 120 * DAY_NS)), expected);
    for split_after in [29, 1001, 1002, 1003, 89, 1005, 119, 120] {
        let mut clock = loaded(&tape, 120 * DAY_NS);
        let mut prefix = Vec::new();
        loop {
            let next = clock.pop_next().unwrap().unwrap();
            prefix.push(next.id.0);
            if next.id.0 == split_after {
                break;
            }
        }
        let checkpoint = clock.clone();
        assert!(checkpoint.pending_len() > 0);
        let mut resumed = checkpoint.clone();
        let mut observed = prefix.clone();
        observed.extend(drain(&mut resumed));
        assert_eq!(observed, expected, "split after {split_after}");
        assert_eq!(checkpoint, clock);
        prefix.extend(drain(&mut clock));
        assert_eq!(prefix, expected);
        assert_eq!(resumed, clock);
    }
}

#[test]
fn reset_is_fresh_and_cloned_pending_queues_and_actor_frontiers_are_isolated() {
    let (tape, _) = sparse_120_day_tape();
    let mut clock = loaded(&tape, 120 * DAY_NS);
    clock.pop_next().unwrap();
    let checkpoint = clock.clone();
    let mut independent = clock.clone();
    independent.pop_next().unwrap();
    assert_eq!(clock, checkpoint);
    assert_ne!(independent, checkpoint);
    clock.reset();
    assert_eq!(clock, CausalClock::new(config()).unwrap());
    assert_eq!(clock.config(), config());
    clock
        .admit_batch(&[event(999, 1, 0, 1, ClockPhaseV1::Execution)])
        .unwrap();
    clock.seal_through(TimestampNs(1)).unwrap();
    assert_eq!(drain(&mut clock), vec![999]);
    assert_eq!(checkpoint.pending_len(), 125);
}

#[test]
fn terminal_projection_neither_dispatches_blocked_work_nor_releases_its_dependants() {
    let attempted_credit = event(1, 1, 0, 10, ClockPhaseV1::Execution);
    let mut dependant = event(2, 2, 0, 14, ClockPhaseV1::Feedback);
    dependant.actor = ActorV1::Client;
    dependant.causes = vec![attempted_credit.id];
    let mut timer = event(3, 3, 0, 19, ClockPhaseV1::Decision);
    timer.actor = ActorV1::Client;
    let mut clock = loaded(&[attempted_credit, dependant, timer], 20);
    let client = |node: &ClockEventV1| node.actor == ActorV1::Client;
    assert_eq!(clock.first_ready_matching(TimestampNs(18), client), None);
    let (id, at) = clock.first_ready_matching(TimestampNs(19), client).unwrap();
    assert_eq!((id, at), (EventIdV1(3), TimestampNs(19)));
    assert_eq!(clock.dispatch_ready(id).unwrap().id, id);
    assert_eq!(clock.dispatched_count(), 1);
    assert_eq!(clock.registered_dispatch_v1(1).unwrap().1, None);
    assert_eq!(clock.registered_dispatch_v1(2).unwrap().1, None);
    assert_eq!(clock.first_ready_matching(TimestampNs(20), client), None);
    clock.validate_checkpoint().unwrap();
}
