//! Q121 external identity mapping, prepared once; definition revisions are not inventory IDs.

use crate::ids::{AccountId, InstrumentId};
use std::collections::HashSet;

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct StableInstrumentKeyV1(pub [u8; 32]);

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct DefinitionRefV1 {
    pub instrument: StableInstrumentKeyV1,
    pub revision_digest: [u8; 32],
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub enum InventorySideV1 {
    Net,
    Long,
    Short,
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct PhysicalPositionKeyV1 {
    pub account: AccountId,
    pub instrument: InstrumentId,
    pub side: InventorySideV1,
}

/// Caller column order is authoritative; strings and aliases never enter the hot loop.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DenseIdentityMapV1 {
    stable_keys: Vec<StableInstrumentKeyV1>,
}

impl DenseIdentityMapV1 {
    pub fn new(keys: Vec<StableInstrumentKeyV1>) -> Result<Self, &'static str> {
        if keys.is_empty() || keys.len() > u32::MAX as usize {
            return Err("invalid identity-map length");
        }
        let unique: HashSet<_> = keys.iter().copied().collect();
        if unique.len() != keys.len() {
            return Err("duplicate physical instrument binding");
        }
        Ok(Self { stable_keys: keys })
    }

    pub fn stable_key(&self, id: InstrumentId) -> Option<StableInstrumentKeyV1> {
        self.stable_keys.get(id.0 as usize).copied()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn revisions_cannot_duplicate_inventory() {
        let stable = StableInstrumentKeyV1([1; 32]);
        let old = DefinitionRefV1 {
            instrument: stable,
            revision_digest: [2; 32],
        };
        let new = DefinitionRefV1 {
            instrument: stable,
            revision_digest: [3; 32],
        };
        assert_ne!(old, new);
        assert_eq!(old.instrument, new.instrument);
        let position = PhysicalPositionKeyV1 {
            account: AccountId(0),
            instrument: InstrumentId(0),
            side: InventorySideV1::Net,
        };
        assert_eq!(position.instrument, InstrumentId(0));
    }

    #[test]
    fn dense_binding_is_explicit_and_checked() {
        let a = StableInstrumentKeyV1([1; 32]);
        let b = StableInstrumentKeyV1([2; 32]);
        let map = DenseIdentityMapV1::new(vec![b, a]).unwrap();
        assert_eq!(map.stable_key(InstrumentId(0)), Some(b));
        assert_eq!(map.stable_key(InstrumentId(1)), Some(a));
        assert_eq!(map.stable_key(InstrumentId(2)), None);
        assert!(DenseIdentityMapV1::new(vec![a, a]).is_err());
        assert!(DenseIdentityMapV1::new(vec![]).is_err());
    }
}
