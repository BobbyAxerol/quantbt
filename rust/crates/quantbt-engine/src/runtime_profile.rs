//! Local diagnostic feature only. Not account state, a public metric, or a
//! release default. One serial financial owner per thread in the profile harness.
use std::{cell::RefCell, collections::BTreeMap, fmt::Write, time::Instant};

thread_local! {
    static STATS: RefCell<BTreeMap<&'static str, (u64, u128, u64)>> = RefCell::new(BTreeMap::new());
}

pub struct Span {
    name: &'static str,
    started: Instant,
    units: u64,
}

impl Span {
    pub fn new(name: &'static str, units: usize) -> Self {
        Self {
            name,
            started: Instant::now(),
            units: units as u64,
        }
    }
}

impl Drop for Span {
    fn drop(&mut self) {
        let elapsed = self.started.elapsed().as_nanos();
        STATS.with_borrow_mut(|stats| {
            let row = stats.entry(self.name).or_default();
            row.0 += 1;
            row.1 += elapsed;
            row.2 += self.units;
        });
    }
}

pub fn reset() {
    STATS.with_borrow_mut(BTreeMap::clear);
}

pub fn dump() {
    STATS.with_borrow(|stats| {
        let mut rows = Vec::with_capacity(stats.len());
        for (name, (calls, ns, units)) in stats {
            let mut row = String::new();
            // Labels are fixed ASCII literals in this feature, never user input.
            write!(&mut row, "\"{name}\":{{\"calls\":{calls},\"ns\":{ns},\"units\":{units}}}").unwrap();
            rows.push(row);
        }
        eprintln!("Q121_RUNTIME_PROFILE {{\"schema\":\"quantbt.q121163.rust_profile.v1\",\"spans\":{{{}}}}}", rows.join(","));
    });
}
