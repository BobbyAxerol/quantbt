//! Order admission policy over Q121-07's exact, bounded completion envelope.

use crate::{
    account::{carry::CarrySessionV1, native_currency::*, risk::*},
    orders::execution_v1::{financial::fill_operation, *},
};
pub(super) use pool_admission::pool_id;
use std::collections::BTreeSet;

pub(super) struct OrderRiskClocks {
    pub(super) assessment_at: i64,
    pub(super) posting_at: i64,
}

impl From<i64> for OrderRiskClocks {
    fn from(at: i64) -> Self {
        Self {
            assessment_at: at,
            posting_at: at,
        }
    }
}

impl CarrySessionV1 {
    /// Check one exact prospective fill packet, without posting or allocating IDs.
    /// Include any reservation replacement/release in `operations`; replacing a
    /// candidate removes only its completion, never its actual reserved resources.
    /// Packet operations must be available at the posting frontier. The caller
    /// owns eligibility, reduce-only, price bounds, FOK atomicity and final preview.
    pub(super) fn check_order_risk(
        &self,
        candidate: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        at: impl Into<OrderRiskClocks>,
    ) -> FinancialResult<()> {
        self.check_order_risk_inner(candidate, operations, at, false, false, None)
    }

    pub(super) fn check_depth_order_risk(
        &self,
        candidate: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        at: impl Into<OrderRiskClocks>,
    ) -> FinancialResult<()> {
        self.check_order_risk_inner(candidate, operations, at, true, false, None)
    }

    pub(super) fn check_modeled_maintenance_risk(
        &self,
        candidate: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        at: i64,
    ) -> FinancialResult<()> {
        self.check_order_risk_inner(candidate, operations, at, true, true, None)
    }

    pub(super) fn check_order_risk_inner(
        &self,
        candidate: &NativeOrderV1,
        operations: &[FinancialOperationV1],
        clocks: impl Into<OrderRiskClocks>,
        allow_price_levels: bool,
        modeled_maintenance: bool,
        working_quota: Option<(BalanceKeyV1, i64)>,
    ) -> FinancialResult<()> {
        let OrderRiskClocks {
            assessment_at,
            posting_at,
        } = clocks.into();
        if self.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "order risk requires configured orders",
            ))?;
        if !candidate.lifecycle.lifecycle().is_working() {
            return invalid("order risk candidate must have accepted working terms");
        }
        let excluded_order_id = Some(candidate.place.order_id);
        let operations = candidate_operations(&self.account, candidate, operations)?;
        let physical = if allow_price_levels {
            candidate_depth_account(&self.account, &operations, posting_at)?
        } else {
            candidate_account(&self.account, &operations, posting_at)?
        };
        if physical != candidate.place.account {
            return invalid("order risk candidate physical account mismatch");
        }
        for operation in &operations {
            self.validate_financial_dependency(operation)?;
        }
        // Only a disposable package transaction workspace sets this flag.
        // Native spendable/fee/reservation checks still run; one final joint
        // risk comparison is mandatory before the workspace can be promoted.
        if orders.package_atomic_preview && orders.risk.is_some() {
            self.account.preview_batch(
                &operations,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )?;
            return Ok(());
        }
        let Some(template) = orders.risk.as_deref() else {
            // No margin proxy or display-FX buying power for an unconfigured
            // account. An isolated native-funded close needs no margin formula.
            let mut projected_closes = std::collections::BTreeMap::new();
            for operation in &operations {
                if let Some((account, instrument, position_side, lots, _)) =
                    operation.kind.position_fill()
                {
                    let key = position_key_v1(account, instrument, position_side)?;
                    let original = self
                        .account
                        .state()
                        .positions
                        .get(&key)
                        .map_or(0, |position| position.lots);
                    let before = projected_closes
                        .get(&key)
                        .copied()
                        .unwrap_or(i128::from(original));
                    let after = before
                        .checked_add(i128::from(lots))
                        .ok_or(FinancialErrorV1::Overflow)?;
                    let before_count =
                        i64::try_from(before).map_err(|_| FinancialErrorV1::Overflow)?;
                    if !strict_close(before_count, after) {
                        return invalid("position-risk-increasing order requires configured risk");
                    }
                    projected_closes.insert(key, after);
                    for handle in orders.indexes.active_priority_iter() {
                        let pending = orders
                            .orders
                            .get(handle)
                            .ok_or(FinancialErrorV1::InvalidInput("stale order risk index"))?;
                        if Some(pending.place.order_id) == excluded_order_id
                            || !pending.lifecycle.lifecycle().is_working()
                            || pending.lifecycle.quantities().working == 0
                            || pending.place.account != account
                        {
                            continue;
                        }
                        let binding = orders
                            .bindings
                            .get(&pending.place.symbol)
                            .ok_or(FinancialErrorV1::InvalidInput("missing order risk binding"))?;
                        if binding.kind == (OrderInstrumentKindV1::Position { instrument })
                            && self.hedge_order_side(pending.place.order_id)? == position_side
                        {
                            return invalid("pending position completion requires configured risk");
                        }
                    }
                }
            }
            self.account.preview_batch(
                &operations,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )?;
            return Ok(());
        };

        let mut request = self.current_order_risk_request(template, assessment_at)?;
        let live = self.uses_committed_gross_order_risk();
        let pool = pool_admission::pool_id(template, physical);
        if pool.is_some() && !live {
            return invalid("cross gross orders require live V2 risk observations");
        }
        // The completion paths contain exactly the selected margin unit's
        // orders. Monetary operations always keep their physical account.
        let account_scope = live.then_some(physical);
        let in_scope = |account| match pool {
            Some(id) => pool_admission::pool_id(template, account) == Some(id),
            None => account_scope.is_none_or(|selected| selected == account),
        };
        // A native maintenance visit checks an immediate reduction against
        // committed pool state. Other positions keep their working orders and
        // reserves. Those orders are risk-checked at their own visits.
        let committed_only = modeled_maintenance
            && pool.is_some()
            && (self.hedge_scopes().count() == 2 || self.modeled_cross_markets().is_some())
            && candidate.place.reduce_only
            && candidate.place.tif == OrderTimeInForceV1::Ioc;
        let (mut reductions, repriced_pending) = if committed_only {
            (Vec::new(), false)
        } else {
            self.pending_order_risk(
                &mut request,
                excluded_order_id,
                &operations,
                true,
                None,
                in_scope,
            )?
        };
        let unavailable_credit = self.check_working_derivative_credit_after(
            candidate,
            &operations,
            &request,
            working_quota,
        )?;
        let candidate_bit = 1_usize << request.commitments.len();
        if candidate.place.reduce_only
            && let OrderInstrumentKindV1::Position { instrument } =
                self.order_binding(candidate)?.kind
        {
            reductions.push(ReduceOnlyCompletion {
                bit: candidate_bit,
                position: position_key_v1(
                    physical,
                    instrument,
                    self.hedge_order_side(candidate.place.order_id)?,
                )?,
            });
        }
        let candidate_id = (0..=RISK_MAX_COMMITMENTS_V1 as u64)
            .find(|id| {
                request
                    .commitments
                    .iter()
                    .all(|packet| packet.commitment_id != *id)
            })
            .ok_or(FinancialErrorV1::Capacity)?;
        let ladder = self.liquidity_ladder()?;
        let spot_candidate = request
            .profiles
            .iter()
            .any(|p| p.method.is_binance_account())
            && operations
                .iter()
                .any(|op| matches!(op.kind, FinancialOperationKindV1::SpotFill { .. }));
        let new_potential_debit = working_quota.is_none()
            && self
                .order_quota_base(candidate)?
                .is_some_and(|base| self.uses_okx_order_quota((physical, base)))
            && operations
                .iter()
                .any(|op| matches!(op.kind, FinancialOperationKindV1::Borrow { .. }));
        let before_candidate = if spot_candidate || new_potential_debit {
            Some(assess_risk_at_ledger_frontier(
                &self.account,
                &request,
                &ladder,
                None,
                Some(0),
                posting_at,
            )?)
        } else {
            None
        };
        request.commitments.push(RiskCommitmentV1 {
            commitment_id: candidate_id,
            account: physical,
            operations,
            initial_charge: 0.0,
            maintenance_charge: 0.0,
        });
        let report = assess_risk_at_ledger_frontier(
            &self.account,
            &request,
            &ladder,
            working_quota,
            Some(0),
            posting_at,
        )?;
        let immediate_pair = request.commitments.len() == 2
            && orders.profile.submit_latency_ns == 0
            && orders.liquidity.is_none();
        let same_side_closes = (repriced_pending || immediate_pair)
            && pool.is_some()
            && request.commitments.len() == reductions.len()
            && self.pooled_close_group(candidate, &request);
        let bounded_sales = repriced_pending && candidate.place.side == -1 && same_side_closes;
        // An immediate liquidation may attempt a smaller executable slice
        // without a full reserve. Its hypothetical full fill must not evict
        // an earlier funded GTC. Only skip already-unfundable projections.
        // Buy-to-cover uses the limit directly. Its pending mandate can
        // exceed the trader's wallet even without a SELL price adjustment.
        let unreserved_ioc = if same_side_closes
            && (bounded_sales || immediate_pair)
            && candidate.place.tif == OrderTimeInForceV1::Gtc
            && candidate.reservation_id.is_some()
            && self.shared_close_rights()
        {
            self.unreserved_mandate_bit(&request)
        } else {
            None
        };
        let unavailable_baseline = |mask: usize| {
            let baseline = mask & (candidate_bit - 1);
            let unfunded = |idx: usize| {
                matches!(
                    report.completion_paths[idx].rejection,
                    Some(FinancialErrorV1::InsufficientSpendable)
                )
            };
            if let Some(bit) = unreserved_ioc
                && baseline & bit != 0
                && unfunded(bit)
                && unfunded(baseline)
                && unfunded(mask)
                && report.completion_paths[baseline ^ bit].snapshot.is_some()
            {
                return true;
            }
            // A peer whose own reserve cannot pay for this hypothetical path
            // stops there at its own fill. The candidate comes last in the
            // path, so it neither caused the lack nor may be cancelled for it.
            if baseline != 0
                && matches!(
                    report.completion_paths[baseline].rejection,
                    Some(FinancialErrorV1::InvalidReservation)
                )
            {
                return true;
            }
            unavailable_credit.contains(&baseline)
                && report.completion_paths.get(mask).is_some_and(|path| {
                    matches!(path.rejection, Some(FinancialErrorV1::BorrowCapacity))
                })
        };
        check_reduce_only_completions(&report, &reductions, unavailable_baseline)?;
        // Q121-07 enumerates masks in ascending order, with the candidate last
        // in each packet sequence. No extra account-fork loop is needed here.
        let money = MoneyUnitsV1::new(&self.account.plan, &request.frame)?;
        for mask in 0..candidate_bit {
            // A prior terms update can make a pending subset unexecutable.
            // The candidate still passes the empty and every executable mask.
            if unavailable_baseline(mask) {
                continue;
            }
            let before = completion(before_candidate.as_ref().unwrap_or(&report), mask)?;
            let working = completion(&report, mask)?;
            let after = completion(&report, mask | candidate_bit)?;
            if !candidate.place.reduce_only
                && before
                    .units
                    .iter()
                    .any(|unit| unit.account == physical && binance_reduce_only(unit))
            {
                return invalid("venue Binance uniMMR requires reduce-only");
            }
            if spot_candidate || new_potential_debit {
                check_transition(before, working, account_scope, &money)?;
            }
            if repriced_pending {
                let standalone = pool.is_none();
                let mut deficit = before
                    .units
                    .iter()
                    .filter(|unit| in_scope(unit.account))
                    .any(|unit| {
                        (standalone && money.has_deficit(unit))
                            || unit.liquidity.iter().any(|row| row.shortfall_count != 0)
                    });
                if let Some(id) = pool {
                    deficit |= pool_admission::has_deficit(before, id, &money)?
                        && !(bounded_sales
                            && pool_admission::nonworsening_close(before, after, id, &money)?);
                }
                // A better pending price can remove a pre-existing deficit,
                // changing whether the transition predicate admits a candidate.
                if deficit {
                    return invalid("pending SELL risk repricing requires deficit-free baselines");
                }
            }
            if let Some(id) = pool {
                pool_admission::check_pool_transition(before, after, id, &money)?;
            } else {
                check_transition(before, after, account_scope, &money)?;
            }
        }
        Ok(())
    }

    pub(super) fn unreserved_mandate_slice(&self, order: &NativeOrderV1) -> bool {
        order.reservation_id.is_none() && self.pooled_side_mandate(order).is_some()
    }

    fn unreserved_mandate_bit(&self, request: &RiskRequestV1) -> Option<usize> {
        let orders = self.order_execution.as_ref()?;
        let ioc = orders
            .indexes
            .active_priority_iter()
            .filter_map(|handle| orders.orders.get(handle))
            .find(|order| self.unreserved_mandate_slice(order))?;
        request
            .commitments
            .iter()
            .position(|packet| packet.commitment_id == ioc.place.order_id)
            .map(|index| 1 << index)
    }

    // Separate authority from execution order. Siblings may already be
    // working before detection or after the IOC terminates. Never look ahead
    // for a mandate to authorize two manual closes.
    fn pooled_close_group(&self, candidate: &NativeOrderV1, request: &RiskRequestV1) -> bool {
        let Some(state) = &self.order_execution else {
            return false;
        };
        let mut manual = None;
        let mut forced = None;
        let mut count = 0;
        let others = state
            .indexes
            .active_priority_iter()
            .filter_map(|h| state.orders.get(h))
            .filter(|p| p.place.order_id != candidate.place.order_id);
        for order in std::iter::once(candidate).chain(others) {
            let place = &order.place;
            if place.symbol != candidate.place.symbol
                || !place.reduce_only
                || place.side != candidate.place.side
                || !matches!(place.demand, OrderDemandV1::Lots(_))
            {
                return false;
            }
            match place.tif {
                OrderTimeInForceV1::Gtc => {
                    manual = Some(place.account);
                }
                OrderTimeInForceV1::Ioc
                    if forced.is_none() && self.pooled_side_mandate(order).is_some() =>
                {
                    forced = Some(place.account);
                }
                _ => return false,
            }
            count += 1;
        }
        if count != request.commitments.len() || count < 2 || manual.is_none() {
            return false;
        }
        // One manual and one forced close use independent physical books.
        if count == 2 && forced.is_some() && manual != forced {
            return true;
        }
        // The caller checks each position and raw collateral on every mask,
        // including several orders reducing the same physical position.
        self.shared_close_rights()
    }

    pub(super) fn pooled_depth_maintenance(&self, order: &NativeOrderV1) -> bool {
        self.shared_close_rights() && self.pooled_side_mandate(order).is_some()
    }

    // Only the explicit book identifies the taker pass. A quote can
    // still name either role and modeled bars have separate fee clocks.
    pub(super) fn pooled_depth_gtc(&self, order: &NativeOrderV1) -> bool {
        order.place.reduce_only
            && order.place.tif == OrderTimeInForceV1::Gtc
            && matches!(order.place.style, OrderStyleV1::Limit { .. })
            && matches!(order.place.demand, OrderDemandV1::Lots(_))
            && self
                .order_execution
                .as_ref()
                .is_some_and(|s| s.liquidity.is_some())
            && self.shared_close_rights()
    }

    // Same-position and multi-wallet reductions require a linear hedge
    // pool with no tier or haircut discontinuity. Keep bar models separate.
    fn shared_close_rights(&self) -> bool {
        let Some(state) = &self.order_execution else {
            return false;
        };
        let Some(request) = state.risk.as_deref() else {
            return false;
        };
        let scopes = self.hedge_scopes().count();
        let accounts = self.account.plan.accounts.len();
        let delayed_pair = state.profile.submit_latency_ns > 0 && accounts == 2 && scopes == 2;
        // A single trader can share the quote pool with cash donors.
        // Their collateral never creates additional executable lots.
        let immediate = state.profile.submit_latency_ns == 0
            && (2..=3).contains(&accounts)
            && scopes == 1
            && state.liquidity.is_none()
            && state
                .business_plan
                .as_ref()
                .is_none_or(|plan| plan.responses.is_empty());
        (delayed_pair || immediate)
            && self.account.plan.currencies.len() == 1
            && state
                .liquidity
                .as_ref()
                .is_none_or(|book| !book.spec().fidelity.is_bar_model())
            && request.profiles.iter().all(|profile| {
                matches!(profile.method, RiskMethodV1::CrossGross(_))
                    && matches!(profile.collateral.as_slice(), [schedule]
                        if matches!(schedule.tiers.as_slice(), [tier] if tier.factor == 1.0))
            })
    }

    fn pending_order_risk(
        &self,
        request: &mut RiskRequestV1,
        excluded_order_id: Option<u64>,
        operations: &[FinancialOperationV1],
        live_derivative_credit_only: bool,
        applied_borrow: Option<&FinancialOperationV1>,
        in_scope: impl Fn(quantbt_domain::ids::AccountId) -> bool,
    ) -> FinancialResult<(Vec<ReduceOnlyCompletion>, bool)> {
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "order risk requires configured orders",
            ))?;
        let at = request.frame.as_of;
        // Actual candidate operations have already been checked at their
        // posting frontier. Stage the sibling completions at that same clock.
        let packet_at = excluded_order_id
            .and(operations.first())
            .map_or(at, |op| op.available_at);
        let mut used_ids = BTreeSet::new();
        for operation in operations {
            used_ids.insert(operation.operation_id);
            used_ids.insert(operation.source_event_id);
        }
        let mut next_id = orders.next_operation;
        let mut reductions = Vec::new();
        let mut repriced_pending = false;
        // Logical no-ops still consume slots, although they have no mask bit.
        let mut clipped = Vec::new();
        let mut logical_commitments = usize::from(excluded_order_id.is_some());
        for handle in orders.indexes.active_priority_iter() {
            let pending = orders
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput("stale order risk index"))?;
            if Some(pending.place.order_id) == excluded_order_id
                || !pending.lifecycle.lifecycle().is_working()
                || pending.lifecycle.quantities().working == 0
                || !in_scope(pending.place.account)
            {
                continue;
            }
            // Reserve a commitment slot for the candidate as well.
            if logical_commitments >= RISK_MAX_COMMITMENTS_V1 {
                return invalid("order risk completion envelope exceeds eight packets");
            }
            logical_commitments += 1;
            let binding = self.effective_order_binding(pending)?;
            let derivative_credit = if pending.place.tif == OrderTimeInForceV1::Gtc {
                self.okx_derivative_credit_order(pending)?
            } else {
                None
            };
            let derivative_borrow = if let Some(key) = derivative_credit {
                // A working order owns its reservation. An admission envelope
                // only admits its credit-backed completion with live terms.
                // Readback still exposes the unavailable completion and its
                // reserve. The actual fill separately checks its own draw.
                let draw = self.working_derivative_credit(pending, key, at, &[])?;
                let interest = if draw == 0 {
                    0
                } else if self.derivative_credit_limit(key, at)?.is_some() {
                    self.projected_derivative_credit_interest(key, at, applied_borrow)?
                } else if live_derivative_credit_only {
                    continue;
                } else {
                    0
                };
                Some((key.1, draw, interest))
            } else {
                None
            };
            let credit_book = orders.liquidity.is_some() && derivative_credit.is_some();
            // An arriving revision can still take. A retained GTC, including
            // the remainder after a partial sweep, can only fill on a print.
            let gtc_book = credit_book || self.pooled_depth_gtc(pending);
            let resting_book =
                gtc_book && !orders.liquidity_arrivals.contains(&pending.place.order_id);
            let role = if pending.place.post_only || resting_book {
                OrderLiquidityRoleV1::Maker
            } else if let Some(role) = self.modeled_immediate_fee_role(pending, at) {
                role
            } else if gtc_book
                || binding.maker_fees == binding.taker_fees
                || (orders.liquidity.is_some() && self.pooled_depth_maintenance(pending))
            {
                OrderLiquidityRoleV1::Taker
            } else {
                return invalid("pending order risk completion has ambiguous fee role");
            };
            let requested_lots = self.demand_lots(
                pending,
                pending.reserve_price_ticks,
                role,
                binding.maximum_lots,
            )?;
            let lots = if pending.place.reduce_only {
                let capped = self.demand_lots(
                    pending,
                    pending.reserve_price_ticks,
                    role,
                    self.reducible_order_lots(pending)?,
                )?;
                if let OrderInstrumentKindV1::Position { instrument } = binding.kind {
                    let position = position_key_v1(
                        pending.place.account,
                        instrument,
                        self.hedge_order_side(pending.place.order_id)?,
                    )?;
                    if capped != requested_lots {
                        // The real order keeps its leaves. Only the preview is clipped.
                        // A zero cap consumes a logical slot but has no mask bit.
                        clipped.push((position, pending.place.order_id));
                        if capped == 0 {
                            continue;
                        }
                    }
                    reductions.push(ReduceOnlyCompletion {
                        bit: 1 << request.commitments.len(),
                        position,
                    });
                } else if capped != requested_lots {
                    // Spot symbols may spend the same base wallet.
                    return invalid(
                        "pending reduce-only completion requires path-dependent sizing",
                    );
                }
                capped
            } else {
                requested_lots
            };
            let lots = match self.pending_completion(pending, &binding, role, lots)? {
                PendingCompletion::ExecutablePacket { lots } => lots,
                PendingCompletion::NoOpAtReservePrice => continue,
            };
            let witness = self.order_risk_completion_witness(pending, &binding, role, lots)?;
            repriced_pending |= witness.price_ticks != pending.reserve_price_ticks;
            while used_ids.contains(&next_id)
                || self.account.applied.contains_key(&next_id)
                || self
                    .account
                    .source_applied
                    .range((next_id, 0)..=(next_id, u32::MAX))
                    .next()
                    .is_some()
            {
                next_id = next_id.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
            }
            if !((1_u64 << 61)..(1_u64 << 62)).contains(&next_id) {
                return Err(FinancialErrorV1::Capacity);
            }
            let mut operation = witness.preview_operation(
                &binding,
                role,
                &self.account.plan,
                pending.place.account,
                lots.checked_mul(i64::from(pending.place.side))
                    .ok_or(FinancialErrorV1::Overflow)?,
                next_id,
                packet_at,
            )?;
            self.bind_order_position_fill(pending, &mut operation)?;
            used_ids.insert(next_id);
            operation.reservation = pending.reservation_id.map(|id| ReservationUseV1 {
                id,
                required_remainder: Vec::new(),
            });
            self.validate_financial_dependency(&operation)?;
            let mut packet = Vec::new();
            let borrow = if let Some(base) = self.order_quota_base(pending)?
                && self.uses_okx_order_quota((pending.place.account, base))
            {
                let owned = self.order_quota_owned(pending, base)?;
                let draw = lots.saturating_sub(owned);
                (draw > 0).then_some((base, draw, 0))
            } else {
                derivative_borrow
            };
            if let Some((base, draw, interest)) = borrow {
                let mut identity = || -> FinancialResult<u64> {
                    loop {
                        next_id = next_id.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
                        if next_id >= (1_u64 << 62) {
                            return Err(FinancialErrorV1::Capacity);
                        }
                        if !self.account.applied.contains_key(&next_id)
                            && self
                                .account
                                .source_applied
                                .range((next_id, 0)..=(next_id, u32::MAX))
                                .next()
                                .is_none()
                            && used_ids.insert(next_id)
                        {
                            return Ok(next_id);
                        }
                    }
                };
                let mut stage = |kind| -> FinancialResult<()> {
                    let id = identity()?;
                    packet.push(FinancialOperationV1 {
                        operation_id: id,
                        source_event_id: id,
                        kind,
                        reservation: None,
                        fees: Vec::new(),
                        ..operation.clone()
                    });
                    Ok(())
                };
                if let Some(id) = pending.reservation_id {
                    stage(FinancialOperationKindV1::Release { id })?;
                }
                if interest > 0 {
                    stage(FinancialOperationKindV1::AccrueInterest {
                        account: pending.place.account,
                        amount: ResourceAmountV1 {
                            currency: base,
                            count: interest,
                        },
                    })?;
                }
                if draw > 0 {
                    stage(FinancialOperationKindV1::Borrow {
                        account: pending.place.account,
                        amount: ResourceAmountV1 {
                            currency: base,
                            count: draw,
                        },
                    })?;
                }
                operation.reservation = None;
                // The projected fill must follow its released reserve and loan.
                let id = identity()?;
                operation.operation_id = id;
                operation.source_event_id = id;
            }
            packet.push(operation);
            request.commitments.push(RiskCommitmentV1 {
                commitment_id: pending.place.order_id,
                account: pending.place.account,
                operations: packet,
                // The exact fill is valued in every subset. Do not also invent
                // an order margin charge from notional or a reservation amount.
                initial_charge: 0.0,
                maintenance_charge: 0.0,
            });
        }
        // A cap is invariant across all subsets only if no other packet
        // can alter this position. Include later siblings and the candidate,
        // which is not yet in commitments. Check even an initially zero cap.
        for (position, id) in clipped {
            let others = request
                .commitments
                .iter()
                .filter(|packet| packet.commitment_id != id)
                .flat_map(|packet| &packet.operations);
            for op in operations.iter().chain(others) {
                if let Some((account, instrument, side, ..)) = op.kind.position_fill()
                    && position_key_v1(account, instrument, side)? == position
                {
                    return invalid(
                        "pending reduce-only completion requires path-dependent sizing",
                    );
                }
            }
        }
        Ok((reductions, repriced_pending))
    }

    pub(in crate::account::carry) fn venue_borrow_allowed(
        &self,
        account: quantbt_domain::ids::AccountId,
        at: i64,
        operations: &[FinancialOperationV1],
    ) -> FinancialResult<bool> {
        let Some(template) = self
            .order_execution
            .as_ref()
            .and_then(|state| state.risk.as_deref())
            .filter(|risk| {
                risk.profiles.iter().any(|profile| {
                    profile.method.is_binance_account() || profile.method.is_okx_account()
                })
            })
        else {
            return Ok(true);
        };
        let mut request = self.current_order_risk_request(template, at)?;
        let (reductions, _) = self.pending_order_risk(
            &mut request,
            None,
            operations,
            false,
            operations.last(),
            |owner| owner == account,
        )?;
        let mut fork = self.account.fork_checkpoint()?;
        fork.apply(
            operations,
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )?;
        let report = assess_risk_with_working_quota(
            &fork,
            &request,
            &self.liquidity_ladder_for(&fork)?,
            None,
            Some(0),
        )?;
        if check_reduce_only_completions(&report, &reductions, |_| false).is_err() {
            return Ok(false);
        }
        let money = MoneyUnitsV1::new(&self.account.plan, &request.frame)?;
        Ok(report.completion_paths.iter().all(|path| {
            path.snapshot.as_ref().is_some_and(|value| {
                value
                    .units
                    .iter()
                    .filter(|unit| unit.account == account)
                    .all(|unit| {
                        !unit.flags.unavailable
                            && !unit.flags.currency_shortfall
                            && !money.has_deficit(unit)
                            && !binance_reduce_only(unit)
                    })
            })
        }))
    }
}

fn binance_reduce_only(unit: &RiskUnitReportV1) -> bool {
    let binance = matches!(&unit.method, Some(RiskMethodV1::BinanceAccount(_)))
        || matches!(&unit.method, Some(RiskMethodV1::VenueLinear(policy))
            if matches!(policy.rules, RiskVenueLinearRulesV1::Binance(_)));
    binance
        && unit
            .maintenance_margin
            .zip(unit.eligible_collateral)
            .is_some_and(|(margin, equity)| margin > 0.0 && equity <= 1.2 * margin)
}

fn invalid<T>(message: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(message))
}

mod binance_takeover;
mod capital_resources;
pub use capital_resources::{CapitalResourceSnapshotV1, CapitalWorkingOrderResourceV1};
mod completion;
mod live_v2;
mod maintenance;
mod maintenance_ingress;
mod money_units;
mod observations;
mod okx_liquidation;
mod okx_liquidation_ingress;
mod pending;
mod policy;
mod pool_admission;
mod price;
mod request;
mod witness;

use completion::{ReduceOnlyCompletion, check_reduce_only_completions, completion};
pub(in crate::account::carry) use maintenance_ingress::validate_maintenance_ingress;
pub(super) use money_units::MoneyUnitsV1;
use pending::PendingCompletion;
use policy::{check_transition, strict_close};
pub(super) use price::risk_price_rejection;
use request::{
    candidate_account, candidate_depth_account, candidate_operations, order_risk_request,
};
use witness::OrderRiskCompletionWitness;

#[cfg(test)]
mod test_support;

#[cfg(test)]
#[path = "risk_tests.rs"]
mod tests;

#[cfg(test)]
mod observation_tests;

#[cfg(test)]
mod pending_tests;

#[cfg(test)]
mod pending_classification_tests;

#[cfg(test)]
mod price_tests;

#[cfg(test)]
mod price_lifecycle_tests;

#[cfg(test)]
mod fee_witness_tests;
