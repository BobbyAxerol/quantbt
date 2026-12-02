//! One bounded cold-path state codec shared by existing financial owners.
pub(crate) mod blob;
mod digest;
pub(crate) mod labels;
mod wire;
pub(crate) use digest::{Sha256, digest};
pub(crate) use wire::{MAX_BYTES, decode, encode, sorted_set};
