//! Capacity inputs extend independently of already consumed native liquidity.
use super::*;
use crate::checkpoint_codec as codec;
use std::sync::Arc;

pub(in crate::session) struct OwnedInputExtensionV1 {
    pub bars: usize,
    pub capacity: Option<Arc<[f64]>>,
}
impl NativeOwnedExecutionV1 {
    pub(in crate::session) fn stream_shape(&self) -> (usize, usize) {
        (self.bars, self.symbols)
    }
    pub(in crate::session) fn stream_capacity_arc(&self) -> Option<Arc<[f64]>> {
        self.capacity.clone()
    }
    pub(in crate::session) fn stream_configuration_bytes(&self) -> Result<Vec<u8>, String> {
        codec::encode(&(
            &self.steps,
            &self.minimum_quantities,
            self.symbols,
            self.limit,
            self.capacity.is_some(),
            &self.book.steps,
            &self.book.multipliers,
            self.book.retain_details,
            self.book.limit,
        ))
        .map_err(|e| e.to_string())
    }
    pub(in crate::session) fn prepare_stream_extension(
        &self,
        bars: usize,
        capacity: Option<Arc<[f64]>>,
    ) -> Result<OwnedInputExtensionV1, String> {
        if bars < self.bars || bars.checked_mul(self.symbols).is_none() {
            return Err("bar stream capacity horizon shrinks or overflows".into());
        }
        match (&self.capacity, &capacity) {
            (None, None) => (),
            (Some(old), Some(new)) => {
                if new.len() != bars * self.symbols
                    || new.get(..old.len()).is_none_or(|prefix| {
                        prefix
                            .iter()
                            .zip(old.iter())
                            .any(|(x, y)| x.to_bits() != y.to_bits())
                    })
                {
                    return Err("bar stream changed its native capacity prefix or shape".into());
                }
                for (i, q) in new.iter().enumerate() {
                    if !q.is_finite() || *q < 0.0 {
                        return Err("bar stream capacity must be finite and nonnegative".into());
                    }
                    capacity_quantity_floor_v2(*q, self.steps[i % self.symbols])?;
                }
            }
            _ => return Err("bar stream cannot switch finite and unlimited capacity".into()),
        }
        Ok(OwnedInputExtensionV1 { bars, capacity })
    }
    pub(in crate::session) fn apply_stream_extension(&mut self, extension: OwnedInputExtensionV1) {
        self.bars = extension.bars;
        self.capacity = extension.capacity;
    }
}
