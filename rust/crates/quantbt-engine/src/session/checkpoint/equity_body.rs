//! The first word of an old body is a bounded range start or string length.
//! A tagged prefix therefore cannot collide with a valid legacy body.
//! Keep zero-carry packets byte-identical, including their outer digests.
use super::{CommittedSessionStateV1, codec};
const COST_TAG: &[u8; 8] = b"QBTAC001";
const TAG: &[u8; 8] = b"QBTEQ001";

pub(super) fn encode<T: serde::Serialize>(
    data: &T,
    state: &CommittedSessionStateV1,
) -> Result<Vec<u8>, String> {
    let residual = state.state.equity_residual;
    let mut bytes = codec::encode(data).map_err(|e| e.to_string())?;
    if residual != 0.0 {
        if !residual.is_finite() || bytes.len() > codec::MAX_BYTES - 16 {
            return Err("invalid checkpoint equity residual or length".to_owned());
        }
        let mut extended = Vec::with_capacity(bytes.len() + 16);
        extended.extend_from_slice(TAG);
        extended.extend_from_slice(&residual.to_le_bytes());
        extended.append(&mut bytes);
        bytes = extended;
    }
    let owners = state
        .owned_execution
        .iter()
        .flat_map(|book| book.book.lots.iter().map(|lot| lot.cost_remainder));
    let journal = state
        .executed_outcomes
        .iter()
        .flat_map(|journal| journal.entry_state());
    let values = owners.chain(journal);
    if values.clone().any(|x| x != 0.0) {
        let len = values.clone().count() * 8;
        if len + 16 + bytes.len() > codec::MAX_BYTES {
            return Err("checkpoint entry cost size".into());
        }
        let mut extended = Vec::with_capacity(len + 16 + bytes.len());
        extended.extend_from_slice(COST_TAG);
        extended.extend_from_slice(&(len as u64).to_le_bytes());
        for value in values {
            if !value.is_finite() {
                return Err("nonfinite checkpoint entry cost".into());
            }
            extended.extend_from_slice(&value.to_le_bytes());
        }
        extended.append(&mut bytes);
        return Ok(extended);
    }
    Ok(bytes)
}

pub(super) fn decode<T: serde::de::DeserializeOwned>(
    bytes: &[u8],
) -> Result<(T, f64, &[u8]), String> {
    let (extra, bytes) = if let Some(after) = bytes.strip_prefix(COST_TAG) {
        let (count, body) = after
            .split_at_checked(8)
            .ok_or("truncated checkpoint entry cost length")?;
        let n = usize::try_from(u64::from_le_bytes(count.try_into().unwrap()))
            .map_err(|_| "checkpoint entry cost length")?;
        if n == 0 || !n.is_multiple_of(8) {
            return Err("invalid checkpoint entry cost length".into());
        }
        body.split_at_checked(n)
            .ok_or("truncated checkpoint entry cost")?
    } else {
        (&[][..], bytes)
    };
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
    Ok((
        codec::decode(body).map_err(|e| e.to_string())?,
        residual,
        extra,
    ))
}

pub(super) fn apply(state: &mut CommittedSessionStateV1, extra: &[u8]) -> Result<(), String> {
    if extra.is_empty() {
        if let Some(journal) = &mut state.executed_outcomes {
            journal.restore_remainders(&[])?;
        }
        return Ok(());
    }
    let values = extra
        .as_chunks::<8>()
        .0
        .iter()
        .map(|word| f64::from_le_bytes(*word))
        .collect::<Vec<_>>();
    let n = state
        .owned_execution
        .as_ref()
        .map_or(0, |v| v.book.lots.len());
    if values.iter().any(|v| !v.is_finite()) || values.iter().all(|v| *v == 0.) || values.len() < n
    {
        return Err("invalid checkpoint entry costs".into());
    }
    if let Some(owner) = &mut state.owned_execution {
        for (lot, &value) in owner.book.lots.iter_mut().zip(&values) {
            if lot.quantity == 0. && value != 0. {
                return Err("entry cost without position".into());
            }
            lot.cost_remainder = value;
        }
    }
    if let Some(journal) = &mut state.executed_outcomes {
        if values.len() == n {
            return Err("missing outcome entry costs".into());
        }
        journal.restore_remainders(&values[n..])?;
    } else if values.len() != n {
        return Err("unexpected outcome entry costs".into());
    }
    Ok(())
}
