//! Derived dependency readiness only; original entries retain all causal history.
use super::*;

type DispatchKey = (ClockInstantV1, u8, SourceIdV1, u64, EventIdV1);

#[derive(Clone, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct ReadyIndex {
    pub(super) ready: BTreeSet<DispatchKey>,
    waiting: BTreeMap<EventIdV1, usize>,
    dependents: BTreeMap<EventIdV1, BTreeSet<EventIdV1>>,
    pub(super) streams: BTreeMap<(SourceIdV1, u64), EventIdV1>,
    pub(super) timestamp_counts: BTreeMap<TimestampNs, usize>,
}

fn key(entry: &EntryV1) -> DispatchKey {
    let event = &entry.event;
    (
        event.at,
        entry.priority,
        event.source,
        event.source_sequence,
        event.id,
    )
}

impl ReadyIndex {
    pub(super) fn from_entries(entries: &BTreeMap<EventIdV1, EntryV1>) -> Self {
        let mut index = Self::default();
        for id in entries.keys() {
            index.insert(entries, *id);
        }
        index
    }

    pub(super) fn insert(&mut self, entries: &BTreeMap<EventIdV1, EntryV1>, id: EventIdV1) {
        let entry = &entries[&id];
        self.streams
            .insert((entry.event.source, entry.event.source_sequence), id);
        *self.timestamp_counts.entry(entry.event.at.ts).or_default() += 1;
        if entry.dispatched {
            return;
        }
        let pending: BTreeSet<_> = entry
            .predecessors
            .iter()
            .copied()
            .filter(|parent| !entries[parent].dispatched)
            .collect();
        self.waiting.insert(id, pending.len());
        if pending.is_empty() {
            self.ready.insert(key(entry));
        }
        for parent in pending {
            self.dependents.entry(parent).or_default().insert(id);
        }
    }

    pub(super) fn dispatched(&mut self, entries: &BTreeMap<EventIdV1, EntryV1>, id: EventIdV1) {
        self.ready.remove(&key(&entries[&id]));
        self.waiting.remove(&id);
        for child in self.dependents.remove(&id).unwrap_or_default() {
            let count = self
                .waiting
                .get_mut(&child)
                .expect("pending dependency child");
            *count -= 1;
            if *count == 0 {
                self.ready.insert(key(&entries[&child]));
            }
        }
    }
}
