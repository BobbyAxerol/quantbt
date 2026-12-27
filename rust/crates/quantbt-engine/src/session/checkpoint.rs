//! Opaque in-process continuation of the existing bar checkpoint protocol.
//!
//! Durable financial state uses an explicit versioned envelope. A Python
//! object or driver-owned reducer still needs its own declared caller codec.

use super::transaction::MutableBarCheckpoint;
use super::{FullMarketData, FullSession, RuntimeErrorCodeV1, RuntimeFailureV1};
use crate::checkpoint_codec as codec;
use crate::orders::parent_outcomes::ParentOutcomeSnapshotV1;
use crate::{ExecutionModelPlanV1, MetricContractV2};
use std::sync::Arc;
mod bar_stream;
mod durable;
mod equity_body;
pub use bar_stream::{
    BarStreamCheckpointV1, BarStreamInspectionV1, DURABLE_BAR_STREAM_SCHEMA_V1,
    inspect_bar_input_stream_checkpoint_v1,
};
pub use durable::{
    DURABLE_SESSION_SCHEMA_V1, DURABLE_SESSION_SCHEMA_V2, DURABLE_SESSION_SCHEMA_V3,
};

#[cfg(test)]
#[path = "checkpoint_tests.rs"]
mod tests;

/// Explicit state supplied by a driver with its own certified codec. The
/// schema is part of compatibility; bytes are never unpickled by the engine.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CallerStateV1 {
    schema: String,
    bytes: Arc<[u8]>,
}

impl CallerStateV1 {
    pub fn new(schema: String, bytes: Vec<u8>) -> Result<Self, String> {
        if schema.is_empty() || schema.len() > 128 || !schema.is_ascii() || bytes.len() > 1_048_576
        {
            return Err(
                "caller state requires a bounded explicit codec schema and payload".to_owned(),
            );
        }
        Ok(Self {
            schema,
            bytes: bytes.into(),
        })
    }
    #[must_use]
    pub fn schema(&self) -> &str {
        &self.schema
    }
    #[must_use]
    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }
}

/// Shared cold-path codec for a typed driver's explicitly owned continuation.
pub fn encode_checkpoint_caller_v1<T: serde::Serialize>(
    schema: String,
    value: &T,
) -> Result<CallerStateV1, String> {
    let bytes = codec::encode(value).map_err(|e| e.to_string())?;
    CallerStateV1::new(schema, bytes)
}
pub fn decode_checkpoint_caller_v1<T: serde::de::DeserializeOwned>(
    state: &CallerStateV1,
) -> Result<T, String> {
    codec::decode(state.bytes()).map_err(|e| e.to_string())
}

impl SessionCheckpointV1 {
    #[must_use]
    pub fn caller_state(&self) -> &CallerStateV1 {
        &self.data.caller
    }
}

/// Fields deliberately private: no caller can replace the account, market,
/// economics or watermark while keeping the snapshot's certification label.
pub struct SessionCheckpointV1 {
    market: Arc<FullMarketData>,
    data: CommittedSessionStateV1,
}

#[derive(serde::Serialize, serde::Deserialize)]
struct CommittedSessionStateV1 {
    range: (usize, usize),
    contract_sizes: Box<[f64]>,
    leverages: Box<[f64]>,
    fee_rates: Box<[f64]>,
    account: (f64, f64, f64, bool, i64),
    execution: ExecutionModelPlanV1,
    metric: MetricContractV2,
    output_mask: u8,
    clock_config: Option<super::causal_clock::ClockConfigV1>,
    chronology_identity: Option<super::chronology::ChronologyIdentityV1>,
    state: MutableBarCheckpoint,
    // A full history copy belongs only to this explicit committed checkpoint.
    parent_outcomes: ParentOutcomeSnapshotV1,
    order_ambiguity: Option<(
        (usize, usize, usize),
        Vec<super::order_ambiguity::OrderAmbiguityRecordV1>,
    )>,
    executed_outcomes: Option<super::executed_outcomes::EventOutcomeJournalV1>,
    owned_execution: Option<super::owned_execution::NativeOwnedExecutionV1>,
    committed_bar: Option<usize>,
    caller: CallerStateV1,
}

impl FullSession {
    pub fn checkpoint_session(
        &self,
        caller: CallerStateV1,
    ) -> Result<SessionCheckpointV1, RuntimeFailureV1> {
        if self.bar_input_owner.is_some() {
            return Err(RuntimeFailureV1 {
                code: RuntimeErrorCodeV1::UnsupportedCheckpoint,
                message: "use the owned bar input stream checkpoint envelope".to_owned(),
                committed_bar: self.last_bar,
            });
        }
        self.capture_committed_session_v1(caller)
    }

    fn capture_committed_session_v1(
        &self,
        caller: CallerStateV1,
    ) -> Result<SessionCheckpointV1, RuntimeFailureV1> {
        let status = self.runtime_status();
        if !status.ready
            || status.tentative_bar.is_some()
            || status.uncertain_bar.is_some()
            || status.committed_bar != self.last_bar
            || self.bar_transaction.is_some()
            || self.terminal_capture.is_some()
        {
            return Err(RuntimeFailureV1 { code: RuntimeErrorCodeV1::UnsupportedCheckpoint,
                message: "checkpoint requires a ready committed session without an active sink/transaction".to_owned(),
                committed_bar: status.committed_bar });
        }
        let parent_outcomes =
            self.parent_outcomes
                .snapshot()
                .map_err(|message| RuntimeFailureV1 {
                    code: RuntimeErrorCodeV1::UnsupportedCheckpoint,
                    message,
                    committed_bar: status.committed_bar,
                })?;
        Ok(SessionCheckpointV1 {
            market: Arc::clone(&self.market),
            data: CommittedSessionStateV1 {
                range: self.market_range(),
                contract_sizes: self.contract_sizes.clone(),
                leverages: self.leverages.clone(),
                fee_rates: self.fee_rates.clone(),
                account: (
                    self.initial_capital,
                    self.maintenance_ratio,
                    self.slippage,
                    self.use_funding,
                    self.event_contract_code,
                ),
                execution: self.execution_model,
                metric: self.metric_contract,
                output_mask: self.output_mask,
                clock_config: self.causal_clock.as_ref().map(|clock| clock.config()),
                chronology_identity: self.chronology.as_ref().map(|state| state.identity()),
                state: MutableBarCheckpoint::capture(self),
                parent_outcomes,
                executed_outcomes: self.executed_outcomes.clone(),
                owned_execution: self.owned_execution.clone(),
                order_ambiguity: self
                    .order_ambiguity
                    .as_ref()
                    .map(|archive| (archive.config(), archive.checkpoint())),
                committed_bar: status.committed_bar,
                caller,
            },
        })
    }

    /// Restore only into a pristine compatible scenario. Continuing the same
    /// live account twice is not a resume; no existing financial work is erased.
    pub fn restore_session(
        &mut self,
        checkpoint: &SessionCheckpointV1,
        caller_schema: &str,
    ) -> Result<CallerStateV1, RuntimeFailureV1> {
        if self.bar_input_owner.is_some() {
            return Err(RuntimeFailureV1 {
                code: RuntimeErrorCodeV1::CheckpointMismatch,
                message: "use the owned bar input stream restore envelope".to_owned(),
                committed_bar: self.last_bar,
            });
        }
        let status = self.runtime_status();
        let compatible = Arc::ptr_eq(&self.market, &checkpoint.market)
            && self.market_range() == checkpoint.data.range
            && self.contract_sizes == checkpoint.data.contract_sizes
            && self.leverages == checkpoint.data.leverages
            && self.fee_rates == checkpoint.data.fee_rates
            && (
                self.initial_capital,
                self.maintenance_ratio,
                self.slippage,
                self.use_funding,
                self.event_contract_code,
            ) == checkpoint.data.account
            && self.execution_model == checkpoint.data.execution
            && self.metric_contract == checkpoint.data.metric
            && self.output_mask == checkpoint.data.output_mask
            && self
                .executed_outcomes
                .as_ref()
                .map(|journal| journal.capture_limit())
                == checkpoint
                    .data
                    .executed_outcomes
                    .as_ref()
                    .map(|journal| journal.capture_limit())
            && match (&self.owned_execution, &checkpoint.data.owned_execution) {
                (None, None) => true,
                (Some(target), Some(source)) => target.checkpoint_configuration_matches(source),
                _ => false,
            }
            && self
                .order_ambiguity
                .as_ref()
                .map(|archive| archive.config())
                == checkpoint
                    .data
                    .order_ambiguity
                    .as_ref()
                    .map(|(config, _)| *config)
            && caller_schema == checkpoint.data.caller.schema();
        let compatible = compatible
            && self.chronology.as_ref().map(|state| state.identity())
                == checkpoint.data.chronology_identity
            && self.causal_clock.as_ref().map(|clock| clock.config())
                == checkpoint.data.clock_config
            && self
                .causal_clock
                .as_ref()
                .is_none_or(|clock| clock.frontier().is_none() && clock.pending_len() == 0);
        if !compatible
            || !status.ready
            || self.interactive_work.is_some()
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.terminal_capture.is_some()
            || self.orders_len() != 0
            || (self.order_ambiguity.is_some() && self.next_order_sequence != 0)
            || self
                .order_ambiguity
                .as_ref()
                .is_some_and(|archive| !archive.is_empty())
            || self.parent_outcome_record_count() != 0
            || self.parent_outcome_alias_count() != 0
            || self.equity != self.initial_capital
            || self.positions.iter().any(|position| *position != 0.0)
        {
            return Err(RuntimeFailureV1 { code: RuntimeErrorCodeV1::CheckpointMismatch,
                message: "checkpoint requires the same immutable market, economics, caller codec and a pristine target".to_owned(),
                committed_bar: status.committed_bar });
        }
        self.apply_committed_session_v1(checkpoint)
    }

    fn apply_committed_session_v1(
        &mut self,
        checkpoint: &SessionCheckpointV1,
    ) -> Result<CallerStateV1, RuntimeFailureV1> {
        let status = self.runtime_status();
        let target_reset_count = self.session_reset_count;
        let target_deadline = self.runtime.deadline();
        self.parent_outcomes
            .restore_snapshot(&checkpoint.data.parent_outcomes)
            .map_err(|message| RuntimeFailureV1 {
                code: RuntimeErrorCodeV1::CheckpointMismatch,
                message,
                committed_bar: status.committed_bar,
            })?;
        // Full committed history and account state are separate from bar undo.
        self.executed_outcomes
            .clone_from(&checkpoint.data.executed_outcomes);
        self.owned_execution
            .clone_from(&checkpoint.data.owned_execution);
        checkpoint.data.state.restore_committed(self);
        if let (Some(archive), Some((_, records))) =
            (&mut self.order_ambiguity, &checkpoint.data.order_ambiguity)
        {
            archive.restore(records);
        }
        self.session_reset_count = target_reset_count;
        self.runtime
            .restore_watermark(checkpoint.data.committed_bar);
        self.set_deadline(target_deadline);
        Ok(checkpoint.data.caller.clone())
    }
}
