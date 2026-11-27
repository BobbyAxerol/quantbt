use super::types::*;
use crate::{account::native_currency::*, session::causal_clock::*};
use quantbt_domain::ids::{AccountId, CurrencyId, TimestampNs};
use std::collections::BTreeMap;

/// Metadata and cursors wrap the existing financial mutation authority.
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CarrySessionV1 {
    pub(super) durable_identity: Option<[u8; 32]>,
    pub(super) inherited_work: Option<super::FinancialContinuationWorkV1>,
    pub(super) controller_work: super::ControllerWorkV1,
    pub(super) submitted_command_work: super::SubmittedCommandWorkV1,
    pub(super) work_order_contract: bool,
    pub(super) work_bar_controller_contract: bool,
    pub(crate) account: FinancialAccountV1,
    pub(crate) state: CarryStateV1,
    pub(crate) frame: FinancialValuationFrameV1,
    pub(crate) mode: FinancialAdmissionV1,
    pub(crate) retention: FinancialRetentionV1,
    pub(super) clock: CausalClock,
    pub(super) financial: BTreeMap<u64, FinancialOperationV1>,
    pub(super) economic: BTreeMap<u64, CarryEventV1>,
    pub report: CarryReportV1,
    pub(crate) frontier: Option<i64>,
    pub(super) order_execution: Option<crate::orders::execution_v1::OrderExecutionStateV1>,
    pub(super) bar_controller: Option<super::orders::ta_bar_controller::BarControllerStateV1>,
    pub(super) order_callbacks: bool,
    pub(super) dispatch_times: Option<EventTimesV1>,
    pub(super) liquidity_retries: std::collections::BTreeSet<u64>,
    pub(super) poisoned: bool,
    pub(super) failed_event: Option<u64>,
    pub(super) uncertain_event: Option<u64>,
    pub(crate) observations: Option<FinancialObservationHistoryV1>,
    pub(super) fx_invalidation_enabled: bool,
    pub(super) fx_validity: BTreeMap<CurrencyId, FxValidityV1>,
    pub(super) package_frame_version: u64,
    pub(super) package_frame_versions: BTreeMap<u64, u64>,
    pub(super) package_client_fx_versions: BTreeMap<usize, u64>,
}

impl CarrySessionV1 {
    pub fn new(
        mut request: FinancialReplayRequestV1,
        bundle: CarryBundleV1,
    ) -> FinancialResult<Self> {
        super::orders::close_all::validate_ingress(&request, &bundle)?;
        if request.version != 1 || bundle.version != CARRY_SCHEMA_V1 || bundle.maximum_events == 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "carry/request version or capacity",
            ));
        }
        if request.valuation.fx_to_reporting.len() > request.plan.currencies.len()
            || request.valuation.instrument_marks.len() > request.plan.instruments.len()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "carry valuation binding dimensions",
            ));
        }
        request
            .valuation
            .fx_to_reporting
            .resize(request.plan.currencies.len(), None);
        request
            .valuation
            .instrument_marks
            .resize(request.plan.instruments.len(), None);
        let mut clock = CausalClock::new(ClockConfigV1 {
            phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
            max_events: bundle.maximum_events,
            max_causes_per_event: 16,
            max_events_per_timestamp: bundle.max_events_per_timestamp,
            max_microstep: bundle.max_microstep,
        })
        .map_err(|_| FinancialErrorV1::InvalidInput("carry clock limits"))?;
        let mut financial = BTreeMap::new();
        let mut economic = BTreeMap::new();
        let mut events = Vec::new();
        let mut duplicates = 0;
        let mut product_managed = std::collections::BTreeSet::new();
        let mut liquidity_identities = BTreeMap::new();
        let mut liquidity_retries = std::collections::BTreeSet::new();
        let fx_invalidation_enabled = bundle
            .events
            .iter()
            .any(|event| matches!(event.action, CarryActionV1::FxInvalidation { .. }));
        let work_order_contract = bundle
            .events
            .iter()
            .any(|event| matches!(&event.action, CarryActionV1::Order(_)));
        let work_bar_controller_contract = bundle.events.iter().any(|event| matches!(&event.action,
            CarryActionV1::Order(crate::orders::execution_v1::OrderActionV1::ConfigureBarController(_)
                | crate::orders::execution_v1::OrderActionV1::ConfigureBarControllerV2 { .. })));
        for (index, op) in request.operations.into_iter().enumerate() {
            if op.operation_id >= (CARRY_OPERATION_BASE / 16)
                || op.source_event_id >= CARRY_OPERATION_BASE
                || op.available_at != op.economic_at
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "carry requires local economic fill clock and reserved ID namespace",
                ));
            }
            if let Some(old) = financial.insert(op.operation_id, op.clone()) {
                if old != op {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                duplicates += 1;
                continue;
            }
            events.push(ClockEventV1 {
                id: EventIdV1(op.operation_id),
                source: SourceIdV1(0),
                source_sequence: index as u64,
                actor: ActorV1::Exchange,
                times: EventTimesV1 {
                    economic: TimestampNs(op.economic_at),
                    available: TimestampNs(op.available_at),
                    received: TimestampNs(op.available_at),
                },
                at: ClockInstantV1 {
                    ts: TimestampNs(op.available_at),
                    microstep: 0,
                },
                phase: ClockPhaseV1::Execution,
                causes: op.causation_id.map(EventIdV1).into_iter().collect(),
            });
        }
        for event in bundle.events {
            if let CarryActionV1::FxInvalidation { asset, .. } = event.action {
                if asset.0 as usize >= request.plan.currencies.len()
                    || asset == request.valuation.reporting_currency
                    || !event.fees.is_empty()
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "FX invalidation currency/fees",
                    ));
                }
            }
            if let CarryActionV1::Product(crate::account::products::ProductActionV1::Define(
                ref profile,
            )) = event.action
            {
                if profile.instrument.0 as usize >= request.plan.instruments.len() {
                    return Err(FinancialErrorV1::UnknownInstrument);
                }
                product_managed.insert(profile.instrument);
            }
            if financial.contains_key(&event.event_id)
                || event.event_id >= (CARRY_OPERATION_BASE / 16)
                || event.source_id == 0
                || event.available_at < event.economic_at
                || event.received_at < event.available_at
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "carry identity/time namespace",
                ));
            }
            if let Some(old) = economic.insert(event.event_id, event.clone()) {
                if old != event {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                duplicates += 1;
                continue;
            }
            if let CarryActionV1::Order(crate::orders::execution_v1::OrderActionV1::Opportunity(
                ref opportunity,
            )) = event.action
            {
                let identity = (
                    opportunity.clone(),
                    event.economic_at,
                    event.available_at,
                    event.received_at,
                );
                if let Some(old) =
                    liquidity_identities.insert(opportunity.liquidity_id, identity.clone())
                {
                    if old != identity {
                        return Err(FinancialErrorV1::InvalidInput(
                            "conflicting liquidity source identity",
                        ));
                    }
                    liquidity_retries.insert(event.event_id);
                }
            }
            let (actor, phase) = match &event.action {
                CarryActionV1::Order(action) => action.actor_phase(),
                _ => (
                    ActorV1::Exchange,
                    match event.action {
                        CarryActionV1::FundingEntitlement { .. } => ClockPhaseV1::FundingBoundary,
                        CarryActionV1::FundingEstimate { .. }
                        | CarryActionV1::FxObservation { .. }
                        | CarryActionV1::FxInvalidation { .. }
                        | CarryActionV1::MarkObservation { .. }
                        | CarryActionV1::Product(
                            crate::account::products::ProductActionV1::Define(_),
                        )
                        | CarryActionV1::Product(
                            crate::account::products::ProductActionV1::Fixing { .. },
                        )
                        | CarryActionV1::Product(
                            crate::account::products::ProductActionV1::Halt { .. },
                        )
                        | CarryActionV1::Product(
                            crate::account::products::ProductActionV1::AuthorizeFillRestatementV3 { .. },
                        ) => ClockPhaseV1::Observation,
                        _ => ClockPhaseV1::Scheduled,
                    },
                ),
            };
            events.push(ClockEventV1 {
                id: EventIdV1(event.event_id),
                source: SourceIdV1(event.source_id),
                source_sequence: event.source_sequence,
                actor,
                times: EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(event.received_at),
                },
                at: ClockInstantV1 {
                    ts: EventTimesV1 {
                        economic: TimestampNs(event.economic_at),
                        available: TimestampNs(event.available_at),
                        received: TimestampNs(event.received_at),
                    }
                    .known_at(actor),
                    microstep: event.microstep,
                },
                phase,
                causes: event.causes.iter().copied().map(EventIdV1).collect(),
            });
        }
        clock
            .admit_batch(&events)
            .map_err(|_| FinancialErrorV1::InvalidInput("carry causal/source ordering"))?;
        let account = FinancialAccountV1::new(request.plan, request.opening, request.retention)?;
        let mut state = CarryStateV1::default();
        state.products.managed = product_managed;
        Ok(Self {
            durable_identity: None,
            inherited_work: None,
            controller_work: super::ControllerWorkV1::default(),
            submitted_command_work: super::SubmittedCommandWorkV1::default(),
            work_order_contract,
            work_bar_controller_contract,
            account,
            state,
            frame: request.valuation,
            mode: request.admission,
            retention: request.retention,
            clock,
            financial,
            economic,
            report: CarryReportV1 {
                duplicates,
                ..Default::default()
            },
            frontier: None,
            order_execution: None,
            bar_controller: None,
            order_callbacks: false,
            dispatch_times: None,
            liquidity_retries,
            poisoned: false,
            failed_event: None,
            uncertain_event: None,
            observations: None,
            fx_invalidation_enabled,
            fx_validity: BTreeMap::new(),
            package_frame_version: 0,
            package_frame_versions: BTreeMap::new(),
            package_client_fx_versions: BTreeMap::new(),
        })
    }

    pub fn advance_through(&mut self, cutoff: i64) -> FinancialResult<()> {
        if self.order_callbacks {
            return Err(FinancialErrorV1::InvalidInput(
                "callback session requires actor-paused advance",
            ));
        }
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        if self.frontier.is_some_and(|old| cutoff < old) {
            return Err(FinancialErrorV1::InvalidInput("retrograde carry frontier"));
        }
        self.clock
            .seal_through(TimestampNs(cutoff))
            .map_err(|_| FinancialErrorV1::InvalidInput("carry horizon"))?;
        loop {
            let node = self
                .clock
                .pop_next()
                .map_err(|_| FinancialErrorV1::InvalidInput("carry clock dispatch"))?;
            let Some(node) = node else {
                break;
            };
            self.dispatch_node(&node)?;
        }
        self.frontier = Some(cutoff);
        self.frame.as_of = cutoff;
        self.refresh_share_values()?;
        self.flush_observation_grids(cutoff, true)?;
        Ok(())
    }
    /// One existing economic dispatch boundary, shared by whole-run execution
    /// and actor-paused session adapters. Neither owner replays prior finance.
    pub(super) fn dispatch_node(&mut self, node: &ClockEventV1) -> FinancialResult<()> {
        if self.economic.get(&node.id.0).is_some_and(|event| {
            matches!(
                &event.action,
                CarryActionV1::Order(crate::orders::execution_v1::OrderActionV1::Submit(_))
            )
        }) {
            self.observe_submitted_commands(super::CommandWorkOriginV1::StaticExternal, 1);
        }
        let external_flow = self.observation_dispatch_start(node)?;
        self.dispatch_times = Some(node.times);
        // The clock has dispatched this real cause. A failed order handler
        // poisons the session, so no dependent operation can continue from it.
        if self
            .economic
            .get(&node.id.0)
            .is_some_and(|event| matches!(event.action, CarryActionV1::Order(_)))
        {
            self.account.complete_external_cause(node.id.0);
        }
        let result = self.guarded_dispatch(node.id.0, |session| {
            if let Some(operation) = session.financial.get(&node.id.0).cloned() {
                session.process_financial(operation)
            } else {
                let event = session.economic[&node.id.0].clone();
                session.process(&event)
            }
        });
        if let Err(error) = result {
            self.poisoned = true;
            self.failed_event = Some(node.id.0);
            return Err(error);
        }
        self.account.complete_external_cause(node.id.0);
        self.frontier = Some(node.at.ts.0);
        self.observation_dispatch_end(node, external_flow)?;
        Ok(())
    }
    pub(super) fn guarded_dispatch(
        &mut self,
        id: u64,
        handler: impl FnOnce(&mut Self) -> FinancialResult<()>,
    ) -> FinancialResult<()> {
        match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| handler(self))) {
            Ok(result) => result,
            Err(_) => {
                self.poisoned = true;
                self.account.poisoned = true;
                self.failed_event = Some(id);
                self.uncertain_event = Some(id);
                Err(FinancialErrorV1::CommittedOutputIncomplete)
            }
        }
    }

    pub fn checkpoint(&self) -> FinancialResult<Self> {
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let account = self.account.fork_checkpoint()?;
        let mut order_execution = self.order_execution.clone();
        if let Some(order) = &mut order_execution {
            order.owner = account.owner;
            order.generation = order
                .generation
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        Ok(Self {
            durable_identity: self.durable_identity,
            inherited_work: self.inherited_work.clone(),
            controller_work: self.controller_work,
            submitted_command_work: self.submitted_command_work,
            work_order_contract: self.work_order_contract,
            work_bar_controller_contract: self.work_bar_controller_contract,
            account,
            state: self.state.clone(),
            frame: self.frame.clone(),
            mode: self.mode,
            retention: self.retention,
            clock: self.clock.clone(),
            financial: self.financial.clone(),
            economic: self.economic.clone(),
            report: self.report.clone(),
            frontier: self.frontier,
            order_execution,
            bar_controller: self.bar_controller.clone(),
            order_callbacks: self.order_callbacks,
            dispatch_times: self.dispatch_times,
            liquidity_retries: self.liquidity_retries.clone(),
            poisoned: false,
            failed_event: None,
            uncertain_event: None,
            observations: self.observations.clone(),
            fx_invalidation_enabled: self.fx_invalidation_enabled,
            fx_validity: self.fx_validity.clone(),
            package_frame_version: self.package_frame_version,
            package_frame_versions: self.package_frame_versions.clone(),
            package_client_fx_versions: self.package_client_fx_versions.clone(),
        })
    }

    pub fn valuation(&self) -> FinancialResult<FinancialValuationV1> {
        self.account
            .full_valuation(&self.product_frame(&self.state, &self.frame, self.frame.as_of))
    }
    /// The account and clock can only be advanced or checkpointed together.
    pub fn account(&self) -> &FinancialAccountV1 {
        &self.account
    }
    pub fn carry_state(&self) -> &CarryStateV1 {
        &self.state
    }
    pub fn liquidity_ladder(&self) -> FinancialResult<Vec<LiquidityPointV1>> {
        self.account
            .state()
            .balances
            .iter()
            .map(|(&(account, currency), b)| {
                let recalled = self
                    .state
                    .borrow
                    .get(&(account, currency))
                    .is_some_and(|v| v.recalled);
                let due = if recalled {
                    i128::from(b.principal) + i128::from(b.interest)
                } else {
                    0
                };
                Ok(LiquidityPointV1 {
                    account,
                    currency,
                    available: b.available,
                    reserved: b.reserved,
                    locked: b.locked,
                    receivable: b.receivable,
                    principal: b.principal,
                    interest: b.interest,
                    recalled,
                    due_shortfall: i64::try_from((due - i128::from(b.available.max(0))).max(0))
                        .map_err(|_| FinancialErrorV1::Overflow)?,
                    borrow_terms: self
                        .state
                        .borrow
                        .get(&(account, currency))
                        .map(|v| v.terms.clone()),
                })
            })
            .collect()
    }
    pub fn finish_report(&self) -> CarryReportV1 {
        let mut report = self.report.clone();
        report.command_work = Some(self.submitted_command_work);
        report.work_order_contract = self.work_order_contract;
        report.work_bar_controller_contract = self.work_bar_controller_contract;
        report.bar_controller = self.bar_controller_snapshot();
        report.bar_controller_work = self.bar_controller_actual_work_snapshot();
        report.fx_validity = self.fx_validity.values().cloned().collect();
        if let Some(orders) = &self.order_execution {
            match orders.output(&self.account, self.retention, self.frame.as_of) {
                Ok(mut output) => {
                    let mut matches = self.package_match_sources();
                    for row in &mut output.packages {
                        row.adverse = self.package_adverse_report(&row.state, self.frame.as_of);
                        row.matches = matches
                            .remove(&row.state.spec.package_id)
                            .unwrap_or_default();
                    }
                    report.order_execution = Some(output)
                }
                Err(error) => report
                    .outstanding
                    .push(format!("order output unavailable: {error}")),
            }
        }
        report.product_state = self.state.products.clone();
        report.pending_events = self.clock.pending_len();
        for (&(a, c), b) in &self.account.state().balances {
            if b.principal != 0
                || b.interest != 0
                || b.receivable != 0
                || b.payable != 0
                || b.locked != 0
                || b.available < 0
            {
                report.outstanding.push(format!("account{}/currency{}: debt={},interest={},claim={},payable={},locked={},cash={}", a.0,c.0,b.principal,b.interest,b.receivable,b.payable,b.locked,b.available));
            }
        }
        for (&id, r) in &self.state.redemptions {
            if r.locked != 0 || r.pending != 0 {
                report.outstanding.push(format!(
                    "redemption{id}: locked={},pending={}",
                    r.locked, r.pending
                ));
            }
        }
        for (&id, e) in &self.state.entitlements {
            if !e.paid {
                report
                    .outstanding
                    .push(format!("funding entitlement{id}: unpaid"));
            }
        }
        for (&id, claim) in &self.state.claims {
            if claim.remaining != 0 {
                report
                    .outstanding
                    .push(format!("income claim{id}: unpaid={}", claim.remaining));
            }
        }
        for (&id, claim) in &self.state.products.claims {
            if claim.remaining != 0 {
                report.outstanding.push(format!(
                    "product settlement{id}: unpaid={}",
                    claim.remaining
                ));
            }
        }
        for (&(a, i), p) in &self.account.state().positions {
            if p.lots != 0 {
                report.outstanding.push(format!(
                    "account{}/instrument{}: open lots={}",
                    a.0, i.0, p.lots
                ));
            }
        }
        for (&id, r) in &self.account.state().reservations {
            if !r.remaining.is_empty() {
                report
                    .outstanding
                    .push(format!("reservation{id}: funded remainder"));
            }
        }
        report
    }

    pub fn finish_report_checked(&self) -> FinancialResult<CarryReportV1> {
        let report = self.finish_report();
        if self.order_execution.is_some() && report.order_execution.is_none() {
            return Err(FinancialErrorV1::CommittedOutputIncomplete);
        }
        Ok(report)
    }

    pub(crate) fn operation(
        event: &CarryEventV1,
        slot: u64,
        kind: FinancialOperationKindV1,
    ) -> FinancialResult<FinancialOperationV1> {
        if slot >= 15 {
            return Err(FinancialErrorV1::Capacity);
        }
        let id = CARRY_OPERATION_BASE + event.event_id * 16 + slot;
        Ok(FinancialOperationV1 {
            operation_id: id,
            source_event_id: id,
            causation_id: None,
            correlation_id: event.event_id,
            economic_at: event.economic_at,
            available_at: event.available_at,
            definition_revision: 0,
            revision: event.revision,
            kind,
            fees: vec![],
            reservation: None,
        })
    }
    pub(crate) fn spec(&self, c: CurrencyId) -> FinancialResult<&NativeCurrencySpecV1> {
        self.account
            .plan
            .currencies
            .get(c.0 as usize)
            .ok_or(FinancialErrorV1::UnknownCurrency)
    }
    pub(crate) fn balance(&self, a: AccountId, c: CurrencyId) -> FinancialResult<NativeBalanceV1> {
        self.account.liquidity((a, c))?;
        Ok(self
            .account
            .state()
            .balances
            .get(&(a, c))
            .copied()
            .unwrap_or_default())
    }
    pub(crate) fn validate_financial_dependency(
        &self,
        op: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        self.validate_product_financial(op)?;
        if matches!(op.kind, FinancialOperationKindV1::Correction { .. })
            && (!self.state.claims.is_empty() || !self.state.redemptions.is_empty())
        {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        if let FinancialOperationKindV1::SettleReceivable { account, amount } = op.kind {
            let protected: i64 = self
                .state
                .claims
                .values()
                .filter(|c| c.account == account && c.currency == amount.currency)
                .map(|c| c.remaining)
                .chain(
                    self.state
                        .redemptions
                        .values()
                        .filter(|r| r.account == account && r.output == amount.currency)
                        .map(|r| r.pending),
                )
                .chain(
                    self.account
                        .state()
                        .transfer_claims
                        .values()
                        .filter(|c| c.from == account && c.amount.currency == amount.currency)
                        .map(|c| c.amount.count),
                )
                .chain(
                    self.state
                        .products
                        .claims
                        .values()
                        .filter(|c| {
                            c.account == account && c.currency == amount.currency && c.remaining > 0
                        })
                        .map(|c| c.remaining),
                )
                .try_fold(0, add)?;
            if self
                .balance(account, amount.currency)?
                .receivable
                .saturating_sub(protected)
                < amount.count
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "lifecycle claim requires its payment event",
                ));
            }
        }
        if let FinancialOperationKindV1::SettlePayable { account, amount } = op.kind {
            let protected = self
                .state
                .products
                .claims
                .values()
                .filter(|c| {
                    c.account == account && c.currency == amount.currency && c.remaining < 0
                })
                .try_fold(0i128, |sum, c| {
                    sum.checked_add(-i128::from(c.remaining))
                        .ok_or(FinancialErrorV1::Overflow)
                })?;
            if i128::from(self.balance(account, amount.currency)?.payable)
                - i128::from(amount.count)
                < protected
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "product payable requires its settlement payment",
                ));
            }
        }
        let locked_debit = match op.kind {
            FinancialOperationKindV1::Unlock { account, amount } => {
                Some((account, amount.currency, amount.count))
            }
            FinancialOperationKindV1::InventoryTransform {
                account,
                currency,
                locked_delta,
                ..
            } if locked_delta < 0 => Some((
                account,
                currency,
                locked_delta
                    .checked_neg()
                    .ok_or(FinancialErrorV1::Overflow)?,
            )),
            FinancialOperationKindV1::AssetConversion {
                account,
                input,
                from_locked: true,
                ..
            } => Some((account, input.currency, input.count)),
            _ => None,
        };
        if let Some((account, currency, count)) = locked_debit {
            let protected = self
                .state
                .redemptions
                .values()
                .filter(|r| r.account == account && r.asset == currency)
                .map(|r| r.locked)
                .try_fold(0, add)?;
            if i128::from(self.balance(account, currency)?.locked) - i128::from(count)
                < i128::from(protected)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "locked redemption requires its lifecycle event",
                ));
            }
        }
        Ok(())
    }
    pub(in crate::account::carry) fn process(
        &mut self,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        if self.fx_invalidation_enabled
            && matches!(
                event.action,
                CarryActionV1::FxObservation { .. } | CarryActionV1::FxInvalidation { .. }
            )
        {
            return self.process_fx_observation(event);
        }
        if let CarryActionV1::Order(action) = &event.action {
            return self.order_event(event, action);
        }
        let state = match &event.action {
            CarryActionV1::FxObservation { .. } | CarryActionV1::MarkObservation { .. } => None,
            _ => {
                #[cfg(feature = "runtime-profiling")]
                let _profile = crate::runtime_profile::Span::new("carry.lifecycle_clone", 1);
                Some(self.state.clone())
            }
        };
        self.process_staged(event, state)
    }
    fn process_staged(
        &mut self,
        event: &CarryEventV1,
        mut state: Option<CarryStateV1>,
    ) -> FinancialResult<()> {
        // Only bounded lifecycle metadata is staged; the financial authority
        // uses its existing touched-key journal, never a full-account clone.
        // Price observations borrow lifecycle state and stage only the frame.
        let mut frame = {
            #[cfg(feature = "runtime-profiling")]
            let _profile = crate::runtime_profile::Span::new("carry.frame_clone", 1);
            self.frame.clone()
        };
        let mut trace = CarryTraceV1 {
            event_id: event.event_id,
            economic_at: event.economic_at,
            available_at: event.available_at,
            account: None,
            currency: None,
            eligible_count: 0,
            amount_count: 0,
            requested_count: 0,
            disposition: CarryDispositionV1::Applied,
        };
        let mut operations = Vec::new();
        let (product_row, handled) = if let Some(state) = &mut state {
            let product_row =
                self.product_event(event, state, &mut frame, &mut operations, &mut trace)?;
            let handled = product_row.is_some()
                || self.borrowing(event, state, &mut operations, &mut trace)?
                || self.income(event, state, &mut frame, &mut operations, &mut trace)?
                || self.transfers(event, state, &mut operations, &mut trace)?;
            (product_row, handled)
        } else {
            (
                None,
                self.price_observation(event, &self.state, &mut frame, &mut trace)?,
            )
        };
        if !handled {
            return Err(FinancialErrorV1::InvalidInput("unsupported carry action"));
        }
        let package_delta = self.package_frame_delta(&frame)?;
        if !event.fees.is_empty() {
            let mut fee = Self::operation(
                event,
                14,
                FinancialOperationKindV1::Fee {
                    account: trace.account.ok_or(FinancialErrorV1::InvalidInput(
                        "fee has no financial account",
                    ))?,
                },
            )?;
            fee.fees = event.fees.clone();
            operations.push(fee);
        }
        if !operations.is_empty() {
            self.commit_account_effects(
                event.event_id,
                event.economic_at,
                event.available_at,
                Some(event.received_at),
                &operations,
            )?;
        }
        if let Some(state) = state {
            self.state = state;
        }
        self.frame = frame;
        self.report.visited += 1;
        self.report.last_event = Some(event.event_id);
        self.report.observations +=
            usize::from(trace.disposition == CarryDispositionV1::Observation);
        self.report.shortfalls += usize::from(trace.disposition == CarryDispositionV1::Shortfall);
        self.report.rejected += usize::from(trace.disposition == CarryDispositionV1::Rejected);
        if self.retention != FinancialRetentionV1::Score {
            if let Some(row) = product_row {
                self.report.product_trace.push(row);
            }
            self.report.trace.push(trace);
        }
        self.package_after_carry(event, package_delta)?;
        Ok(())
    }
    fn failure(self, error: FinancialErrorV1) -> CarryReplayFailureV1 {
        let mut report = self.finish_report();
        let ladder = self.liquidity_ladder().unwrap_or_else(|secondary| {
            report
                .outstanding
                .push(format!("liquidity table unavailable: {secondary}"));
            Vec::new()
        });
        CarryReplayFailureV1 {
            financial: FinancialReplayFailureV1 {
                error,
                failed_operation: self.failed_event,
                uncertain_operation: self.uncertain_event,
                account: Some(self.account),
                observations: self.observations,
            },
            report,
            ladder,
        }
    }
}

#[cfg(test)]
#[path = "price_observation_tests.rs"]
mod price_observation_tests;
#[cfg(test)]
#[path = "final_observer_tests.rs"]
mod final_observer_tests;

#[derive(Debug)]
pub struct CarryReplayFailureV1 {
    pub financial: FinancialReplayFailureV1,
    pub report: CarryReportV1,
    pub ladder: Vec<LiquidityPointV1>,
}

pub fn run_financial_carry_v1(
    request: FinancialReplayRequestV1,
    bundle: CarryBundleV1,
) -> Result<
    (
        FinancialReplayOutputV1,
        CarryReportV1,
        Vec<LiquidityPointV1>,
    ),
    CarryReplayFailureV1,
> {
    run_observed_financial_carry_v1(request, bundle, None)
}

pub fn run_observed_financial_carry_v1(
    request: FinancialReplayRequestV1,
    bundle: CarryBundleV1,
    observations: Option<FinancialObservationPlanV1>,
) -> Result<
    (
        FinancialReplayOutputV1,
        CarryReportV1,
        Vec<LiquidityPointV1>,
    ),
    CarryReplayFailureV1,
> {
    run_budgeted_financial_carry_v1(
        request,
        bundle,
        observations.map(FinancialObservationPlan::V1),
    )
}

pub fn run_budgeted_financial_carry_v1(
    request: FinancialReplayRequestV1,
    bundle: CarryBundleV1,
    observations: Option<FinancialObservationPlan>,
) -> Result<
    (
        FinancialReplayOutputV1,
        CarryReportV1,
        Vec<LiquidityPointV1>,
    ),
    CarryReplayFailureV1,
> {
    run_financial_carry_with_final_observer_v1(request, bundle, observations, |_| ()).0
}

/// Cold, read-only projection from the actual owner before it is moved into
/// success/failure output. This is not a strategy callback or another replay.
/// A rejected constructor has no owner to observe. Projection errors belong
/// in T and must not replace the original financial result.
#[doc(hidden)]
pub fn run_financial_carry_with_final_observer_v1<T, F>(
    request: FinancialReplayRequestV1,
    bundle: CarryBundleV1,
    observations: Option<FinancialObservationPlan>,
    observe: F,
) -> (
    Result<(FinancialReplayOutputV1, CarryReportV1, Vec<LiquidityPointV1>), CarryReplayFailureV1>,
    Option<T>,
)
where
    F: FnOnce(&CarrySessionV1) -> T,
{
    let cutoff = request.valuation.as_of;
    let early = |error| CarryReplayFailureV1 {
        financial: FinancialReplayFailureV1 {
            error,
            account: None,
            failed_operation: None,
            uncertain_operation: None,
            observations: None,
        },
        report: CarryReportV1::default(),
        ladder: Vec::new(),
    };
    let mut session = match CarrySessionV1::new(request, bundle) {
        Ok(session) => session,
        Err(error) => return (Err(early(error)), None),
    };
    let failed = |session: CarrySessionV1, error, observe: F| {
        let captured = observe(&session);
        (Err(session.failure(error)), Some(captured))
    };
    if let Some(plan) = observations {
        if let Err(error) = session.enable_budgeted_observations(plan) {
            return failed(session, error, observe);
        }
    }
    if let Err(error) = session.advance_through(cutoff) {
        return failed(session, error, observe);
    }
    if let Err(error) = session.finish_observations(cutoff) {
        return failed(session, error, observe);
    }
    let valuation = match session.valuation() {
        Ok(value) => value,
        Err(error) => {
            return failed(session, error, observe);
        }
    };
    let report = match session.finish_report_checked() {
        Ok(report) => report,
        Err(error) => return failed(session, error, observe),
    };
    let ladder = match session.liquidity_ladder() {
        Ok(value) => value,
        Err(error) => {
            return failed(session, error, observe);
        }
    };
    let captured = observe(&session);
    let accepted_operations = session.account.operation_count();
    (Ok((
        FinancialReplayOutputV1 {
            account: session.account,
            valuation,
            accepted_operations,
            duplicate_operations: report.duplicates,
            observations: session.observations,
        },
        report,
        ladder,
    )), Some(captured))
}
