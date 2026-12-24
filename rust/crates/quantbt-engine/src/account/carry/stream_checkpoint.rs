//! Root-bound durable input generations. The old QBTFC001 wire is unchanged.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec as codec, session::CallerStateV1};
use serde::{Deserialize, Serialize};

pub const FINANCIAL_CHECKPOINT_SCHEMA_V2: &str = "quantbt.financial_owner_checkpoint.v2";
const MAGIC: &[u8; 8] = b"QBTFC002";
const HEDGE_MAGIC: &[u8; 8] = b"QBTFC003";
/// The same packets followed by nonzero released protection rights.
const RELEASED_MAGIC: &[u8; 8] = b"QBTFR002";
const HEDGE_RELEASED_MAGIC: &[u8; 8] = b"QBTFR003";
const HEADER: usize = 48;
// Owner metadata has its own budget; it cannot consume the caller's 1MiB.
const MAX_OWNER_METADATA: usize = 4 * 1024 * 1024;

/// The driver's explicit typed codec shares the checkpoint byte bounds while
/// keeping opaque caller payloads outside its metadata budget.
pub fn encode_financial_owner_metadata_v2<T: Serialize>(value: &T) -> FinancialResult<Vec<u8>> {
    let bytes = codec::encode(value).map_err(|_| invalid())?;
    if bytes.len() > MAX_OWNER_METADATA {
        return Err(invalid());
    }
    Ok(bytes)
}
pub fn decode_financial_owner_metadata_v2<T: serde::de::DeserializeOwned>(
    bytes: &[u8],
) -> FinancialResult<T> {
    if bytes.len() > MAX_OWNER_METADATA {
        return Err(invalid());
    }
    codec::decode(bytes).map_err(|_| invalid())
}
pub fn financial_checkpoint_sha256_v2(bytes: &[u8]) -> [u8; 32] {
    codec::digest(bytes)
}

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("financial stream checkpoint identity, state or integrity")
}
fn metadata_valid(schema: &str, bytes: &[u8]) -> bool {
    !schema.is_empty()
        && schema.len() <= 128
        && schema.is_ascii()
        && bytes.len() <= MAX_OWNER_METADATA
}
fn validated_caller(caller: &CallerStateV1, schema: &str) -> FinancialResult<CallerStateV1> {
    if caller.schema() != schema {
        return Err(invalid());
    }
    CallerStateV1::new(caller.schema().to_owned(), caller.bytes().to_vec()).map_err(|_| invalid())
}

#[derive(Serialize)]
struct BorrowedPacket<'a> {
    session: &'a CarrySessionV1,
    stream: &'a FinancialInputStreamV2,
    owner_schema: &'a str,
    #[serde(with = "codec::blob")]
    owner_metadata: &'a [u8],
    caller: &'a CallerStateV1,
}
#[derive(Deserialize)]
struct Packet {
    session: CarrySessionV1,
    stream: FinancialInputStreamV2,
    owner_schema: String,
    #[serde(with = "codec::blob")]
    owner_metadata: Vec<u8>,
    caller: CallerStateV1,
}

/// A driver validates its metadata before the single native publication.
/// The decoded old owner never becomes a live financial authority.
pub struct FinancialStreamCheckpointV2 {
    packet: Packet,
    packet_sha256: [u8; 32],
}
impl FinancialStreamCheckpointV2 {
    pub fn caller_state(&self) -> &CallerStateV1 {
        &self.packet.caller
    }
    pub fn owner_metadata(&self) -> &[u8] {
        &self.packet.owner_metadata
    }
    pub fn stream(&self) -> &FinancialInputStreamV2 {
        &self.packet.stream
    }
    pub fn frontier(&self) -> Option<i64> {
        self.packet.session.frontier
    }
    pub fn validate_imported_product_boundary(
        &self,
        boundary: &super::ImportedProductBoundaryV1,
    ) -> FinancialResult<()> {
        let session = &self.packet.session;
        boundary.validate_clocked_inputs(
            session.financial.values(),
            session.economic.values(),
            &session.clock,
        )?;
        boundary.validate_restored_claims(session)
    }
    pub fn validate_imported_fx_boundary(
        &self,
        boundary: &super::ImportedFxBoundaryV1,
        root: &CarrySessionV1,
    ) -> FinancialResult<()> {
        boundary.validate_restored(root, &self.packet.session)
    }
    /// Checked before the target changes: a packet that already booked a
    /// predecessor fact again is refused.
    pub fn validate_imported_spent_identities(
        &self,
        spent: &crate::account::native_currency::SpentIdentitiesV1,
    ) -> FinancialResult<()> {
        self.packet.session.account.validate_spent_identities(spent)
    }
    pub fn validate_imported_opening_frontier(&self, opening_at: i64) -> FinancialResult<()> {
        let session = &self.packet.session;
        super::validate_imported_opening_frontier(
            opening_at,
            session.imported_funding_history().map(|row| row.opening_at),
            session
                .financial
                .values()
                .chain(session.account.history.iter()),
            self.packet
                .stream
                .external_carry_ids()
                .filter_map(|id| session.economic.get(id)),
        )
    }
}

pub(super) fn hedge_root(events: &std::collections::BTreeMap<u64, CarryEventV1>) -> bool {
    use crate::orders::execution_v1::{HEDGE_ORDER_SIDES_SETUP_EVENT_ID, OrderActionV1};
    events
        .get(&HEDGE_ORDER_SIDES_SETUP_EVENT_ID)
        .is_some_and(|event| {
            matches!(
                event.action,
                CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_))
            )
        })
}

impl CarrySessionV1 {
    pub(super) fn hedge_checkpoint_root(&self) -> bool {
        hedge_root(&self.economic)
    }

    fn stream_checkpoint_magic(&self, released: bool) -> &'static [u8; 8] {
        match (self.hedge_checkpoint_root(), released) {
            (false, false) => MAGIC,
            (true, false) => HEDGE_MAGIC,
            (false, true) => RELEASED_MAGIC,
            (true, true) => HEDGE_RELEASED_MAGIC,
        }
    }

    fn validate_stream_checkpoint_root_v2(
        &self,
        root: &FinancialInputStreamV2,
    ) -> FinancialResult<()> {
        if !self.pristine_checkpoint_target()
            || root.generation() != 0
            || self.initial_checkpoint_identity()? != root.root_identity()
        {
            return Err(invalid());
        }
        self.validate_financial_input_stream_v2(root)
    }

    fn validate_stream_checkpoint_source_v2(
        &self,
        root: &FinancialInputStreamV2,
        packet: &Packet,
    ) -> FinancialResult<()> {
        self.validate_stream_checkpoint_root_v2(root)?;
        let source = &packet.session;
        if !packet.stream.has_root(root)
            || source.durable_identity != Some(root.root_identity())
            || source.hedge_checkpoint_root() != self.hedge_checkpoint_root()
            || codec::encode(&self.account.plan).map_err(|_| invalid())?
                != codec::encode(&source.account.plan).map_err(|_| invalid())?
            || self.account.opening != source.account.opening
            || self.retention != source.retention
            || self.mode != source.mode
            || self.order_callbacks != source.order_callbacks
            || self.clock.config() != source.clock.config()
            || self.work_order_contract != source.work_order_contract
            || self.work_bar_controller_contract != source.work_bar_controller_contract
            || self.fx_invalidation_enabled != source.fx_invalidation_enabled
            || self
                .financial
                .iter()
                .any(|(id, event)| source.financial.get(id) != Some(event))
            || self
                .economic
                .iter()
                .any(|(id, event)| source.economic.get(id) != Some(event))
            || self.financial.keys().chain(self.economic.keys()).any(|id| {
                self.clock
                    .registered_event_v2(crate::session::causal_clock::EventIdV1(*id))
                    != source
                        .clock
                        .registered_event_v2(crate::session::causal_clock::EventIdV1(*id))
            })
            || self
                .observations
                .as_ref()
                .map(FinancialObservationHistoryV1::checkpoint_configuration)
                .transpose()?
                != source
                    .observations
                    .as_ref()
                    .map(FinancialObservationHistoryV1::checkpoint_configuration)
                    .transpose()?
        {
            return Err(invalid());
        }
        source.validate_financial_input_stream_v2(&packet.stream)
    }

    pub fn durable_financial_stream_checkpoint_v2(
        &self,
        stream: &FinancialInputStreamV2,
        owner_schema: &str,
        owner_metadata: &[u8],
        caller: CallerStateV1,
    ) -> FinancialResult<Vec<u8>> {
        if !metadata_valid(owner_schema, owner_metadata) {
            return Err(invalid());
        }
        validated_caller(&caller, caller.schema())?;
        self.validate_financial_input_stream_v2(stream)?;
        self.validate_durable_state()?;
        let released = self.released_protection_rows();
        let mut body = codec::encode(&BorrowedPacket {
            session: self,
            stream,
            owner_schema,
            owner_metadata,
            caller: &caller,
        })
        .map_err(|_| invalid())?;
        if !released.is_empty() {
            body.extend(codec::encode(&released).map_err(|_| invalid())?);
        }
        let mut packet = Vec::with_capacity(HEADER + body.len() + 32);
        packet.extend_from_slice(self.stream_checkpoint_magic(!released.is_empty()));
        packet.extend_from_slice(&(body.len() as u64).to_le_bytes());
        packet.extend_from_slice(&stream.root_identity());
        packet.extend_from_slice(&body);
        let hash = codec::digest(&packet);
        packet.extend_from_slice(&hash);
        Ok(packet)
    }

    /// The caller supplies the expected full packet SHA from its durable store.
    /// A pristine root declares no appended future inputs and runs no prefix.
    pub fn decode_financial_stream_checkpoint_v2(
        &self,
        root: &FinancialInputStreamV2,
        bytes: &[u8],
        expected_sha256: [u8; 32],
        owner_schema: &str,
        caller_schema: &str,
    ) -> FinancialResult<FinancialStreamCheckpointV2> {
        self.validate_stream_checkpoint_root_v2(root)?;
        if bytes.len() < HEADER + 32
            || bytes.len() > codec::MAX_BYTES + HEADER + 32
            || (&bytes[..8] != self.stream_checkpoint_magic(false)
                && &bytes[..8] != self.stream_checkpoint_magic(true))
            || bytes[16..48] != root.root_identity()
            || u64::from_le_bytes(bytes[8..16].try_into().unwrap())
                != (bytes.len() - HEADER - 32) as u64
            || codec::digest(bytes) != expected_sha256
            || codec::digest(&bytes[..bytes.len() - 32]).as_slice() != &bytes[bytes.len() - 32..]
        {
            return Err(invalid());
        }
        let body = &bytes[HEADER..bytes.len() - 32];
        let mut packet: Packet;
        if &bytes[..8] == self.stream_checkpoint_magic(true) {
            let released;
            (packet, released) = codec::decode(body).map_err(|_| invalid())?;
            packet.session.restore_released_protection(released)?;
        } else {
            packet = codec::decode(body).map_err(|_| invalid())?;
        }
        if packet.owner_schema != owner_schema
            || !metadata_valid(&packet.owner_schema, &packet.owner_metadata)
        {
            return Err(invalid());
        }
        packet.caller = validated_caller(&packet.caller, caller_schema)?;
        self.validate_stream_checkpoint_source_v2(root, &packet)?;
        packet.session.validate_durable_state()?;
        packet.session.validate_recorded_stream_checkpoint()?;
        Ok(FinancialStreamCheckpointV2 {
            packet,
            packet_sha256: expected_sha256,
        })
    }

    pub fn restore_financial_stream_checkpoint_v2(
        &mut self,
        root: &FinancialInputStreamV2,
        checkpoint: FinancialStreamCheckpointV2,
        owner_schema: &str,
        caller_schema: &str,
    ) -> FinancialResult<(CallerStateV1, FinancialInputStreamV2)> {
        let FinancialStreamCheckpointV2 {
            mut packet,
            packet_sha256,
        } = checkpoint;
        if packet.owner_schema != owner_schema || packet.caller.schema() != caller_schema {
            return Err(invalid());
        }
        self.validate_stream_checkpoint_source_v2(root, &packet)?;
        let restored = packet.session.fork_durable_continuation_v1(packet_sha256)?;
        packet
            .stream
            .rebind_owner(packet.session.account.owner, restored.account.owner)?;
        restored.validate_financial_input_stream_v2(&packet.stream)?;
        *self = restored;
        Ok((packet.caller, packet.stream))
    }
}

#[cfg(test)]
#[path = "stream_checkpoint_tests.rs"]
mod tests;
