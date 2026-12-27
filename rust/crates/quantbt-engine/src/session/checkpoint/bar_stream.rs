//! Root-bound complete input and committed-state continuation; no replay.
use super::*;
use crate::session::input_stream::{
    BarInputStateV1, BarInputStreamV1, BarStreamWorkV1, fresh_owner,
};
use serde::{Deserialize, Serialize};

mod validation;
pub const DURABLE_BAR_STREAM_SCHEMA_V1: &str = "quantbt.bar_input_owner_checkpoint.v1";
const MAGIC: &[u8; 8] = b"QBTBS001";
const HEADER: usize = 48;
const METADATA_LIMIT: usize = 4 * 1024 * 1024;

fn invalid(message: impl std::fmt::Display) -> RuntimeFailureV1 {
    RuntimeFailureV1 {
        code: RuntimeErrorCodeV1::CheckpointMismatch,
        message: format!("bar input stream checkpoint: {message}"),
        committed_bar: None,
    }
}
fn metadata_valid(schema: &str, bytes: &[u8]) -> bool {
    !schema.is_empty() && schema.is_ascii() && schema.len() <= 128 && bytes.len() <= METADATA_LIMIT
}
#[derive(Serialize)]
struct BorrowedPacket<'a> {
    financial_state_schema: &'a str,
    market: &'a FullMarketData,
    data: &'a CommittedSessionStateV1,
    stream: &'a BarInputStateV1,
    owner_schema: &'a str,
    #[serde(with = "codec::blob")]
    owner_metadata: &'a [u8],
}
#[derive(Deserialize)]
struct Packet {
    financial_state_schema: String,
    market: Arc<FullMarketData>,
    data: CommittedSessionStateV1,
    stream: BarInputStateV1,
    owner_schema: String,
    #[serde(with = "codec::blob")]
    owner_metadata: Vec<u8>,
}
/// Decoded off-target state is never a live financial authority.
pub struct BarStreamCheckpointV1 {
    packet: Packet,
    packet_sha256: [u8; 32],
}

/// Immutable original facts only. This object cannot be restored or establish
/// that a caller possessed the original root before execution.
pub struct BarStreamInspectionV1 {
    packet: Packet,
}
impl BarStreamInspectionV1 {
    pub fn owner_schema(&self) -> &str {
        &self.packet.owner_schema
    }
    pub fn account_values(&self) -> (f64, &[f64], bool, i64, i64) {
        self.packet.data.state.stream_account_values()
    }
    pub fn generation(&self) -> u64 {
        self.packet.stream.generation
    }
    pub fn committed_bar(&self) -> Option<usize> {
        self.packet.data.committed_bar
    }
    pub fn market_range(&self) -> (usize, usize) {
        self.packet.data.range
    }
    pub fn market(&self) -> &FullMarketData {
        &self.packet.market
    }
    pub fn input_finalized(&self) -> bool {
        self.packet.stream.finalized
    }
    pub fn cumulative_work(&self) -> BarStreamWorkV1 {
        self.packet.stream.cumulative_work
    }
    pub fn inherited_work(&self) -> Option<BarStreamWorkV1> {
        self.packet.stream.inherited_work
    }
    pub fn physical_suffix_work(&self) -> BarStreamWorkV1 {
        self.packet.stream.physical_suffix_work
    }
    pub fn parent_packet_sha256(&self) -> Option<[u8; 32]> {
        self.packet.stream.parent_packet_sha256
    }
    pub fn caller_state(&self) -> &CallerStateV1 {
        &self.packet.data.caller
    }
    pub fn owner_metadata(&self) -> &[u8] {
        &self.packet.owner_metadata
    }
    pub fn owned_execution(
        &self,
    ) -> Option<&crate::session::owned_execution::NativeOwnedExecutionV1> {
        self.packet.data.owned_execution.as_ref()
    }
    pub fn capacity_closeout(
        &self,
    ) -> Option<&crate::session::chronology::CapacityCloseoutWitnessV2> {
        self.packet
            .data
            .state
            .stream_chronology()
            .and_then(|v| v.stream_capacity_closeout())
    }
    pub fn original_root_prefix_verified(&self) -> bool {
        false
    }
}

fn decode_packet(
    bytes: &[u8],
    expected_sha256: [u8; 32],
    root: Option<[u8; 32]>,
) -> Result<Packet, RuntimeFailureV1> {
    if bytes.len() < HEADER + 32
        || bytes.len() > codec::MAX_BYTES + HEADER + 32
        || &bytes[..8] != MAGIC
        || root.is_some_and(|value| bytes[16..48] != value)
        || u64::from_le_bytes(bytes[8..16].try_into().unwrap())
            != (bytes.len() - HEADER - 32) as u64
        || codec::digest(bytes) != expected_sha256
        || codec::digest(&bytes[..bytes.len() - 32]).as_slice() != &bytes[bytes.len() - 32..]
    {
        return Err(invalid(
            "schema, root, length or full packet SHA256 differs",
        ));
    }
    let (mut packet, residual, costs) =
        equity_body::decode::<Packet>(&bytes[HEADER..bytes.len() - 32]).map_err(invalid)?;
    packet.data.state.equity_residual = residual;
    equity_body::apply(&mut packet.data, costs).map_err(invalid)?;
    if packet.stream.root_identity.as_slice() != &bytes[16..48] {
        return Err(invalid("root envelope/body differs"));
    }
    Ok(packet)
}

/// Decode retained original facts with bounded validation and no live account,
/// financial dispatch or reconstruction. Root restore has separate admission.
pub fn inspect_bar_input_stream_checkpoint_v1(
    bytes: &[u8],
    expected_sha256: [u8; 32],
) -> Result<BarStreamInspectionV1, RuntimeFailureV1> {
    let packet = decode_packet(bytes, expected_sha256, None)?;
    validation::inspect(&packet)?;
    Ok(BarStreamInspectionV1 { packet })
}
impl BarStreamCheckpointV1 {
    pub fn account_values(&self) -> (f64, &[f64], bool, i64, i64) {
        self.packet.data.state.stream_account_values()
    }
    pub fn cumulative_work(&self) -> BarStreamWorkV1 {
        self.packet.stream.cumulative_work
    }
    pub fn market_range(&self) -> (usize, usize) {
        self.packet.data.range
    }
    pub fn owner_metadata(&self) -> &[u8] {
        &self.packet.owner_metadata
    }
    pub fn caller_state(&self) -> &CallerStateV1 {
        &self.packet.data.caller
    }
    pub fn generation(&self) -> u64 {
        self.packet.stream.generation
    }
    pub fn committed_bar(&self) -> Option<usize> {
        self.packet.data.committed_bar
    }
}
impl FullSession {
    pub fn checkpoint_bar_input_stream_v1(
        &self,
        stream: &BarInputStreamV1,
        owner_schema: &str,
        owner_metadata: &[u8],
        caller: CallerStateV1,
    ) -> Result<Vec<u8>, RuntimeFailureV1> {
        self.validate_bar_input_stream_v1(stream).map_err(invalid)?;
        if !metadata_valid(owner_schema, owner_metadata) {
            return Err(invalid("owner metadata/schema bound"));
        }
        CallerStateV1::new(caller.schema().to_owned(), caller.bytes().to_vec()).map_err(invalid)?;
        let checkpoint = self.capture_committed_session_v1(caller)?;
        let body = equity_body::encode(
            &BorrowedPacket {
                financial_state_schema: DURABLE_SESSION_SCHEMA_V3,
                market: &self.market,
                data: &checkpoint.data,
                stream: &stream.state,
                owner_schema,
                owner_metadata,
            },
            &checkpoint.data,
        )
        .map_err(invalid)?;
        let mut bytes = Vec::with_capacity(HEADER + body.len() + 32);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&(body.len() as u64).to_le_bytes());
        bytes.extend_from_slice(&stream.state.root_identity);
        bytes.extend_from_slice(&body);
        let digest = codec::digest(&bytes);
        bytes.extend_from_slice(&digest);
        Ok(bytes)
    }

    pub fn decode_bar_input_stream_checkpoint_v1(
        &self,
        root: &BarInputStreamV1,
        bytes: &[u8],
        expected_sha256: [u8; 32],
        owner_schema: &str,
        caller_schema: &str,
    ) -> Result<BarStreamCheckpointV1, RuntimeFailureV1> {
        validation::pristine_root(self, root)?;
        let packet = decode_packet(bytes, expected_sha256, Some(root.state.root_identity))?;
        validation::packet(self, root, &packet, owner_schema, caller_schema)?;
        Ok(BarStreamCheckpointV1 {
            packet,
            packet_sha256: expected_sha256,
        })
    }

    /// Owner metadata can be validated by the driver before this publication.
    pub fn restore_bar_input_stream_checkpoint_v1(
        &mut self,
        root: &BarInputStreamV1,
        checkpoint: BarStreamCheckpointV1,
        owner_schema: &str,
        caller_schema: &str,
    ) -> Result<(CallerStateV1, BarInputStreamV1), RuntimeFailureV1> {
        validation::pristine_root(self, root)?;
        validation::packet(self, root, &checkpoint.packet, owner_schema, caller_schema)?;
        let BarStreamCheckpointV1 {
            packet,
            packet_sha256,
        } = checkpoint;
        let Packet {
            market,
            data,
            mut stream,
            ..
        } = packet;
        // The legacy committed-state helper restores records into an archive
        // whose window is already equal. A bar owner may have admitted a longer
        // window than its pristine root; stage and publish that bound as well.
        let staged_audit_end = self
            .order_ambiguity
            .as_ref()
            .map(|archive| archive.prepare_stream_end(self.n_bars(), data.range.1 - data.range.0))
            .transpose()
            .map_err(invalid)?;
        let owner = fresh_owner(Some(stream.owner)).map_err(invalid)?;
        let range = data.range;
        let committed = SessionCheckpointV1 {
            market: Arc::clone(&market),
            data,
        };
        // The shared helper first stages the parent catalogue, then restores
        // committed fields without dispatching or looking up market prices.
        let caller = self.apply_committed_session_v1(&committed)?;
        self.market = market;
        self.market_start = range.0;
        self.market_end = range.1;
        if let Some(end) = staged_audit_end {
            self.order_ambiguity.as_mut().unwrap().apply_stream_end(end);
        }
        stream.owner = owner;
        stream.inherited_work = Some(stream.cumulative_work);
        stream.physical_suffix_work = BarStreamWorkV1::default();
        stream.parent_packet_sha256 = Some(packet_sha256);
        self.bar_input_owner = Some(owner);
        let calendar = self.chronology.as_ref().unwrap().stream_profile_arc();
        let capacity = self
            .owned_execution
            .as_ref()
            .and_then(|v| v.stream_capacity_arc());
        Ok((
            caller,
            BarInputStreamV1 {
                state: stream,
                market: Arc::clone(&self.market),
                calendar,
                capacity,
            },
        ))
    }
}
