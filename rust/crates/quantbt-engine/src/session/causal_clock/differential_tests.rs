//! Original scan/clone/graph algorithm, independent of ready/append/preflight.
use super::*;

fn admit_reference(
    c: &mut CausalClock,
    events: &[ClockEventV1],
    generated: bool,
) -> Result<(), ClockErrorV1> {
    if events.len() > c.config.max_events.saturating_sub(c.entries.len()) {
        return Err(ClockErrorV1::CapacityExceeded);
    }
    for e in events {
        c.config.phase_policy.priority(e.phase)?;
        if e.causes.len() > c.config.max_causes_per_event {
            return Err(ClockErrorV1::CauseCapacityExceeded(e.id));
        }
        if e.at.microstep > c.config.max_microstep {
            return Err(ClockErrorV1::MicrostepLimitExceeded(e.id));
        }
        if e.times.received < e.times.available {
            return Err(ClockErrorV1::InvalidReceiveTime(e.id));
        }
        if e.at.ts < e.times.known_at(e.actor) {
            return Err(ClockErrorV1::BeforeAvailability(e.id));
        }
        if e.phase.requires_economic_frontier() && e.at.ts < e.times.economic {
            return Err(ClockErrorV1::BeforeEconomicTime(e.id));
        }
        if c.last.is_some_and(|last| e.at < last) {
            return Err(ClockErrorV1::RetrogradeInsertion(e.id));
        }
        if !generated && c.sealed_through.is_some_and(|end| e.at.ts <= end) {
            return Err(ClockErrorV1::SealedInput(e.id));
        }
    }
    let mut staged = c.clone();
    for e in events {
        if staged.entries.contains_key(&e.id) {
            return Err(ClockErrorV1::DuplicateEvent(e.id));
        }
        staged.entries.insert(
            e.id,
            EntryV1 {
                event: e.clone(),
                predecessors: vec![],
                priority: c.config.phase_policy.priority(e.phase)?,
                dispatched: false,
                dispatch_order: 0,
            },
        );
    }
    // This is the unchanged original full-graph validator, never the append path.
    staged.validate_graph()?;
    *c = staged;
    Ok(())
}

fn generated_reference(
    c: &mut CausalClock,
    by: ActorV1,
    events: &[ClockEventV1],
) -> Result<(), ClockErrorV1> {
    if events.is_empty() {
        return Ok(());
    }
    for e in events {
        if e.causes.len() > c.config.max_causes_per_event {
            return Err(ClockErrorV1::CauseCapacityExceeded(e.id));
        }
        if e.causes.is_empty() {
            return Err(ClockErrorV1::GeneratedWithoutCause(e.id));
        }
        let frontier = c
            .actor_frontier(by)
            .ok_or(ClockErrorV1::UnknownActorFrontier(by))?;
        for cause in &e.causes {
            let entry = c
                .entries
                .get(cause)
                .ok_or(ClockErrorV1::UnknownCause(*cause))?;
            if !entry.dispatched {
                return Err(ClockErrorV1::UndispatchedCause(*cause));
            }
            if entry.event.times.known_at(by) > frontier.ts
                || entry.dispatch_order > c.actor_knowledge_watermarks[by.index()]
            {
                return Err(ClockErrorV1::CauseNotKnown {
                    cause: *cause,
                    actor: by,
                });
            }
        }
        if c.last.is_none_or(|last| e.at <= last) {
            return Err(ClockErrorV1::GeneratedNotLater(e.id));
        }
    }
    admit_reference(c, events, true)
}

fn pop_reference(c: &mut CausalClock) -> Result<Option<ClockEventV1>, ClockErrorV1> {
    let cutoff = c.sealed_through.ok_or(ClockErrorV1::UnsealedClock)?;
    let next = c
        .entries
        .values()
        .filter(|e| {
            !e.dispatched
                && e.event.at.ts <= cutoff
                && e.predecessors.iter().all(|id| c.entries[id].dispatched)
        })
        .min_by_key(|e| {
            (
                e.event.at,
                e.priority,
                e.event.source,
                e.event.source_sequence,
                e.event.id,
            )
        })
        .map(|e| e.event.clone());
    let Some(e) = next else {
        if c.entries
            .values()
            .any(|e| !e.dispatched && e.event.at.ts <= cutoff)
        {
            return Err(ClockErrorV1::Cycle);
        }
        return Ok(None);
    };
    if c.last.is_some_and(|last| e.at < last) {
        return Err(ClockErrorV1::RetrogradeInsertion(e.id));
    }
    c.dispatched_count += 1;
    let entry = c.entries.get_mut(&e.id).unwrap();
    entry.dispatched = true;
    entry.dispatch_order = c.dispatched_count;
    c.last = Some(e.at);
    c.actor_frontiers[e.actor.index()] = Some(e.at);
    c.actor_knowledge_watermarks[e.actor.index()] = c.dispatched_count;
    Ok(Some(e))
}

fn same(actual: &CausalClock, original: &CausalClock) {
    assert_eq!(actual.config, original.config);
    assert_eq!(actual.entries, original.entries);
    assert_eq!(actual.sealed_through, original.sealed_through);
    assert_eq!(actual.last, original.last);
    assert_eq!(actual.actor_frontiers, original.actor_frontiers);
    assert_eq!(
        actual.actor_knowledge_watermarks,
        original.actor_knowledge_watermarks
    );
    assert_eq!(actual.dispatched_count, original.dispatched_count);
    assert_eq!(actual.index, ReadyIndex::from_entries(&actual.entries));
    let observations: Vec<_> = actual
        .entries
        .values()
        .map(|e| ObservationV1 {
            id: e.event.id,
            times: e.event.times,
            revision: 0,
            corrects: None,
        })
        .collect();
    for actor in [ActorV1::Exchange, ActorV1::Native, ActorV1::Client] {
        assert_eq!(
            actual
                .known_observations(actor, &observations)
                .collect::<Vec<_>>(),
            original
                .known_observations(actor, &observations)
                .collect::<Vec<_>>()
        );
    }
}

fn config(max: usize) -> ClockConfigV1 {
    ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: max,
        max_causes_per_event: 4,
        max_events_per_timestamp: 64,
        max_microstep: 8,
    }
}

fn event(id: u64, at: i64, source: u64, sequence: u64) -> ClockEventV1 {
    ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1(source),
        source_sequence: sequence,
        actor: ActorV1::Exchange,
        times: EventTimesV1 {
            economic: TimestampNs(at),
            available: TimestampNs(at),
            received: TimestampNs(at),
        },
        at: ClockInstantV1 {
            ts: TimestampNs(at),
            microstep: 0,
        },
        phase: ClockPhaseV1::Observation,
        causes: vec![],
    }
}

fn generate_pair(a: &mut CausalClock, b: &mut CausalClock, actor: ActorV1, rows: &[ClockEventV1]) {
    let before = a.clone();
    let mut probe = b.clone();
    let expected = generated_reference(&mut probe, actor, rows);
    assert_eq!(a.preflight_generated_batch(actor, rows), expected);
    assert_eq!(*a, before, "immutable preflight changed metadata");
    assert_eq!(
        a.schedule_generated_batch(actor, rows),
        generated_reference(b, actor, rows)
    );
    if expected.is_err() {
        assert_eq!(*a, before);
    }
    same(a, b);
}

#[test]
fn source_splice_high_bit_alias_and_failed_dispatched_reordering_match_original() {
    let (mut a, mut b) = (
        CausalClock::new(config(100)).unwrap(),
        CausalClock::new(config(100)).unwrap(),
    );
    let source = (1 << 63) | 7;
    let rows = [event(1, 10, 1, 0), event(2, 30, source, 100)];
    assert_eq!(a.admit_batch(&rows), admit_reference(&mut b, &rows, false));
    a.seal_through(TimestampNs(100)).unwrap();
    b.seal_through(TimestampNs(100)).unwrap();
    assert_eq!(a.pop_next(), pop_reference(&mut b));
    let mut inserted = event(3, 20, source, 50);
    inserted.causes = vec![EventIdV1(1)];
    generate_pair(&mut a, &mut b, ActorV1::Exchange, &[inserted]);
    assert_eq!(a.pop_next().unwrap().unwrap().id, EventIdV1(3));
    assert_eq!(pop_reference(&mut b).unwrap().unwrap().id, EventIdV1(3));
    assert_eq!(a.pop_next().unwrap().unwrap().id, EventIdV1(2));
    assert_eq!(pop_reference(&mut b).unwrap().unwrap().id, EventIdV1(2));
    let mut bad = event(4, 40, source, 75);
    bad.causes = vec![EventIdV1(2)];
    generate_pair(&mut a, &mut b, ActorV1::Exchange, &[bad]);
    assert!(!a.entries.contains_key(&EventIdV1(4)));
}

#[test]
fn seeded_mixed_generated_transcripts_match_original_errors_trace_and_knowledge() {
    for start in [1u64, 731, 0x121163, 0xdeadbeef, u64::MAX] {
        let mut random = start;
        let (mut a, mut b) = (
            CausalClock::new(config(96)).unwrap(),
            CausalClock::new(config(96)).unwrap(),
        );
        let rows: Vec<_> = (1..=40)
            .map(|id| event(id, id as i64 * 10, id % 3 + 1, id / 3))
            .collect();
        assert_eq!(a.admit_batch(&rows), admit_reference(&mut b, &rows, false));
        a.seal_through(TimestampNs(10_000)).unwrap();
        b.seal_through(TimestampNs(10_000)).unwrap();
        for step in 0..200u64 {
            let popped = a.pop_next();
            assert_eq!(popped, pop_reference(&mut b));
            same(&a, &b);
            let Some(cause) = popped.unwrap() else {
                break;
            };
            random ^= random << 13;
            random ^= random >> 7;
            random ^= random << 17;
            let mut row = event(1000 + step, cause.at.ts.0 + 1, (1 << 63) | step, 0);
            row.causes = vec![cause.id];
            row.actor =
                [ActorV1::Exchange, ActorV1::Native, ActorV1::Client][(random as usize >> 5) % 3];
            let by = if random % 17 == 0 {
                ActorV1::Client
            } else {
                cause.actor
            };
            match random % 13 {
                0 => row.causes = vec![EventIdV1(99_999)],
                1 => row.id = cause.id,
                2 => {
                    row.source = SourceIdV1(1);
                    row.source_sequence = step % 20;
                }
                3 => row.times.available = TimestampNs(row.at.ts.0 + 1),
                4 => row.at.microstep = 9,
                5 => row.phase = ClockPhaseV1::Auction,
                6 => row.causes = vec![],
                7 => {
                    row.at = cause.at;
                }
                8 => row.causes = vec![EventIdV1(40)],
                _ => {}
            }
            let mut batch = vec![row.clone()];
            if random % 7 == 0 {
                let mut other = row;
                other.id = EventIdV1(2000 + step);
                batch.push(other);
            }
            generate_pair(&mut a, &mut b, by, &batch);
            if step % 11 == 0 {
                let original = a.clone();
                let mut clone = a.clone();
                clone.reset();
                assert_eq!(a, original);
                assert_eq!(clone, CausalClock::new(config(96)).unwrap());
                a = a.clone();
                b = b.clone();
            }
        }
    }
}

#[test]
fn external_cycles_forward_references_and_duplicate_error_precedence_are_unchanged() {
    for kind in 0..8 {
        let mut rows = vec![event(1, 10, 1, 0), event(2, 10, 2, 0)];
        match kind {
            0 => {
                rows[0].causes.push(EventIdV1(2));
                rows[1].causes.push(EventIdV1(1));
            }
            1 => rows[0].causes.push(EventIdV1(1)),
            2 => rows[0].causes.push(EventIdV1(99)),
            3 => rows[1].id = rows[0].id,
            4 => rows[1].source = rows[0].source,
            5 => rows[1].times.received = TimestampNs(0),
            6 => rows[0].causes.push(EventIdV1(2)),
            _ => rows[1].phase = ClockPhaseV1::Auction,
        }
        let (mut a, mut b) = (
            CausalClock::new(config(96)).unwrap(),
            CausalClock::new(config(96)).unwrap(),
        );
        let before = a.clone();
        let result = a.admit_batch(&rows);
        assert_eq!(result, admit_reference(&mut b, &rows, false));
        if result.is_err() {
            assert_eq!(a, before);
        }
        same(&a, &b);
    }
}
