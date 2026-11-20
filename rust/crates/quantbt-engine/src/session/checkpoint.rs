//! Opaque in-process continuation of the existing bar checkpoint protocol.
//!
//! This is not a portable/durable whole-run serializer. In particular, a
//! Python object or a driver-owned online reducer is never implicitly copied.

use super::transaction::MutableBarCheckpoint;
use super::{FullMarketData, FullSession, RuntimeErrorCodeV1, RuntimeFailureV1};
use crate::orders::parent_outcomes::ParentOutcomeSnapshotV1;
use crate::{ExecutionModelPlanV1, MetricContractV2};
use std::sync::Arc;

/// Explicit state supplied by a driver with its own certified codec. The
/// schema is part of compatibility; bytes are never unpickled by the engine.
#[derive(Clone, Debug, Eq, PartialEq)]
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

/// Fields deliberately private: no caller can replace the account, market,
/// economics or watermark while keeping the snapshot's certification label.
pub struct SessionCheckpointV1 {
    market: Arc<FullMarketData>,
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
    order_ambiguity: Option<((usize, usize, usize), Vec<super::order_ambiguity::OrderAmbiguityRecordV1>)>,
    committed_bar: Option<usize>,
    caller: CallerStateV1,
}

impl FullSession {
    pub fn checkpoint_session(
        &self,
        caller: CallerStateV1,
    ) -> Result<SessionCheckpointV1, RuntimeFailureV1> {
        let status = self.runtime_status();
        if !status.ready
            || status.tentative_bar.is_some()
            || (self.order_ambiguity.is_some()
                && (status.uncertain_bar.is_some() || status.committed_bar != self.last_bar))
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
            order_ambiguity: self
                .order_ambiguity
                .as_ref()
                .map(|archive| (archive.config(), archive.checkpoint())),
            committed_bar: status.committed_bar,
            caller,
        })
    }

    /// Restore only into a pristine compatible scenario. Continuing the same
    /// live account twice is not a resume; no existing financial work is erased.
    pub fn restore_session(
        &mut self,
        checkpoint: &SessionCheckpointV1,
        caller_schema: &str,
    ) -> Result<CallerStateV1, RuntimeFailureV1> {
        let status = self.runtime_status();
        let compatible = Arc::ptr_eq(&self.market, &checkpoint.market)
            && self.market_range() == checkpoint.range
            && self.contract_sizes == checkpoint.contract_sizes
            && self.leverages == checkpoint.leverages
            && self.fee_rates == checkpoint.fee_rates
            && (
                self.initial_capital,
                self.maintenance_ratio,
                self.slippage,
                self.use_funding,
                self.event_contract_code,
            ) == checkpoint.account
            && self.execution_model == checkpoint.execution
            && self.metric_contract == checkpoint.metric
            && self.output_mask == checkpoint.output_mask
            && self.order_ambiguity.as_ref().map(|archive| archive.config())
                == checkpoint.order_ambiguity.as_ref().map(|(config, _)| *config)
            && caller_schema == checkpoint.caller.schema();
        let compatible = compatible
            && self.chronology.as_ref().map(|state| state.identity())
                == checkpoint.chronology_identity
            && self.causal_clock.as_ref().map(|clock| clock.config()) == checkpoint.clock_config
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
            || self.order_ambiguity.as_ref().is_some_and(|archive| !archive.is_empty())
            || self.parent_outcome_record_count() != 0
            || self.parent_outcome_alias_count() != 0
            || self.equity != self.initial_capital
            || self.positions.iter().any(|position| *position != 0.0)
        {
            return Err(RuntimeFailureV1 { code: RuntimeErrorCodeV1::CheckpointMismatch,
                message: "checkpoint requires the same immutable market, economics, caller codec and a pristine target".to_owned(),
                committed_bar: status.committed_bar });
        }
        let target_reset_count = self.session_reset_count;
        let target_deadline = self.runtime.deadline();
        self.parent_outcomes
            .restore_snapshot(&checkpoint.parent_outcomes)
            .map_err(|message| RuntimeFailureV1 {
                code: RuntimeErrorCodeV1::CheckpointMismatch,
                message,
                committed_bar: status.committed_bar,
            })?;
        checkpoint.state.restore(self);
        if let (Some(archive), Some((_, records))) =
            (&mut self.order_ambiguity, &checkpoint.order_ambiguity)
        {
            archive.restore(records);
        }
        self.session_reset_count = target_reset_count;
        self.runtime.restore_watermark(checkpoint.committed_bar);
        self.set_deadline(target_deadline);
        Ok(checkpoint.caller.clone())
    }
}

impl SessionCheckpointV1 {
    pub fn durable_bytes(&self) -> Result<Vec<u8>, RuntimeFailureV1> {
        Err(RuntimeFailureV1 { code: RuntimeErrorCodeV1::UnsupportedCheckpoint,
            message: "durable whole-run serialization is not certified; in-process session checkpoint only".to_owned(),
            committed_bar: self.committed_bar })
    }
}
