//! A generated batch can append source streams without changing existing edges.
//! Ambiguous/invalid/splicing inputs retain the original full graph validator,
//! including its exact error precedence. Preparation never mutates the clock.
use super::*;

pub(super) struct AppendPlan(BTreeMap<EventIdV1, EntryV1>);

impl CausalClock {
    pub(super) fn prepare_generated_append(&self, events: &[ClockEventV1]) -> Option<AppendPlan> {
        let mut staged = BTreeMap::new();
        let mut streams = BTreeMap::new();
        let mut timestamps = BTreeMap::new();
        for event in events {
            if self.entries.contains_key(&event.id)
                || staged.contains_key(&event.id)
                || streams
                    .insert((event.source, event.source_sequence), event.id)
                    .is_some()
            {
                return None;
            }
            let count = timestamps.entry(event.at.ts).or_insert(0usize);
            *count += 1;
            if *count
                + self
                    .index
                    .timestamp_counts
                    .get(&event.at.ts)
                    .copied()
                    .unwrap_or(0)
                > self.config.max_events_per_timestamp
            {
                return None;
            }
            // This optimization is generated-only: causes are original,
            // already-dispatched facts, never new batch siblings.
            for cause in &event.causes {
                let parent = self.entries.get(cause)?;
                if !parent.dispatched
                    || parent.event.at > event.at
                    || parent.event.times.known_at(event.actor) > event.at.ts
                {
                    return None;
                }
            }
            staged.insert(
                event.id,
                EntryV1 {
                    event: event.clone(),
                    predecessors: event.causes.clone(),
                    priority: self.config.phase_policy.priority(event.phase).ok()?,
                    dispatched: false,
                    dispatch_order: 0,
                },
            );
        }
        let mut previous: Option<(SourceIdV1, u64, EventIdV1)> = None;
        for ((source, sequence), id) in streams {
            let prior = match previous {
                Some((last_source, last_sequence, last_id)) if last_source == source => {
                    Some((last_sequence, last_id))
                }
                _ => self
                    .index
                    .streams
                    .range((source, 0)..=(source, u64::MAX))
                    .next_back()
                    .map(|((_, sequence), id)| (*sequence, *id)),
            };
            if let Some((prior_sequence, prior_id)) = prior {
                if prior_sequence >= sequence {
                    return None;
                }
                let prior_at = staged
                    .get(&prior_id)
                    .or_else(|| self.entries.get(&prior_id))?
                    .event
                    .at;
                if prior_at > staged[&id].event.at {
                    return None;
                }
                staged.get_mut(&id)?.predecessors.push(prior_id);
            }
            previous = Some((source, sequence, id));
        }
        Some(AppendPlan(staged))
    }

    pub(super) fn apply_generated_append(&mut self, plan: AppendPlan) {
        let ids: Vec<_> = plan.0.keys().copied().collect();
        self.entries.extend(plan.0);
        for id in ids {
            self.index.insert(&self.entries, id);
        }
    }
}
