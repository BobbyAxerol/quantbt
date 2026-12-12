//! The first word of an old body is a bounded range start or string length.
//! A tagged prefix therefore cannot collide with a valid legacy body.
//! Keep zero-carry packets byte-identical, including their outer digests.
use super::codec;
const TAG: &[u8; 8] = b"QBTEQ001";

pub(super) fn encode<T: serde::Serialize>(data: &T, residual: f64) -> Result<Vec<u8>, String> {
    let mut bytes = codec::encode(data).map_err(|e| e.to_string())?;
    if residual != 0.0 {
        if !residual.is_finite() || bytes.len() > codec::MAX_BYTES - 16 {
            return Err("invalid checkpoint equity residual or length".to_owned());
        }
        let mut extended = Vec::with_capacity(bytes.len() + 16);
        extended.extend_from_slice(TAG);
        extended.extend_from_slice(&residual.to_le_bytes());
        extended.append(&mut bytes);
        return Ok(extended);
    }
    Ok(bytes)
}

pub(super) fn decode<T: serde::de::DeserializeOwned>(bytes: &[u8]) -> Result<(T, f64), String> {
    let (body, residual) = if let Some(after) = bytes.strip_prefix(TAG) {
        let (bits, rest) = after
            .split_at_checked(8)
            .ok_or("truncated equity residual")?;
        let carry = f64::from_le_bytes(bits.try_into().unwrap());
        if !carry.is_finite() || carry == 0.0 {
            return Err("invalid equity residual".to_owned());
        }
        (rest, carry)
    } else {
        (bytes, 0.0)
    };
    Ok((codec::decode(body).map_err(|e| e.to_string())?, residual))
}
