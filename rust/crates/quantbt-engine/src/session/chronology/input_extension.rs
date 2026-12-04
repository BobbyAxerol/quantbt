//! Change only an admitted input calendar, keeping chronology and money state.
use super::*;
use crate::checkpoint_codec as codec;

fn same(a: &[f64], b: &[f64]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(x, y)| x.to_bits() == y.to_bits())
}
impl ChronologyStateV1 {
    pub(in crate::session) fn stream_minimum_notionals(&self) -> &[f64] {
        &self.identity.minimum_notionals
    }
    pub(in crate::session) fn stream_capacity_closeout(
        &self,
    ) -> Option<&CapacityCloseoutWitnessV2> {
        self.capacity_closeout.as_ref()
    }
    pub(in crate::session) fn stream_profile_arc(&self) -> Arc<ChronologicalOHLCV1> {
        Arc::clone(&self.identity.profile)
    }
    pub(in crate::session) fn stream_configuration_bytes(&self) -> Result<Vec<u8>, String> {
        self.identity.stream_configuration_bytes()
    }
    pub(in crate::session) fn prepare_stream_profile(
        &self,
        preparation: &ChronologicalPreparationV1,
    ) -> Result<ChronologyIdentityV1, String> {
        let old = &self.identity.profile;
        let new = preparation.profile();
        if old.path() != new.path()
            || old.ingress() != new.ingress()
            || new.opening_ns().get(..old.opening_ns().len()) != Some(old.opening_ns())
            || !same(
                &self.identity.minimum_notionals,
                preparation.minimum_notionals(),
            )
            || !same(&self.initial_prices, &preparation.initial_prices)
        {
            return Err(
                "bar stream changed its calendar prefix, path, minimum notional or initial prices"
                    .into(),
            );
        }
        let mut identity = self.identity.clone();
        identity.profile = Arc::clone(&preparation.profile);
        Ok(identity)
    }
    pub(in crate::session) fn apply_stream_profile(&mut self, identity: ChronologyIdentityV1) {
        self.identity = identity;
    }
}

impl ChronologyIdentityV1 {
    pub(in crate::session) fn stream_profile_arc(&self) -> Arc<ChronologicalOHLCV1> {
        Arc::clone(&self.profile)
    }
    pub(in crate::session) fn stream_configuration_bytes(&self) -> Result<Vec<u8>, String> {
        codec::encode(&(
            self.profile.path(),
            self.profile.ingress(),
            &self.minimum_notionals,
            self.capture_commands,
            self.retain_order_journal,
            self.forced_closeout_fee,
            self.capacity_closeout_fee,
        ))
        .map_err(|e| e.to_string())
    }
}
