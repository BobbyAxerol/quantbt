//! Validate complete prepared extensions, then publish input references once.
use super::identity::*;
use super::*;
use crate::session::{ChronologicalPreparationV1, FullSession, FullStepResult};

fn same_capacity(a: &Option<Arc<[f64]>>, b: &Option<Arc<[f64]>>) -> bool {
    match (a, b) {
        (None, None) => true,
        (Some(a), Some(b)) => Arc::ptr_eq(a, b),
        _ => false,
    }
}
impl FullSession {
    pub fn begin_bar_input_stream_v1(
        &mut self,
        policy: BarInputPolicyV1,
    ) -> Result<BarInputStreamV1, String> {
        let status = self.runtime_status();
        if !status.ready
            || status.failure.is_some()
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.bar_input_owner.is_some()
            || self.terminal_capture.is_some()
            || self.interactive_work.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|v| *v != 0.0)
            || self.equity.to_bits() != self.initial_capital.to_bits()
        {
            return Err("bar stream requires a pristine configured financial owner".into());
        }
        self.validate_chronological_contract()?;
        let chronology = self
            .chronology
            .as_ref()
            .ok_or("bar stream requires declared OHLC/OLHC chronology")?;
        let calendar = chronology.stream_profile_arc();
        let preparation = ChronologicalPreparationV1::new(
            Arc::clone(&self.market),
            self.market_start,
            self.market_end,
            (*calendar).clone(),
            self.chronological_minimum_notionals().unwrap().to_vec(),
            self.slippage,
        )?;
        input_limits(policy, &preparation, self.use_funding)?;
        if let Some(archive) = &self.order_ambiguity {
            archive.prepare_stream_end(self.n_bars(), self.n_bars())?;
        }
        let capacity = self
            .owned_execution
            .as_ref()
            .and_then(|v| v.stream_capacity_arc());
        if let Some(owned) = &self.owned_execution {
            owned.prepare_stream_extension(self.n_bars(), capacity.clone())?;
        }
        let immutable_identity = immutable_identity(self)?;
        let input = input_identity(
            &self.market,
            self.market_range(),
            &calendar,
            capacity.as_deref(),
        );
        let root = root_identity(immutable_identity, input, policy)?;
        let owner = fresh_owner(None)?;
        let state = BarInputStateV1 {
            owner,
            policy,
            root_identity: root,
            immutable_identity,
            root_input_identity: input,
            root_range: self.market_range(),
            root_source_bars: self.market.n_bars,
            current_input_identity: input,
            range: self.market_range(),
            generation: 0,
            last_receipt: None,
            finalized: false,
            committed_through: None,
            cumulative_work: BarStreamWorkV1::default(),
            inherited_work: None,
            physical_suffix_work: BarStreamWorkV1::default(),
            parent_packet_sha256: None,
        };
        self.bar_input_owner = Some(owner);
        Ok(BarInputStreamV1 {
            state,
            market: Arc::clone(&self.market),
            calendar,
            capacity,
        })
    }

    pub(super) fn validate_bar_stream_live_v1(
        &self,
        stream: &BarInputStreamV1,
    ) -> Result<(), String> {
        let status = self.runtime_status();
        let calendar = self.chronology.as_ref().map(|v| v.stream_profile_arc());
        let capacity = self
            .owned_execution
            .as_ref()
            .and_then(|v| v.stream_capacity_arc());
        if !status.ready
            || status.failure.is_some()
            || status.uncertain_bar.is_some()
            || status.tentative_bar.is_some()
            || self.bar_transaction.is_some()
            || self.terminal_capture.is_some()
            || self.bar_input_owner != Some(stream.state.owner)
            || self.market_range() != stream.state.range
            || self.last_bar != stream.state.committed_through
            || status.committed_bar != self.last_bar
            || !Arc::ptr_eq(&self.market, &stream.market)
            || !same_capacity(&capacity, &stream.capacity)
            || calendar
                .as_ref()
                .is_none_or(|value| !Arc::ptr_eq(value, &stream.calendar))
            || immutable_identity(self)? != stream.state.immutable_identity
        {
            return Err("bar stream live owner, input references, configuration or committed frontier differs".into());
        }
        Ok(())
    }
    pub fn validate_bar_input_stream_v1(&self, stream: &BarInputStreamV1) -> Result<(), String> {
        self.validate_bar_stream_live_v1(stream)?;
        if input_identity(
            &self.market,
            self.market_range(),
            &stream.calendar,
            stream.capacity.as_deref(),
        ) != stream.state.current_input_identity
        {
            return Err("bar stream current input identity differs".into());
        }
        Ok(())
    }
    pub fn append_bar_inputs_v1(
        &mut self,
        stream: &mut BarInputStreamV1,
        preparation: &ChronologicalPreparationV1,
        capacity: Option<Arc<[f64]>>,
        expected_generation: u64,
    ) -> Result<BarInputReceiptV1, String> {
        self.validate_bar_input_stream_v1(stream)?;
        input_limits(stream.state.policy, preparation, self.use_funding)?;
        let market = preparation.market();
        let range = preparation.market_range();
        if range.0 != self.market_start
            || range.1 < self.market_end
            || !market_prefix(&self.market, market)
            || preparation.slippage().to_bits() != self.slippage.to_bits()
        {
            return Err(
                "bar stream removed/changed an admitted market prefix, range or slippage".into(),
            );
        }
        let chronology = self
            .chronology
            .as_ref()
            .ok_or("missing bar stream chronology")?;
        let staged_calendar = chronology.prepare_stream_profile(preparation)?;
        let staged_owned = match &self.owned_execution {
            Some(owned) => {
                Some(owned.prepare_stream_extension(range.1 - range.0, capacity.clone())?)
            }
            None if capacity.is_none() => None,
            None => return Err("finite bar capacity requires its configured native owner".into()),
        };
        let staged_audit_end = self
            .order_ambiguity
            .as_ref()
            .map(|v| v.prepare_stream_end(self.n_bars(), range.1 - range.0))
            .transpose()?;
        let input = input_identity(market, range, preparation.profile(), capacity.as_deref());
        if expected_generation.checked_add(1) == Some(stream.state.generation)
            && stream.state.current_input_identity == input
        {
            return stream
                .state
                .last_receipt
                .clone()
                .ok_or("bar stream retry has no admission receipt".into());
        }
        if expected_generation != stream.state.generation || stream.state.finalized {
            return Err("bar stream generation differs or terminal inputs were finalized".into());
        }
        let generation = stream
            .state
            .generation
            .checked_add(1)
            .ok_or("bar stream generation exhausted")?;
        if input == stream.state.current_input_identity {
            return Err("bar stream append has no new declared input".into());
        }
        let receipt = BarInputReceiptV1 {
            generation,
            previous_range: self.market_range(),
            range,
            source_bars_added: market.n_bars - self.market.n_bars,
            admitted_bars_added: range.1 - self.market_end,
            committed_through: self.last_bar,
            input_identity: input,
        };
        // Every validation above is pure; this publication applies no bar.
        self.market = Arc::clone(market);
        self.market_end = range.1;
        self.chronology
            .as_mut()
            .unwrap()
            .apply_stream_profile(staged_calendar);
        if let Some(staged) = staged_owned {
            self.owned_execution
                .as_mut()
                .unwrap()
                .apply_stream_extension(staged);
        }
        if let Some(end) = staged_audit_end {
            self.order_ambiguity.as_mut().unwrap().apply_stream_end(end);
        }
        stream.market = Arc::clone(&self.market);
        stream.calendar = self.chronology.as_ref().unwrap().stream_profile_arc();
        stream.capacity = capacity;
        stream.state.range = range;
        stream.state.generation = generation;
        stream.state.current_input_identity = input;
        stream.state.last_receipt = Some(receipt.clone());
        Ok(receipt)
    }

    /// Returns the actual committed payload even when cancellation arrives at
    /// its closing boundary. It uses the unchanged native execution method.
    #[allow(clippy::too_many_arguments)]
    pub fn step_bar_input_stream_v1(
        &mut self,
        stream: &mut BarInputStreamV1,
        bar: usize,
        codes: &[i64],
        values: &[f64],
        expiry: &[i64],
        command_count: usize,
        output_mask: u8,
    ) -> Result<(FullStepResult, Option<String>), String> {
        let mut buffers = std::mem::take(&mut self.step_buffers);
        let result = self.step_bar_input_with_buffers_v1(
            stream,
            bar,
            codes,
            values,
            expiry,
            command_count,
            output_mask,
            true,
            &mut buffers,
            None,
        );
        self.step_buffers = buffers;
        result
    }

    /// Shared chronological transport keeps its own typed detail buffers.
    /// This is the same input owner and execution kernel as the convenience
    /// method above, including creator-scoped cancels and committed errors.
    #[allow(clippy::too_many_arguments)]
    pub fn step_bar_input_with_buffers_v1(
        &mut self,
        stream: &mut BarInputStreamV1,
        bar: usize,
        codes: &[i64],
        values: &[f64],
        expiry: &[i64],
        command_count: usize,
        output_mask: u8,
        materialize_rows: bool,
        buffers: &mut crate::StepBuffers,
        cancel_scopes: Option<&quantbt_domain::cancel_creator_scope::CancelCreatorScopeV1>,
    ) -> Result<(FullStepResult, Option<String>), String> {
        self.validate_bar_stream_live_v1(stream)?;
        if stream.state.finalized {
            return Err("bar stream terminal inputs were finalized".into());
        }
        let result = match cancel_scopes {
            Some(scopes) => self.step_with_cancel_creator_scopes_retaining_commit(
                bar,
                codes,
                values,
                expiry,
                command_count,
                output_mask,
                materialize_rows,
                buffers,
                scopes,
            ),
            None => self.step_with_buffers_retaining_commit(
                bar,
                codes,
                values,
                expiry,
                command_count,
                output_mask,
                materialize_rows,
                buffers,
            ),
        };
        let result = result?;
        stream.state.committed_through = self.last_bar;
        stream
            .state
            .cumulative_work
            .observe(bar, result.0.fill_count, command_count);
        stream
            .state
            .physical_suffix_work
            .observe(bar, result.0.fill_count, command_count);
        Ok(result)
    }
    pub fn finalize_bar_inputs_v1(&self, stream: &mut BarInputStreamV1) -> Result<(), String> {
        self.validate_bar_input_stream_v1(stream)?;
        if self.next_bar() != self.n_bars() {
            return Err("bar stream still has unprocessed admitted bars".into());
        }
        stream.state.finalized = true;
        Ok(())
    }
}
