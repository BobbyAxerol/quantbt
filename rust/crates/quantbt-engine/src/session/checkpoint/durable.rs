//! Explicit full-session state, separate from arbitrary strategy/reducer codecs.
use super::*;
use crate::checkpoint_codec::{Sha256, digest};

pub const DURABLE_SESSION_SCHEMA_V1: &str = "quantbt.full_session_checkpoint.v1";
/// Quantity-rule V2 changes the financial continuation ABI; V1 bytes must not resume here.
pub const DURABLE_SESSION_SCHEMA_V2: &str = "quantbt.full_session_checkpoint.v2";
pub const DURABLE_SESSION_SCHEMA_V3: &str = "quantbt.full_session_checkpoint.v3";
const MAGIC: &[u8; 8] = b"QBTSC003";
const HEADER: usize = 8 + 8 + 32;

fn failure(message: impl std::fmt::Display, bar: Option<usize>) -> RuntimeFailureV1 {
    RuntimeFailureV1 {
        code: RuntimeErrorCodeV1::CheckpointMismatch,
        message: format!("durable checkpoint: {message}"),
        committed_bar: bar,
    }
}

fn market_identity(m: &FullMarketData) -> [u8; 32] {
    let mut h = Sha256::new();
    h.update(b"quantbt.full_market_data.bits.v1");
    h.update(&(m.n_bars as u64).to_le_bytes());
    h.update(&(m.n_symbols as u64).to_le_bytes());
    h.update(&(m.timestamps_ns.len() as u64).to_le_bytes());
    for v in m.timestamps_ns.iter() {
        h.update(&v.to_le_bytes());
    }
    for values in [
        &m.opens, &m.highs, &m.lows, &m.closes, &m.volumes, &m.funding,
    ] {
        h.update(&(values.len() as u64).to_le_bytes());
        for value in values.iter() {
            h.update(&value.to_bits().to_le_bytes());
        }
    }
    h.update(&(m.funding_mask.len() as u64).to_le_bytes());
    for b in m.funding_mask.iter() {
        h.update(&[u8::from(*b)]);
    }
    h.finish()
}

impl SessionCheckpointV1 {
    /// A bounded private-state format for the same declared financial ABI.
    /// Caller bytes have their own explicit schema; no code is serialized.
    pub fn durable_bytes(&self) -> Result<Vec<u8>, RuntimeFailureV1> {
        let body = equity_body::encode(&self.data, &self.data)
            .map_err(|e| failure(e, self.data.committed_bar))?;
        let mut bytes = Vec::with_capacity(HEADER + body.len() + 32);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&(body.len() as u64).to_le_bytes());
        bytes.extend_from_slice(&market_identity(&self.market));
        bytes.extend_from_slice(&body);
        let hash = digest(&bytes);
        bytes.extend_from_slice(&hash);
        Ok(bytes)
    }

    fn from_durable(bytes: &[u8], market: Arc<FullMarketData>) -> Result<Self, RuntimeFailureV1> {
        if bytes.len() < HEADER + 32
            || bytes.len() > codec::MAX_BYTES + HEADER + 32
            || &bytes[..8] != MAGIC
        {
            return Err(failure("wrong schema/version or byte limit", None));
        }
        let len = u64::from_le_bytes(bytes[8..16].try_into().unwrap());
        if len != (bytes.len() - HEADER - 32) as u64
            || digest(&bytes[..bytes.len() - 32]).as_slice() != &bytes[bytes.len() - 32..]
        {
            return Err(failure("length or SHA-256 integrity mismatch", None));
        }
        if bytes[16..48] != market_identity(&market) {
            return Err(failure("immutable market identity mismatch", None));
        }
        let (mut data, residual, costs) =
            equity_body::decode::<CommittedSessionStateV1>(&bytes[HEADER..bytes.len() - 32])
                .map_err(|e| failure(e, None))?;
        data.state.equity_residual = residual;
        equity_body::apply(&mut data, costs).map_err(|e| failure(e, None))?;
        CallerStateV1::new(data.caller.schema.clone(), data.caller.bytes.to_vec())
            .map_err(|e| failure(e, None))?;
        data.state
            .validate_committed_shape(
                market.n_symbols,
                data.range.1.saturating_sub(data.range.0),
                data.committed_bar,
            )
            .map_err(|e| failure(e, None))?;
        if let Some(journal) = &data.executed_outcomes {
            journal
                .validate_checkpoint_shape(market.n_symbols)
                .map_err(|e| failure(e, None))?;
        }
        if let Some(owned) = &data.owned_execution {
            owned
                .validate_checkpoint_shape()
                .map_err(|e| failure(e, None))?;
        }
        Ok(Self { market, data })
    }
}

impl FullSession {
    pub fn decode_durable_checkpoint(
        &self,
        bytes: &[u8],
    ) -> Result<SessionCheckpointV1, RuntimeFailureV1> {
        SessionCheckpointV1::from_durable(bytes, Arc::clone(&self.market))
    }
    /// Resolve immutable market ownership from the prepared target, validate
    /// the entire envelope, then use the ordinary committed restore admission.
    pub fn restore_durable_session(
        &mut self,
        bytes: &[u8],
        caller_schema: &str,
    ) -> Result<CallerStateV1, RuntimeFailureV1> {
        let checkpoint = self.decode_durable_checkpoint(bytes)?;
        self.restore_session(&checkpoint, caller_schema)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn durable_codec_preserves_float_bits_and_map_seed_independence() {
        use std::collections::HashMap;
        let mut a = HashMap::new();
        a.insert((2i64, -3i64), vec![f64::INFINITY, -0.0, f64::from_bits(1)]);
        a.insert((1, 7), vec![f64::from_bits(0x7ff8000000000123)]);
        let mut b: HashMap<(i64, i64), Vec<f64>> = HashMap::new();
        b.insert((1, 7), a[&(1, 7)].clone());
        b.insert((2, -3), a[&(2, -3)].clone());
        let bytes = codec::encode(&a).unwrap();
        assert_eq!(codec::encode(&b).unwrap(), bytes);
        let back: HashMap<(i64, i64), Vec<f64>> = codec::decode(&bytes).unwrap();
        for (key, values) in a {
            assert_eq!(
                values.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
                back[&key].iter().map(|v| v.to_bits()).collect::<Vec<_>>()
            );
        }
        for cut in 0..bytes.len() {
            assert!(codec::decode::<HashMap<(i64, i64), Vec<f64>>>(&bytes[..cut]).is_err());
        }
        let mut too_long = bytes.clone();
        too_long.extend_from_slice(&[0]);
        assert!(codec::decode::<HashMap<(i64, i64), Vec<f64>>>(&too_long).is_err());
        assert!(codec::decode::<Vec<u64>>(&u64::MAX.to_le_bytes()).is_err());
    }
}
