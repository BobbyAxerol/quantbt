//! Atomic extension of the existing native financial owner, never a replay.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec as codec, session::causal_clock::*};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

const EXTERNAL_LIMIT: u64 = CARRY_OPERATION_BASE / 16;
const GENERATED_ORDER_START: u64 = EXTERNAL_LIMIT / 2;

fn invalid(message: &'static str) -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput(message)
}

/// New raw facts need an explicit source clock. The full-request Vec is not a
/// new execution order for facts already committed by a previous generation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FinancialInputClockV2 {
    pub operation_id: u64,
    pub source_id: u64,
    pub source_sequence: u64,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct FinancialInputStreamV2 {
    owner: u64,
    root_identity: [u8; 32],
    immutable_identity: [u8; 32],
    root_input_identity: [u8; 32],
    current_input_identity: [u8; 32],
    root_horizon: i64,
    horizon: i64,
    generation: u64,
    external_duplicates: usize,
    external_carry_ids: BTreeSet<u64>,
    last_receipt: Option<FinancialInputReceiptV2>,
}
impl FinancialInputStreamV2 {
    pub fn root_identity(&self) -> [u8; 32] {
        self.root_identity
    }
    pub fn immutable_identity(&self) -> [u8; 32] {
        self.immutable_identity
    }
    pub fn root_input_identity(&self) -> [u8; 32] {
        self.root_input_identity
    }
    pub fn current_input_identity(&self) -> [u8; 32] {
        self.current_input_identity
    }
    pub fn root_horizon(&self) -> i64 {
        self.root_horizon
    }
    pub fn horizon(&self) -> i64 {
        self.horizon
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub(super) fn external_carry_ids(&self) -> impl Iterator<Item = &u64> {
        self.external_carry_ids.iter()
    }

    pub(super) fn has_root(&self, root: &Self) -> bool {
        self.root_identity == root.root_identity
            && self.immutable_identity == root.immutable_identity
            && self.root_input_identity == root.root_input_identity
            && self.root_horizon == root.root_horizon
            && root.external_carry_ids.is_subset(&self.external_carry_ids)
    }

    pub(super) fn rebind_owner(&mut self, previous: u64, next: u64) -> FinancialResult<()> {
        if self.owner != previous {
            return Err(invalid("financial stream restore authority"));
        }
        self.owner = next;
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FinancialInputReceiptV2 {
    pub generation: u64,
    pub previous_horizon: i64,
    pub horizon: i64,
    pub sealed_through: Option<i64>,
    pub financial_events: usize,
    pub carry_events: usize,
    pub duplicate_inputs: usize,
    pub input_identity: [u8; 32],
}

#[cfg(test)]
#[path = "stream_tests.rs"]
pub(super) mod tests;

fn immutable_identity(
    plan: &SharedFinancialPlanV1,
    opening: &FinancialStateV1,
    policy: (FinancialAdmissionV1, FinancialRetentionV1),
    frame: &FinancialValuationFrameV1,
    clock: &CausalClock,
    callbacks: bool,
    observations: Option<Vec<u8>>,
) -> FinancialResult<[u8; 32]> {
    let (mode, retention) = policy;
    let mut initial = frame.clone();
    // The observation horizon may extend. Initial price/FX/unit/profile facts
    // do not change; later observations must be actual causal input events.
    initial.as_of = 0;
    codec::encode(&(
        plan,
        opening,
        mode,
        retention,
        initial,
        clock.config(),
        callbacks,
        observations,
    ))
    .map(|bytes| codec::digest(&bytes))
    .map_err(|_| invalid("financial stream immutable configuration"))
}

fn input_identity(
    financial: &BTreeMap<u64, FinancialOperationV1>,
    economic: &BTreeMap<u64, CarryEventV1>,
    clock: &CausalClock,
    external_ids: &BTreeSet<u64>,
) -> FinancialResult<[u8; 32]> {
    let mut external = BTreeMap::new();
    for id in external_ids {
        let event = economic
            .get(id)
            .ok_or_else(|| invalid("financial stream lost external input"))?;
        external.insert(id, event);
    }
    let mut clocks = BTreeMap::new();
    for id in financial.keys().chain(external.keys().copied()) {
        let event = clock
            .registered_event_v2(EventIdV1(*id))
            .ok_or_else(|| invalid("financial stream external clock identity"))?;
        clocks.insert(*id, event);
    }
    codec::encode(&(financial, external, clocks))
        .map(|bytes| codec::digest(&bytes))
        .map_err(|_| invalid("financial stream input identity capacity"))
}

impl CarrySessionV1 {
    /// A chunk boundary seals only its declared cutoff. It does not finalize
    /// observations, settle a product, cancel orders or synthesize a report.
    pub fn advance_financial_input_stream_v2(
        &mut self,
        stream: &FinancialInputStreamV2,
        cutoff: i64,
    ) -> FinancialResult<Option<crate::orders::execution_v1::OrderDecisionViewV1>> {
        self.advance_financial_input_stream_with_feedback_v2(
            stream,
            cutoff,
            super::OrderFeedbackDeliveryV1::Legacy,
        )
    }

    pub fn advance_financial_input_stream_with_feedback_v2(
        &mut self,
        stream: &FinancialInputStreamV2,
        cutoff: i64,
        delivery: super::OrderFeedbackDeliveryV1,
    ) -> FinancialResult<Option<crate::orders::execution_v1::OrderDecisionViewV1>> {
        self.validate_financial_input_stream_v2(stream)?;
        if cutoff > stream.horizon {
            return Err(invalid("financial stream advance exceeds admitted horizon"));
        }
        if self.order_callbacks {
            self.advance_to_order_decision_with_feedback(cutoff, delivery)
        } else {
            self.advance_through(cutoff)?;
            Ok(None)
        }
    }

    pub fn begin_financial_input_stream_v2(&mut self) -> FinancialResult<FinancialInputStreamV2> {
        if !self.pristine_checkpoint_target() || self.durable_identity.is_some() {
            return Err(invalid("financial stream must begin before dispatch"));
        }
        if self.work_order_contract
            && self
                .financial
                .keys()
                .chain(self.economic.keys())
                .any(|id| *id >= GENERATED_ORDER_START)
        {
            return Err(invalid(
                "financial stream external ID overlaps generated order namespace",
            ));
        }
        let root_identity = self.initial_checkpoint_identity()?;
        let observations = self
            .observations
            .as_ref()
            .map(FinancialObservationHistoryV1::checkpoint_configuration)
            .transpose()?;
        let immutable_identity = immutable_identity(
            &self.account.plan,
            &self.account.opening,
            (self.mode, self.retention),
            &self.frame,
            &self.clock,
            self.order_callbacks,
            observations,
        )?;
        let external_carry_ids = self.economic.keys().copied().collect();
        let identity = input_identity(
            &self.financial,
            &self.economic,
            &self.clock,
            &external_carry_ids,
        )?;
        self.durable_identity = Some(root_identity);
        Ok(FinancialInputStreamV2 {
            owner: self.account.owner,
            root_identity,
            immutable_identity,
            root_input_identity: identity,
            current_input_identity: identity,
            root_horizon: self.frame.as_of,
            horizon: self.frame.as_of,
            generation: 0,
            external_duplicates: self.report.duplicates,
            external_carry_ids,
            last_receipt: None,
        })
    }

    pub fn validate_financial_input_stream_v2(
        &self,
        stream: &FinancialInputStreamV2,
    ) -> FinancialResult<()> {
        // Live admission validates its paired owner. Durable byte decoding has
        // its separate structural validator; it must not create a validation
        // account or capture financial audit rows on every ordinary append.
        if self.poisoned
            || self.account.poisoned()
            || self
                .failed_event
                .is_some_and(|id| self.bar_terminal_publication(id).is_none())
            || self.uncertain_event.is_some()
            || stream.owner != self.account.owner
            || self.durable_identity != Some(stream.root_identity)
            || stream.horizon < stream.root_horizon
            || self.frontier.is_some_and(|at| at > stream.horizon)
            || self
                .clock
                .input_watermark_v2()
                .is_some_and(|at| at.0 > stream.horizon)
            || stream.external_duplicates > self.report.duplicates
            || self.work_order_contract
                && self
                    .financial
                    .keys()
                    .chain(stream.external_carry_ids.iter())
                    .any(|id| *id >= GENERATED_ORDER_START)
            || input_identity(
                &self.financial,
                &self.economic,
                &self.clock,
                &stream.external_carry_ids,
            )? != stream.current_input_identity
        {
            return Err(invalid("financial stream owner/input lineage mismatch"));
        }
        match (&stream.last_receipt, stream.generation) {
            (None, 0)
                if stream.current_input_identity == stream.root_input_identity
                    && stream.horizon == stream.root_horizon => {}
            (Some(receipt), generation)
                if generation > 0
                    && receipt.generation == generation
                    && receipt.horizon == stream.horizon
                    && receipt.previous_horizon >= stream.root_horizon
                    && receipt.previous_horizon <= receipt.horizon
                    && receipt.input_identity == stream.current_input_identity
                    && receipt.sealed_through <= self.clock.input_watermark_v2().map(|at| at.0) => {
            }
            _ => return Err(invalid("financial stream admission receipt lineage")),
        }
        Ok(())
    }

    pub fn append_financial_inputs_v2(
        &mut self,
        stream: &mut FinancialInputStreamV2,
        request: FinancialReplayRequestV1,
        bundle: CarryBundleV1,
        financial_clocks: &[FinancialInputClockV2],
        expected_generation: u64,
    ) -> FinancialResult<FinancialInputReceiptV2> {
        self.append_financial_inputs_with_product_boundary_v2(
            stream,
            request,
            bundle,
            financial_clocks,
            expected_generation,
            None,
        )
    }

    pub fn append_financial_inputs_with_product_boundary_v2(
        &mut self,
        stream: &mut FinancialInputStreamV2,
        request: FinancialReplayRequestV1,
        bundle: CarryBundleV1,
        financial_clocks: &[FinancialInputClockV2],
        expected_generation: u64,
        product_boundary: Option<&super::ImportedProductBoundaryV1>,
    ) -> FinancialResult<FinancialInputReceiptV2> {
        self.validate_financial_input_stream_v2(stream)?;
        if expected_generation != stream.generation
            && expected_generation.checked_add(1) != Some(stream.generation)
        {
            return Err(invalid("financial stream stale admission generation"));
        }
        let prepared = super::inputs::prepare_carry_inputs_v1(request, bundle)?;
        if super::stream_checkpoint::hedge_root(&prepared.economic) != self.hedge_checkpoint_root()
        {
            return Err(invalid("financial stream cannot change hedge mode"));
        }
        let observations = self
            .observations
            .as_ref()
            .map(FinancialObservationHistoryV1::checkpoint_configuration)
            .transpose()?;
        if immutable_identity(&prepared.request.plan, &prepared.request.opening,
            (prepared.request.admission, prepared.request.retention), &prepared.request.valuation,
            &prepared.clock, self.order_callbacks, observations)? != stream.immutable_identity
            || prepared.request.valuation.as_of < stream.horizon
            || prepared.work_order_contract != self.work_order_contract
            || prepared.work_bar_controller_contract != self.work_bar_controller_contract
            // A sealed predecessor may activate authority even when the new
            // tape has no invalidation. Older local inputs are retained below.
            || prepared.fx_invalidation_enabled && !self.fx_invalidation_enabled
        {
            return Err(invalid(
                "financial stream changed immutable execution configuration",
            ));
        }
        for (id, old) in &self.financial {
            if prepared.financial.get(id) != Some(old) {
                return Err(invalid(
                    "financial stream removed or changed a prior financial fact",
                ));
            }
        }
        for id in &stream.external_carry_ids {
            if prepared.economic.get(id) != self.economic.get(id) {
                return Err(invalid(
                    "financial stream removed or changed a prior external event",
                ));
            }
        }
        if prepared
            .financial
            .keys()
            .any(|id| self.economic.contains_key(id))
            || prepared.economic.keys().any(|id| {
                self.financial.contains_key(id)
                    || self.economic.contains_key(id) && !stream.external_carry_ids.contains(id)
            })
            || self.work_order_contract
                && prepared
                    .financial
                    .keys()
                    .chain(prepared.economic.keys())
                    .any(|id| *id >= GENERATED_ORDER_START)
        {
            return Err(invalid(
                "financial stream external/generated identity collision",
            ));
        }
        let external_carry_ids = prepared.economic.keys().copied().collect();
        let supplied: BTreeMap<_, _> = financial_clocks
            .iter()
            .map(|c| (c.operation_id, c))
            .collect();
        if supplied.len() != financial_clocks.len()
            || supplied
                .keys()
                .any(|id| !prepared.financial.contains_key(id))
        {
            return Err(invalid(
                "financial stream ambiguous raw-financial source clocks",
            ));
        }
        let mut novel = Vec::new();
        for mut event in prepared.events {
            if let Some(old) = self.clock.registered_event_v2(event.id) {
                // An old raw fact keeps its actual original source clock, not
                // the index it happens to have in the later request Vec.
                if self.financial.contains_key(&event.id.0) {
                    if supplied.get(&event.id.0).is_some_and(|c| {
                        c.source_id != old.source.0 || c.source_sequence != old.source_sequence
                    }) {
                        return Err(invalid(
                            "financial stream changed a prior financial source clock",
                        ));
                    }
                    event.source = old.source;
                    event.source_sequence = old.source_sequence;
                }
                if &event != old {
                    return Err(invalid("financial stream changed a prior external clock"));
                }
            } else {
                if prepared.financial.contains_key(&event.id.0) {
                    let source = supplied.get(&event.id.0).ok_or_else(|| {
                        invalid("new financial fact requires an explicit source clock")
                    })?;
                    event.source = SourceIdV1(source.source_id);
                    event.source_sequence = source.source_sequence;
                }
                novel.push(event);
            }
        }
        let newly_managed: BTreeSet<_> = prepared
            .product_managed
            .difference(&self.state.products.managed)
            .copied()
            .collect();
        for instrument in &newly_managed {
            if self
                .account
                .opening
                .positions
                .iter()
                .any(|((_, i), p)| i == instrument && (p.lots != 0 || p.realized_native_count != 0))
                || self.account.history.iter().any(|op| {
                    matches!(&op.kind,
                    FinancialOperationKindV1::PositionFill { instrument: i, .. } if i == instrument)
                })
            {
                return Err(invalid(
                    "financial stream cannot reclassify previously held/traded product ownership",
                ));
            }
        }
        let duplicate_delta = prepared
            .duplicates
            .checked_sub(stream.external_duplicates)
            .ok_or_else(|| invalid("financial stream lost declared duplicate-input history"))?;
        let duplicates = self
            .report
            .duplicates
            .checked_add(duplicate_delta)
            .ok_or(FinancialErrorV1::Overflow)?;
        let financial_events = prepared
            .financial
            .len()
            .checked_sub(self.financial.len())
            .ok_or(FinancialErrorV1::Overflow)?;
        let carry_events = prepared
            .economic
            .len()
            .checked_sub(stream.external_carry_ids.len())
            .ok_or(FinancialErrorV1::Overflow)?;
        // Every fallible check/allocation stays off-target. No account clone,
        // transaction, callback, settlement or dispatch occurs during append.
        let mut clock = self.clock.clone();
        if !novel.is_empty() {
            clock
                .admit_batch(&novel)
                .map_err(|_| invalid("financial stream seal/source/causal admission"))?;
        }
        if let Some(boundary) = product_boundary {
            boundary.validate_clocked_inputs(
                prepared.financial.values(),
                prepared.economic.values(),
                &clock,
            )?;
        }
        let mut financial = self.financial.clone();
        financial.extend(prepared.financial);
        let mut economic = self.economic.clone();
        economic.extend(prepared.economic);
        let mut managed = self.state.products.managed.clone();
        managed.extend(newly_managed);
        let mut retries = self.liquidity_retries.clone();
        retries.extend(prepared.liquidity_retries);
        let identity = input_identity(&financial, &economic, &clock, &external_carry_ids)?;
        if expected_generation != stream.generation {
            // A lost response may retry the immediately preceding admission.
            // Return its original receipt, never append or dispatch it twice.
            if identity != stream.current_input_identity
                || prepared.request.valuation.as_of != stream.horizon
                || prepared.duplicates != stream.external_duplicates
            {
                return Err(invalid("financial stream conflicting admission retry"));
            }
            return stream
                .last_receipt
                .clone()
                .ok_or_else(|| invalid("financial stream missing admission receipt"));
        }
        if self
            .observations
            .as_ref()
            .is_some_and(|history| history.complete)
        {
            return Err(invalid(
                "financial stream observations were explicitly finalized",
            ));
        }
        let generation = stream
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let receipt = FinancialInputReceiptV2 {
            generation,
            previous_horizon: stream.horizon,
            horizon: prepared.request.valuation.as_of,
            sealed_through: clock.input_watermark_v2().map(|v| v.0),
            financial_events,
            carry_events,
            duplicate_inputs: duplicate_delta,
            input_identity: identity,
        };
        self.clock = clock;
        self.financial = financial;
        self.economic = economic;
        self.state.products.managed = managed;
        self.liquidity_retries = retries;
        self.report.duplicates = duplicates;
        stream.horizon = receipt.horizon;
        stream.generation = generation;
        stream.external_duplicates = prepared.duplicates;
        stream.current_input_identity = identity;
        stream.external_carry_ids = external_carry_ids;
        stream.last_receipt = Some(receipt.clone());
        Ok(receipt)
    }
}
