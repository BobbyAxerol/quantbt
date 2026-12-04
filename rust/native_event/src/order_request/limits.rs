use super::parse::*;
use pyo3::prelude::*;
use quantbt_engine::account::carry::CarryBundleV1;

pub(super) const MAXIMUM_EVENTS: usize = 1_000_000;

#[derive(Clone, Copy)]
pub(super) struct Limits {
    pub maximum_events: usize,
    pub max_events_per_timestamp: usize,
    pub max_microstep: u32,
}

fn setting(row: &Bound<'_, PyAny>, name: &str, default: i64, low: i64, high: i64) -> PyResult<i64> {
    let value = match optional_attr(row, name)? {
        Some(value) => integer(&value, name)?,
        None => default,
    };
    if !(low..=high).contains(&value) {
        return Err(error(format!("{name} must be in [{low}, {high}]")));
    }
    Ok(value)
}

impl Limits {
    pub fn read(bundle: &Bound<'_, PyAny>, carry: Option<&CarryBundleV1>) -> PyResult<Self> {
        let mut result = Self {
            maximum_events: setting(bundle, "maximum_events", 65_536, 1, MAXIMUM_EVENTS as i64)?
                as usize,
            max_events_per_timestamp: setting(
                bundle,
                "max_events_per_timestamp",
                4_096,
                1,
                MAXIMUM_EVENTS as i64,
            )? as usize,
            max_microstep: setting(bundle, "max_microstep", 1_024, 0, i64::from(u32::MAX))? as u32,
        };
        if let Some(carry) = carry {
            if carry.version != 1
                || carry.maximum_events == 0
                || carry.max_events_per_timestamp == 0
            {
                return Err(error("existing carry version/clock bounds"));
            }
            result.maximum_events = result.maximum_events.min(carry.maximum_events);
            result.max_events_per_timestamp = result
                .max_events_per_timestamp
                .min(carry.max_events_per_timestamp);
            result.max_microstep = result.max_microstep.min(carry.max_microstep);
        }
        Ok(result)
    }

    pub fn input_size(self, counts: &[usize]) -> PyResult<()> {
        let total = counts
            .iter()
            .try_fold(0usize, |total, count| total.checked_add(*count))
            .ok_or_else(|| error("combined input capacity overflow"))?;
        if total > self.maximum_events {
            return Err(error(
                "combined financial/carry/order inputs exceed maximum_events",
            ));
        }
        Ok(())
    }
}
