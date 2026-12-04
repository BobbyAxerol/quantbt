//! Passive, versioned ordering state owned by `FullSession`, not a runtime.
//!
//! The owner admits complete input prefixes before sealing their time horizon.
//! Dependencies (including source sequence) precede phase/tie priority. Generated
//! events enter a later logical round or timestamp, restarting phase priority.
//! Popping advances only clock metadata; the owner must checkpoint it together
//! with economic state and must not replay a committed fill after output failure.
//!
//! `Clone` is an opaque in-process checkpoint, not durable strategy/session
//! serialization. Retained event metadata is bounded and never silently evicted.

use std::collections::{BTreeMap, BTreeSet};

use quantbt_domain::ids::TimestampNs;

mod append;
mod generated;
mod ready;
use ready::ReadyIndex;

pub const CAUSAL_CLOCK_VERSION_V1: u16 = 1;

/// Assigned from semantic identity, never an alias, worker, or admission index.
#[derive(
    Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, Hash, serde::Serialize, serde::Deserialize,
)]
pub struct EventIdV1(pub u64);

/// One ordered stream. Different transports/loci need distinct stable IDs.
#[derive(
    Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, Hash, serde::Serialize, serde::Deserialize,
)]
pub struct SourceIdV1(pub u64);

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ActorV1 {
    Exchange,
    Native,
    Client,
}

impl ActorV1 {
    const fn index(self) -> usize {
        match self {
            Self::Exchange => 0,
            Self::Native => 1,
            Self::Client => 2,
        }
    }
}

#[derive(
    Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, serde::Serialize, serde::Deserialize,
)]
pub struct ClockInstantV1 {
    pub ts: TimestampNs,
    pub microstep: u32,
}

/// Economic/effective time is not a knowledge cutoff. Announcements may precede
/// it, and corrections may become available long after it. `available` is the
/// local exchange/native publication frontier; `received` is the client frontier.
/// Private observations still require owner-side audience/locus authorization.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct EventTimesV1 {
    pub economic: TimestampNs,
    pub available: TimestampNs,
    pub received: TimestampNs,
}

impl EventTimesV1 {
    pub fn known_at(self, actor: ActorV1) -> TimestampNs {
        match actor {
            ActorV1::Exchange | ActorV1::Native => self.available,
            ActorV1::Client => self.available.max(self.received),
        }
    }
}

#[repr(u16)]
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ClockPhaseV1 {
    Observation = 1,
    Scheduled = 2,
    FundingBoundary = 3,
    ExpiryBoundary = 4,
    CancelEffective = 5,
    CommandArrival = 6,
    Execution = 7,
    Feedback = 8,
    Decision = 9,
    /// Recognized, but not implemented by the foundation phase policy.
    Auction = 10,
}

impl ClockPhaseV1 {
    const fn requires_economic_frontier(self) -> bool {
        match self {
            Self::Execution
            | Self::FundingBoundary
            | Self::ExpiryBoundary
            | Self::CancelEffective
            | Self::CommandArrival => true,
            Self::Observation
            | Self::Scheduled
            | Self::Feedback
            | Self::Decision
            | Self::Auction => false,
        }
    }
}

impl TryFrom<u16> for ClockPhaseV1 {
    type Error = ClockErrorV1;

    fn try_from(code: u16) -> Result<Self, Self::Error> {
        match code {
            1 => Ok(Self::Observation),
            2 => Ok(Self::Scheduled),
            3 => Ok(Self::FundingBoundary),
            4 => Ok(Self::ExpiryBoundary),
            5 => Ok(Self::CancelEffective),
            6 => Ok(Self::CommandArrival),
            7 => Ok(Self::Execution),
            8 => Ok(Self::Feedback),
            9 => Ok(Self::Decision),
            10 => Ok(Self::Auction),
            _ => Err(ClockErrorV1::UnknownPhase(code)),
        }
    }
}

#[repr(u16)]
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum PhasePolicyIdV1 {
    /// Explicit modeled policy, not a universal claim about venue chronology.
    /// Source/cause constraints override this list within a logical instant.
    BoundaryFirstV1 = 1,
}

impl TryFrom<u16> for PhasePolicyIdV1 {
    type Error = ClockErrorV1;

    fn try_from(code: u16) -> Result<Self, Self::Error> {
        match code {
            1 => Ok(Self::BoundaryFirstV1),
            _ => Err(ClockErrorV1::UnknownPhasePolicy(code)),
        }
    }
}

impl PhasePolicyIdV1 {
    fn priority(self, phase: ClockPhaseV1) -> Result<u8, ClockErrorV1> {
        match (self, phase) {
            (Self::BoundaryFirstV1, ClockPhaseV1::Observation) => Ok(0),
            (Self::BoundaryFirstV1, ClockPhaseV1::Scheduled) => Ok(1),
            (Self::BoundaryFirstV1, ClockPhaseV1::FundingBoundary) => Ok(2),
            (Self::BoundaryFirstV1, ClockPhaseV1::ExpiryBoundary) => Ok(3),
            (Self::BoundaryFirstV1, ClockPhaseV1::CancelEffective) => Ok(4),
            (Self::BoundaryFirstV1, ClockPhaseV1::CommandArrival) => Ok(5),
            (Self::BoundaryFirstV1, ClockPhaseV1::Execution) => Ok(6),
            (Self::BoundaryFirstV1, ClockPhaseV1::Feedback) => Ok(7),
            (Self::BoundaryFirstV1, ClockPhaseV1::Decision) => Ok(8),
            (_, ClockPhaseV1::Auction) => Err(ClockErrorV1::UnsupportedPhase(phase)),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ClockConfigV1 {
    pub phase_policy: PhasePolicyIdV1,
    /// Includes dispatched metadata, to bound loops even when time advances.
    pub max_events: usize,
    pub max_causes_per_event: usize,
    pub max_events_per_timestamp: usize,
    /// Inclusive maximum; zero permits latency, but no same-time generation.
    pub max_microstep: u32,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ClockEventV1 {
    pub id: EventIdV1,
    pub source: SourceIdV1,
    pub source_sequence: u64,
    pub actor: ActorV1,
    pub times: EventTimesV1,
    /// Dispatch time is explicit. Physical phases cannot precede economic time;
    /// observation/announcement dispatch remains governed by actor knowledge.
    pub at: ClockInstantV1,
    pub phase: ClockPhaseV1,
    pub causes: Vec<EventIdV1>,
}

/// Append-only observation metadata. Filtering never replaces an original with
/// its later correction, nor removes an already-announced future-effective row.
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ObservationV1 {
    pub id: EventIdV1,
    pub times: EventTimesV1,
    pub revision: u32,
    pub corrects: Option<EventIdV1>,
}

impl ObservationV1 {
    pub fn is_known_at(self, actor: ActorV1, cutoff: TimestampNs) -> bool {
        self.times.known_at(actor) <= cutoff
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ClockErrorV1 {
    InvalidLimits,
    UnknownPhasePolicy(u16),
    UnknownPhase(u16),
    UnsupportedPhase(ClockPhaseV1),
    CapacityExceeded,
    CauseCapacityExceeded(EventIdV1),
    TimestampCapacityExceeded(TimestampNs),
    MicrostepLimitExceeded(EventIdV1),
    InvalidReceiveTime(EventIdV1),
    BeforeAvailability(EventIdV1),
    BeforeEconomicTime(EventIdV1),
    DuplicateEvent(EventIdV1),
    DuplicateSourceSequence(SourceIdV1, u64),
    UnknownCause(EventIdV1),
    Cycle,
    CauseBeforeAvailability {
        cause: EventIdV1,
        event: EventIdV1,
        actor: ActorV1,
    },
    RetrogradeDependency {
        cause: EventIdV1,
        event: EventIdV1,
    },
    RetrogradeInsertion(EventIdV1),
    SealedInput(EventIdV1),
    RetrogradeSeal,
    UnsealedClock,
    GeneratedWithoutCause(EventIdV1),
    UndispatchedCause(EventIdV1),
    UnknownActorFrontier(ActorV1),
    CauseNotKnown {
        cause: EventIdV1,
        actor: ActorV1,
    },
    GeneratedNotLater(EventIdV1),
}

impl std::fmt::Display for ClockErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for ClockErrorV1 {}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
struct EntryV1 {
    event: ClockEventV1,
    predecessors: Vec<EventIdV1>,
    priority: u8,
    dispatched: bool,
    dispatch_order: usize,
}

/// No locks, callbacks, ledger, RNG, or worker lifecycle. Clones share no mutable
/// state. The existing session owns this optional primitive and its lifetime.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CausalClock {
    config: ClockConfigV1,
    entries: BTreeMap<EventIdV1, EntryV1>,
    sealed_through: Option<TimestampNs>,
    last: Option<ClockInstantV1>,
    actor_frontiers: [Option<ClockInstantV1>; 3],
    actor_knowledge_watermarks: [usize; 3],
    dispatched_count: usize,
    index: ReadyIndex,
}

impl CausalClock {
    pub(crate) fn validate_checkpoint(&self) -> Result<(), String> {
        if self.entries.len() > self.config.max_events
            || self.config.max_events == 0
            || self.config.max_causes_per_event == 0
            || self.config.max_events_per_timestamp == 0
            || self.entries.iter().any(|(id, e)| {
                *id != e.event.id || e.event.causes.len() > self.config.max_causes_per_event
            })
            || self.dispatched_count != self.entries.values().filter(|e| e.dispatched).count()
        {
            return Err("invalid committed causal clock".to_owned());
        }
        let mut copy = self.clone();
        copy.validate_graph().map_err(|e| e.to_string())?;
        if copy.entries != self.entries || ReadyIndex::from_entries(&copy.entries) != self.index {
            return Err("committed causal clock index/history mismatch".to_owned());
        }
        Ok(())
    }

    pub fn new(config: ClockConfigV1) -> Result<Self, ClockErrorV1> {
        if config.max_events == 0
            || config.max_causes_per_event == 0
            || config.max_events_per_timestamp == 0
        {
            return Err(ClockErrorV1::InvalidLimits);
        }
        Ok(Self {
            config,
            entries: BTreeMap::new(),
            sealed_through: None,
            last: None,
            actor_frontiers: [None; 3],
            actor_knowledge_watermarks: [0; 3],
            dispatched_count: 0,
            index: ReadyIndex::default(),
        })
    }

    pub const fn version(&self) -> u16 {
        CAUSAL_CLOCK_VERSION_V1
    }

    pub const fn config(&self) -> ClockConfigV1 {
        self.config
    }

    /// Preserve policy/limits; discard all scenario-local ordering/knowledge.
    pub fn reset(&mut self) {
        self.entries.clear();
        self.sealed_through = None;
        self.last = None;
        self.actor_frontiers = [None; 3];
        self.actor_knowledge_watermarks = [0; 3];
        self.dispatched_count = 0;
        self.index = ReadyIndex::default();
    }

    pub fn pending_len(&self) -> usize {
        self.entries.len() - self.dispatched_count
    }

    pub const fn dispatched_count(&self) -> usize {
        self.dispatched_count
    }

    /// Borrow actual completed dispatches; consumers apply their own capture
    /// budget before copying scalar metadata. No ordering is reconstructed.
    pub(crate) fn dispatched_events_v2(&self) -> impl Iterator<Item = (usize, &ClockEventV1)> {
        self.entries
            .values()
            .filter(|entry| entry.dispatched)
            .map(|entry| (entry.dispatch_order, &entry.event))
    }

    pub(crate) fn registered_events(&self) -> impl Iterator<Item = &ClockEventV1> {
        self.entries.values().map(|entry| &entry.event)
    }

    pub(crate) fn registered_event_count_v2(&self) -> usize {
        self.entries.len()
    }

    pub(crate) fn registered_dispatch_v1(&self, id: u64) -> Option<(&ClockEventV1, Option<usize>)> {
        self.entries.get(&EventIdV1(id)).map(|entry| {
            (
                &entry.event,
                entry.dispatched.then_some(entry.dispatch_order),
            )
        })
    }

    pub const fn frontier(&self) -> Option<ClockInstantV1> {
        self.last
    }

    pub fn actor_frontier(&self, actor: ActorV1) -> Option<ClockInstantV1> {
        self.actor_frontiers[actor.index()]
    }

    /// The owner must supply actor-authorized rows/payloads. Admitted event IDs
    /// additionally require dispatch within the actor's knowledge watermark;
    /// unlinked input rows are filtered by their declared publication/receipt.
    /// An actor with no dispatched wake has no clock-certified observation view.
    pub fn known_observations<'a>(
        &'a self,
        actor: ActorV1,
        observations: &'a [ObservationV1],
    ) -> impl Iterator<Item = &'a ObservationV1> + 'a {
        let cutoff = self.actor_frontier(actor).map(|instant| instant.ts);
        let watermark = self.actor_knowledge_watermarks[actor.index()];
        observations.iter().filter(move |row| {
            cutoff.is_some_and(|cutoff| row.is_known_at(actor, cutoff))
                && self
                    .entries
                    .get(&row.id)
                    .is_none_or(|entry| entry.dispatched && entry.dispatch_order <= watermark)
        })
    }

    /// Atomic admission. All referenced causes must exist in this batch or the
    /// clock. Different batches may arrive in any order before their horizon is
    /// sealed, but forward references require one batch. No partial admission.
    pub fn admit_batch(&mut self, events: &[ClockEventV1]) -> Result<(), ClockErrorV1> {
        self.admit(events, false)
    }

    /// An inclusive external-input promise, distinct from the last dispatch.
    pub(crate) fn input_watermark_v2(&self) -> Option<TimestampNs> {
        self.sealed_through
    }

    pub(crate) fn next_ready_time(&self) -> Option<TimestampNs> {
        self.index.ready.first().map(|key| key.0.ts)
    }

    /// A terminal owner can project ready client receipts without consuming
    /// the blocked economic nodes or making their dependants ready.
    pub(crate) fn first_ready_matching(
        &self,
        through: TimestampNs,
        eligible: impl Fn(&ClockEventV1) -> bool,
    ) -> Option<(EventIdV1, TimestampNs)> {
        self.index
            .ready
            .iter()
            .take_while(|key| key.0.ts <= through)
            .find(|key| eligible(&self.entries[&key.4].event))
            .map(|key| (key.4, key.0.ts))
    }

    /// Exact original metadata for prefix validation; never pops or replays it.
    pub(crate) fn registered_event_v2(&self, id: EventIdV1) -> Option<&ClockEventV1> {
        self.entries.get(&id).map(|entry| &entry.event)
    }

    /// Certifies that the owner has delivered every external input through this
    /// inclusive horizon. Late external inputs are errors, never reordered past
    /// decisions. Late corrections belong at availability, not historical time.
    pub fn seal_through(&mut self, cutoff: TimestampNs) -> Result<(), ClockErrorV1> {
        if self.sealed_through.is_some_and(|old| cutoff < old) {
            return Err(ClockErrorV1::RetrogradeSeal);
        }
        self.sealed_through = Some(cutoff);
        Ok(())
    }

    /// Dispatch metadata only. A dependency-ready index chooses logical time,
    /// policy phase, numeric source ID/sequence, then semantic event ID. Source
    /// sequence and explicit causes are eligibility constraints, not tie keys.
    pub fn pop_next(&mut self) -> Result<Option<ClockEventV1>, ClockErrorV1> {
        #[cfg(feature = "runtime-profiling")]
        let _profile = crate::runtime_profile::Span::new("clock.pop", self.entries.len());
        let cutoff = self.sealed_through.ok_or(ClockErrorV1::UnsealedClock)?;
        let next = self
            .index
            .ready
            .first()
            .filter(|key| key.0.ts <= cutoff)
            .map(|key| key.4);
        let Some(id) = next else {
            if self.pending_len() != 0
                && self
                    .entries
                    .values()
                    .any(|entry| !entry.dispatched && entry.event.at.ts <= cutoff)
            {
                return Err(ClockErrorV1::Cycle);
            }
            return Ok(None);
        };
        self.dispatch_ready(id).map(Some)
    }

    // Both callers select IDs directly from the dependency-ready index.
    pub(crate) fn dispatch_ready(&mut self, id: EventIdV1) -> Result<ClockEventV1, ClockErrorV1> {
        let event = self.entries[&id].event.clone();
        if self.last.is_some_and(|last| event.at < last) {
            return Err(ClockErrorV1::RetrogradeInsertion(event.id));
        }
        self.dispatched_count += 1;
        let entry = self
            .entries
            .get_mut(&event.id)
            .expect("selected entry exists");
        entry.dispatched = true;
        entry.dispatch_order = self.dispatched_count;
        self.last = Some(event.at);
        self.actor_frontiers[event.actor.index()] = Some(event.at);
        self.actor_knowledge_watermarks[event.actor.index()] = self.dispatched_count;
        self.index.dispatched(&self.entries, event.id);
        Ok(event)
    }

    fn admit(&mut self, events: &[ClockEventV1], generated: bool) -> Result<(), ClockErrorV1> {
        self.validate_admission_header(events, generated)?;
        if generated && let Some(plan) = self.prepare_generated_append(events) {
            self.apply_generated_append(plan);
            return Ok(());
        }
        self.admit_full(events)
    }

    fn validate_admission_header(
        &self,
        events: &[ClockEventV1],
        generated: bool,
    ) -> Result<(), ClockErrorV1> {
        if events.len() > self.config.max_events.saturating_sub(self.entries.len()) {
            return Err(ClockErrorV1::CapacityExceeded);
        }
        for event in events {
            self.config.phase_policy.priority(event.phase)?;
            if event.causes.len() > self.config.max_causes_per_event {
                return Err(ClockErrorV1::CauseCapacityExceeded(event.id));
            }
            if event.at.microstep > self.config.max_microstep {
                return Err(ClockErrorV1::MicrostepLimitExceeded(event.id));
            }
            if event.times.received < event.times.available {
                return Err(ClockErrorV1::InvalidReceiveTime(event.id));
            }
            if event.at.ts < event.times.known_at(event.actor) {
                return Err(ClockErrorV1::BeforeAvailability(event.id));
            }
            if event.phase.requires_economic_frontier() && event.at.ts < event.times.economic {
                return Err(ClockErrorV1::BeforeEconomicTime(event.id));
            }
            if self.last.is_some_and(|last| event.at < last) {
                return Err(ClockErrorV1::RetrogradeInsertion(event.id));
            }
            if !generated
                && self
                    .sealed_through
                    .is_some_and(|cutoff| event.at.ts <= cutoff)
            {
                return Err(ClockErrorV1::SealedInput(event.id));
            }
        }
        Ok(())
    }

    fn admit_full(&mut self, events: &[ClockEventV1]) -> Result<(), ClockErrorV1> {
        // Stage bounded clock metadata only. Rebuild and validate source edges
        // before publication, including edges involving already-dispatched rows.
        let mut staged = {
            #[cfg(feature = "runtime-profiling")]
            let _profile =
                crate::runtime_profile::Span::new("clock.admit_clone", self.entries.len());
            self.clone()
        };
        for event in events {
            if staged.entries.contains_key(&event.id) {
                return Err(ClockErrorV1::DuplicateEvent(event.id));
            }
            staged.entries.insert(
                event.id,
                EntryV1 {
                    event: event.clone(),
                    predecessors: Vec::new(),
                    priority: self.config.phase_policy.priority(event.phase)?,
                    dispatched: false,
                    dispatch_order: 0,
                },
            );
        }
        staged.validate_graph()?;
        staged.index = ReadyIndex::from_entries(&staged.entries);
        *self = staged;
        Ok(())
    }

    fn validate_graph(&mut self) -> Result<(), ClockErrorV1> {
        #[cfg(feature = "runtime-profiling")]
        let _profile =
            crate::runtime_profile::Span::new("clock.validate_graph", self.entries.len());
        let mut streams = BTreeMap::new();
        let mut timestamp_counts = BTreeMap::new();
        for entry in self.entries.values_mut() {
            let event = &entry.event;
            if streams
                .insert((event.source, event.source_sequence), event.id)
                .is_some()
            {
                return Err(ClockErrorV1::DuplicateSourceSequence(
                    event.source,
                    event.source_sequence,
                ));
            }
            let count = timestamp_counts.entry(event.at.ts).or_insert(0usize);
            *count += 1;
            if *count > self.config.max_events_per_timestamp {
                return Err(ClockErrorV1::TimestampCapacityExceeded(event.at.ts));
            }
            entry.predecessors.clone_from(&event.causes);
        }
        let mut previous = None;
        for ((source, _), id) in streams {
            if let Some((previous_source, previous_id)) = previous
                && previous_source == source
            {
                self.entries
                    .get_mut(&id)
                    .expect("stream entry exists")
                    .predecessors
                    .push(previous_id);
            }
            previous = Some((source, id));
        }
        let mut indegree = BTreeMap::new();
        let mut successors: BTreeMap<EventIdV1, Vec<EventIdV1>> = BTreeMap::new();
        for (id, entry) in &self.entries {
            let unique: BTreeSet<_> = entry.predecessors.iter().copied().collect();
            indegree.insert(*id, unique.len());
            for cause in unique {
                let predecessor = self
                    .entries
                    .get(&cause)
                    .ok_or(ClockErrorV1::UnknownCause(cause))?;
                if predecessor.event.at > entry.event.at
                    || (entry.dispatched && !predecessor.dispatched)
                {
                    return Err(ClockErrorV1::RetrogradeDependency { cause, event: *id });
                }
                successors.entry(cause).or_default().push(*id);
            }
            for cause in &entry.event.causes {
                if self.entries[cause].event.times.known_at(entry.event.actor) > entry.event.at.ts {
                    return Err(ClockErrorV1::CauseBeforeAvailability {
                        cause: *cause,
                        event: *id,
                        actor: entry.event.actor,
                    });
                }
            }
        }
        let mut ready: BTreeSet<_> = indegree
            .iter()
            .filter_map(|(id, count)| (*count == 0).then_some(*id))
            .collect();
        let mut visited = 0;
        while let Some(id) = ready.pop_first() {
            visited += 1;
            for successor in successors.get(&id).into_iter().flatten() {
                let count = indegree.get_mut(successor).expect("successor exists");
                *count -= 1;
                if *count == 0 {
                    ready.insert(*successor);
                }
            }
        }
        if visited != self.entries.len() {
            return Err(ClockErrorV1::Cycle);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "causal_clock_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "causal_clock/differential_tests.rs"]
mod differential_tests;
