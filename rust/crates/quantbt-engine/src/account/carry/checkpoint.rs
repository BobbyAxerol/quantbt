//! Explicit continuation of the existing account, order owner and causal clock.
//! Arming is opt-in and occurs after configuration, before financial dispatch.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec as codec, session::CallerStateV1};
use serde::{Deserialize, Serialize};

pub const FINANCIAL_CHECKPOINT_SCHEMA_V1: &str = "quantbt.financial_owner_checkpoint.v1";
const MAGIC: &[u8; 8] = b"QBTFC001";
/// The same packet followed by nonzero released protection rights.
const RELEASED_MAGIC: &[u8; 8] = b"QBTFR001";
const HEADER: usize = 48;
fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("financial checkpoint identity, state or integrity")
}

/// Cumulative facts imported at this process boundary, not newly executed work.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct FinancialContinuationWorkV1 {
    pub packet_sha256: [u8; 32],
    pub operations: usize,
    pub nonzero_fills: Option<u64>,
    pub commands: SubmittedCommandWorkV1,
    pub controller: Option<BarControllerWorkSnapshotV1>,
}

#[derive(Serialize)]
struct Seed<'a> {
    plan: &'a SharedFinancialPlanV1,
    opening: &'a FinancialStateV1,
    retention: FinancialRetentionV1,
    mode: FinancialAdmissionV1,
    frame: &'a FinancialValuationFrameV1,
    clock: &'a crate::session::causal_clock::CausalClock,
    financial: &'a std::collections::BTreeMap<u64, FinancialOperationV1>,
    economic: &'a std::collections::BTreeMap<u64, CarryEventV1>,
    duplicate_inputs: usize,
    callbacks: bool,
    observations: Option<Vec<u8>>,
}

#[derive(Serialize)]
struct BorrowedPacket<'a> {
    session: &'a CarrySessionV1,
    caller: &'a CallerStateV1,
}
#[derive(Deserialize)]
struct Packet {
    session: CarrySessionV1,
    caller: CallerStateV1,
}

/// Detached validated state; its live preview authority is minted on install.
pub struct FinancialSessionCheckpointV1 {
    session: CarrySessionV1,
    caller: CallerStateV1,
    packet_sha256: [u8; 32],
}
impl FinancialSessionCheckpointV1 {
    pub fn caller_state(&self) -> &CallerStateV1 {
        &self.caller
    }
    pub fn frontier(&self) -> Option<i64> {
        self.session.frontier
    }
}

impl CarrySessionV1 {
    pub(super) fn pristine_checkpoint_target(&self) -> bool {
        !self.poisoned
            && !self.account.poisoned()
            && self.frontier.is_none()
            && self.failed_event.is_none()
            && self.uncertain_event.is_none()
            && self.clock.dispatched_count() == 0
            && self.account.operation_count() == 0
            && self.order_execution.is_none()
            && self.bar_controller.is_none()
            && self.inherited_work.is_none()
    }

    pub(super) fn initial_checkpoint_identity(&self) -> FinancialResult<[u8; 32]> {
        if !self.pristine_checkpoint_target() {
            return Err(invalid());
        }
        let observations = self
            .observations
            .as_ref()
            .map(FinancialObservationHistoryV1::checkpoint_configuration)
            .transpose()?;
        let mut bytes = codec::encode(&Seed {
            plan: &self.account.plan,
            opening: &self.account.opening,
            retention: self.retention,
            mode: self.mode,
            frame: &self.frame,
            clock: &self.clock,
            financial: &self.financial,
            economic: &self.economic,
            duplicate_inputs: self.report.duplicates,
            callbacks: self.order_callbacks,
            observations,
        })
        .map_err(|_| invalid())?;
        if !self.fx_validity.is_empty() {
            let provenance = codec::encode(&("imported_fx_source_v1", &self.fx_validity))
                .map_err(|_| invalid())?;
            bytes.extend_from_slice(&provenance);
        }
        if !self.state.products.claims.is_empty() {
            let provenance = codec::encode(&("imported_product_claims_v1", &self.state.products))
                .map_err(|_| invalid())?;
            bytes.extend_from_slice(&provenance);
        }
        Ok(codec::digest(&bytes))
    }

    /// Configure observation/callback policy first. Regular execution pays no
    /// serialization cost unless this explicit method is called.
    pub fn enable_durable_checkpoints_v1(&mut self) -> FinancialResult<()> {
        if self.hedge_checkpoint_root() {
            return Err(invalid());
        }
        let identity = self.initial_checkpoint_identity()?;
        self.durable_identity = Some(identity);
        Ok(())
    }

    pub fn durable_checkpoint_v1(&self, caller: CallerStateV1) -> FinancialResult<Vec<u8>> {
        if self.hedge_checkpoint_root() {
            return Err(invalid());
        }
        let identity = self.durable_identity.ok_or(FinancialErrorV1::InvalidInput(
            "arm financial durable checkpoint before dispatch",
        ))?;
        self.validate_durable_state()?;
        let released = self.released_protection_rows();
        let mut body = codec::encode(&BorrowedPacket {
            session: self,
            caller: &caller,
        })
        .map_err(|_| invalid())?;
        if !released.is_empty() {
            body.extend(codec::encode(&released).map_err(|_| invalid())?);
        }
        let mut packet = Vec::with_capacity(HEADER + body.len() + 32);
        packet.extend_from_slice(if released.is_empty() {
            MAGIC
        } else {
            RELEASED_MAGIC
        });
        packet.extend_from_slice(&(body.len() as u64).to_le_bytes());
        packet.extend_from_slice(&identity);
        packet.extend_from_slice(&body);
        let hash = codec::digest(&packet);
        packet.extend_from_slice(&hash);
        Ok(packet)
    }

    /// Parse/validate/fork entirely off-target, then publish once. Restoring a
    /// pending callback does not advance, submit, settle or deliver a report.
    pub fn decode_durable_checkpoint_v1(
        &self,
        bytes: &[u8],
        schema: &str,
    ) -> FinancialResult<FinancialSessionCheckpointV1> {
        if self.hedge_checkpoint_root() {
            return Err(invalid());
        }
        let expected = self.initial_checkpoint_identity()?;
        if bytes.len() < HEADER + 32
            || bytes.len() > codec::MAX_BYTES + HEADER + 32
            || (&bytes[..8] != MAGIC && &bytes[..8] != RELEASED_MAGIC)
            || bytes[16..48] != expected
            || u64::from_le_bytes(bytes[8..16].try_into().unwrap())
                != (bytes.len() - HEADER - 32) as u64
            || codec::digest(&bytes[..bytes.len() - 32]).as_slice() != &bytes[bytes.len() - 32..]
        {
            return Err(invalid());
        }
        let body = &bytes[HEADER..bytes.len() - 32];
        let mut packet: Packet;
        if &bytes[..8] == RELEASED_MAGIC {
            let released;
            (packet, released) = codec::decode(body).map_err(|_| invalid())?;
            packet.session.restore_released_protection(released)?;
        } else {
            packet = codec::decode(body).map_err(|_| invalid())?;
        }
        let caller = CallerStateV1::new(
            packet.caller.schema().to_owned(),
            packet.caller.bytes().to_vec(),
        )
        .map_err(|_| invalid())?;
        if caller.schema() != schema
            || packet.session.durable_identity != Some(expected)
            || packet.session.hedge_checkpoint_root()
            || packet.session.account.has_hedge_positions()
            || codec::encode(&self.account.plan).map_err(|_| invalid())?
                != codec::encode(&packet.session.account.plan).map_err(|_| invalid())?
            || self.account.opening != packet.session.account.opening
            || self.retention != packet.session.retention
            || self.mode != packet.session.mode
            || self.order_callbacks != packet.session.order_callbacks
            || self.clock.config() != packet.session.clock.config()
            || self.financial != packet.session.financial
            || self
                .economic
                .iter()
                .any(|(id, event)| packet.session.economic.get(id) != Some(event))
            || self
                .observations
                .as_ref()
                .map(FinancialObservationHistoryV1::checkpoint_configuration)
                .transpose()?
                != packet
                    .session
                    .observations
                    .as_ref()
                    .map(FinancialObservationHistoryV1::checkpoint_configuration)
                    .transpose()?
        {
            return Err(invalid());
        }
        packet.session.validate_durable_state()?;
        Ok(FinancialSessionCheckpointV1 {
            session: packet.session,
            caller,
            packet_sha256: codec::digest(bytes),
        })
    }

    pub fn restore_financial_checkpoint_v1(
        &mut self,
        packet: FinancialSessionCheckpointV1,
        schema: &str,
    ) -> FinancialResult<CallerStateV1> {
        if packet.caller.schema() != schema
            || Some(self.initial_checkpoint_identity()?) != packet.session.durable_identity
        {
            return Err(invalid());
        }
        let restored = packet
            .session
            .fork_durable_continuation_v1(packet.packet_sha256)?;
        *self = restored;
        Ok(packet.caller)
    }

    // Both checkpoint envelopes rotate the same existing financial, liquidity
    // and observation authority. Neither path applies retained operations.
    pub(super) fn fork_durable_continuation_v1(
        &self,
        packet_sha256: [u8; 32],
    ) -> FinancialResult<Self> {
        let work = self.actual_work_snapshot();
        let lineage = FinancialContinuationWorkV1 {
            packet_sha256,
            operations: self.account.operation_count(),
            nonzero_fills: work.original_nonzero_fills,
            commands: work.commands,
            controller: self.bar_controller_actual_work_snapshot(),
        };
        // The existing in-process fork owns all authority rotation. No money
        // history is applied again and no cursor is reconstructed by replay.
        let mut restored = self.checkpoint()?;
        restored.restore_bar_publication()?;
        if let Some(order) = &mut restored.order_execution {
            order.rotate_durable_liquidity_authority()?;
            if let (Some(exchange), Some(client)) =
                (&order.liquidity, &mut order.received_liquidity)
            {
                use crate::orders::execution_v1::OrderActionV1;
                if !exchange.spec().fidelity.is_bar_model() {
                    // Count pending as well as delivered envelopes. A legacy
                    // retry may already be scheduled to beat the first receipt.
                    let published = restored
                        .economic
                        .values()
                        .filter(|event| {
                            matches!(
                                event.action,
                                CarryActionV1::Order(OrderActionV1::LiquidityFeedback { .. })
                            )
                        })
                        .count();
                    if published as u64 != exchange.counters().events {
                        return Err(FinancialErrorV1::InvalidInput(
                            "depth publication count in checkpoint; replay before retransmission",
                        ));
                    }
                }
                client.rebind_received_resets(restored.economic.values().filter_map(|event| {
                    let source = match &event.action {
                        CarryActionV1::Order(
                            OrderActionV1::LiquidityFeedback { source_event_id }
                            | OrderActionV1::BarLiquidityFeedback {
                                source_event_id, ..
                            }
                            | OrderActionV1::BarLiquidityFeedbackV2 {
                                source_event_id, ..
                            },
                        ) => *source_event_id,
                        _ => return None,
                    };
                    let (_, Some(delivery)) =
                        restored.clock.registered_dispatch_v1(event.event_id)?
                    else {
                        return None;
                    };
                    let (_, ordinal) = restored.clock.registered_dispatch_v1(source)?;
                    let CarryActionV1::Order(OrderActionV1::Liquidity(row)) =
                        &restored.economic.get(&source)?.action
                    else {
                        return None;
                    };
                    Some((delivery, ordinal?, event.available_at, row))
                }))?;
            }
            for book in [&mut order.liquidity, &mut order.received_liquidity]
                .into_iter()
                .flatten()
            {
                use crate::orders::execution_v1::OrderActionV1;
                book.rebind_level_clocks(restored.economic.values().filter_map(|source| {
                    match &source.action {
                        CarryActionV1::Order(OrderActionV1::Liquidity(row)) => {
                            Some((row, source.economic_at, source.available_at))
                        }
                        _ => None,
                    }
                }))?;
            }
        }
        if let Some(history) = &mut restored.observations {
            history.rebind_checkpoint_cache(restored.account.owner);
        }
        if let Some(handoff) = restored.imported_correction().cloned() {
            handoff.journal.carry_bases(&mut restored.account)?;
        }
        restored.inherited_work = Some(lineage);
        Ok(restored)
    }

    pub fn restore_durable_checkpoint_v1(
        &mut self,
        bytes: &[u8],
        schema: &str,
    ) -> FinancialResult<CallerStateV1> {
        let checkpoint = self.decode_durable_checkpoint_v1(bytes, schema)?;
        self.restore_financial_checkpoint_v1(checkpoint, schema)
    }

    pub fn pending_order_decision_v1(
        &self,
    ) -> FinancialResult<Option<crate::orders::execution_v1::OrderDecisionViewV1>> {
        if self
            .order_execution
            .as_ref()
            .is_some_and(|o| o.paused_for_callback)
        {
            self.order_decision_view().map(Some)
        } else {
            Ok(None)
        }
    }

    pub fn inherited_continuation_work_v1(&self) -> Option<&FinancialContinuationWorkV1> {
        self.inherited_work.as_ref()
    }

    /// Counts remain cumulative in ordinary reports. This separate view counts
    /// only the suffix physically executed after the most recent restore.
    pub fn suffix_actual_work_snapshot_v1(&self) -> FinancialWorkSnapshotV1 {
        let mut work = self.actual_work_snapshot();
        let Some(base) = &self.inherited_work else {
            return work;
        };
        fn delta(current: Option<u64>, base: Option<u64>) -> Option<u64> {
            current?.checked_sub(base?)
        }
        work.original_nonzero_fills = delta(work.original_nonzero_fills, base.nonzero_fills);
        macro_rules! subtract { ($($f:ident),*) => { $(work.commands.$f = delta(work.commands.$f, base.commands.$f);)* }; }
        subtract!(
            static_external,
            callback,
            algorithm,
            package,
            bar_controller,
            atomic_package
        );
        work
    }

    pub fn suffix_bar_controller_work_v1(&self) -> Option<BarControllerWorkSnapshotV1> {
        let mut work = self.bar_controller_actual_work_snapshot()?;
        if let Some(base) = self.inherited_work.as_ref().and_then(|b| b.controller) {
            fn delta(c: Option<u64>, b: Option<u64>) -> Option<u64> {
                c?.checked_sub(b?)
            }
            macro_rules! subtract {($($f:ident),*)=>{$(work.$f=delta(work.$f,base.$f);)*};}
            subtract!(
                open_dispatch_attempts,
                range_dispatch_attempts,
                opened_bar_phases,
                started_range_phases,
                completed_range_phases,
                duplicate_open_dispatches,
                duplicate_range_dispatches
            );
        }
        Some(work)
    }

    pub(super) fn validate_durable_state(&self) -> FinancialResult<()> {
        if self.poisoned || self.uncertain_event.is_some() || self.account.poisoned() {
            return Err(invalid());
        }
        self.clock.validate_checkpoint().map_err(|_| invalid())?;
        // Retained source events include any liquidity suffix admitted by the old owner.
        for event in self.economic.values() {
            super::inputs::validate_liquidity_clock(event)?;
        }
        self.account.validate_durable_checkpoint()?;
        self.validate_imported_product_receipt_checkpoint()?;
        if let Some(history) = &self.observations {
            history.validate_checkpoint_cells(&self.account.plan)?;
        }
        if let Some(order) = &self.order_execution {
            self.checkpoint_bar_publication()?;
            if !self.validate_bar_terminal_history() {
                return Err(invalid());
            }
            order.validate_durable_checkpoint(&self.account)?;
            self.validate_recorded_confirmations()?;
            self.validate_modeled_price_grid_checkpoint()?;
            self.validate_modeled_immediate_checkpoint()?;
            self.validate_depth_definition_checkpoint()?;
            self.validate_modeled_suffix_checkpoint()?;
            self.validate_modeled_quote_checkpoint()?;
            if order.paused_for_callback {
                self.order_decision_view()?;
            }
        } else if self.failed_event.is_some() {
            return Err(invalid());
        }
        Ok(())
    }
}
