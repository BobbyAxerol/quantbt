//! One bounded cold-path state codec shared by existing financial owners.
mod digest;
pub(crate) mod labels;
mod wire;
pub(crate) mod blob;
pub(crate) use digest::{Sha256, digest};
pub(crate) use wire::{MAX_BYTES, decode, encode, sorted_set};
