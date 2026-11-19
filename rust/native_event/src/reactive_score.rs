//! Compatibility imports for the shared legacy event-score owner.

#[path = "reactive_score_work.rs"]
pub(crate) mod work;

pub(crate) use quantbt_engine::legacy_event_score::{
    ReactiveOnlineScoreV1, ReactiveScoreSnapshotV1,
};
