//! Immediate native maintenance authority over one explicitly owned position.
use super::{
    super::{
        metadata::event_times, modeled_path_maintenance::pending_gtc_edit,
        scheduling::SubmissionActor,
    },
    invalid,
    policy::tolerance,
    pool_admission::{find_pool, pool_id},
};
use crate::{
    account::{
        carry::{CarryActionV1, CarryEventV1, CarrySessionV1, CommandWorkOriginV1},
        native_currency::{
            FinancialAdmissionV1, FinancialErrorV1, FinancialProductV1, FinancialResult,
            PositionSideV1,
        },
        risk::{RiskMethodV1, assess_risk_on_modeled_bar, assess_risk_with_working_quota},
    },
    orders::{
        execution_v1::*,
        lifecycle_v1::{LifecycleV1, PendingActionV1},
    },
    session::causal_clock::ActorV1,
};

impl CarrySessionV1 {
    // A client PLACE is registered at dispatch, before it acquires any
    // inventory or collateral. Its own arrival still runs admission against
    // the then-current book. Never let a competing mandate bypass the lock.
    pub(in crate::account::carry::orders) fn unadmitted_placement(
        &self,
        order: &NativeOrderV1,
    ) -> bool {
        let Some(PendingActionV1::Submit(id)) = order.lifecycle.pending_action() else {
            return false;
        };
        order.lifecycle.lifecycle() == LifecycleV1::Submitted
            && order.reservation_id.is_none()
            && order.actual_fill_lots == 0
            && !(order.place.reduce_only && order.place.tif == OrderTimeInForceV1::Ioc
                && self.economic.values().any(|source| matches!(
                    &source.action, CarryActionV1::Order(action)
                    if action.maintenance_authority().is_some_and(|check| check.command_id == id.0)
                )))
    }

    fn maintenance_place(
        &self,
        authority: &OrderMaintenanceCheckV1,
        position_side: PositionSideV1,
        at: i64,
        modeled_seal: Option<i64>,
        before_venue_cancel: bool,
    ) -> FinancialResult<Option<OrderPlaceV1>> {
        if self.mode != FinancialAdmissionV1::ModelProposal || !self.live_order_risk_v2() {
            return invalid("maintenance IOC requires live modeled gross order risk");
        }
        let orders = self
            .order_execution
            .as_ref()
            .expect("live order risk owns a session");
        let binding =
            orders
                .bindings
                .get(&authority.symbol)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "unknown maintenance IOC symbol",
                ))?;
        let OrderInstrumentKindV1::Position { instrument } = binding.kind else {
            return invalid("maintenance IOC requires a native position");
        };
        let risk = orders.risk.as_ref().ok_or(FinancialErrorV1::InvalidInput(
            "maintenance IOC requires configured risk",
        ))?;
        let owner = risk
            .profiles
            .iter()
            .find(|p| p.account == authority.account);
        let okx = owner.is_some_and(|p| p.method.is_okx_options());
        let binance = owner.is_some_and(|p| p.method.is_binance_account());
        let product = self.account.plan.instruments[instrument.0 as usize].product;
        if !(product == FinancialProductV1::Linear
            || (okx && product == FinancialProductV1::Premium && modeled_seal.is_none())
            || (binance && product == FinancialProductV1::Inverse && modeled_seal.is_none()))
        {
            return invalid("maintenance IOC requires a qualified derivative position");
        }
        if self.hedge_order_side(authority.order_id)? != position_side
            || (position_side == PositionSideV1::Net
                && self
                    .account
                    .has_hedge_position(authority.account, instrument)?)
        {
            return invalid("maintenance authority does not match the physical order side");
        }
        let lots = self
            .account
            .position(authority.account, instrument, position_side)?
            .lots;
        if lots == 0 {
            return Ok(None);
        }
        let mut free_lots = lots.checked_abs().ok_or(FinancialErrorV1::Overflow)?;
        if modeled_seal.is_none() && !before_venue_cancel {
            for (_, order) in orders.orders.iter().filter(|(_, order)| {
                order.place.order_id != authority.order_id
                    && order.place.account == authority.account
                    && orders
                        .bindings
                        .get(&order.place.symbol)
                        .is_some_and(|binding| {
                            binding.kind == (OrderInstrumentKindV1::Position { instrument })
                        })
                    && (order.lifecycle.lifecycle().is_working()
                        || (order.lifecycle.pending_action().is_some()
                            // A late edit cannot revive a terminal GTC or hold lots.
                            && !(matches!(order.lifecycle.lifecycle(), LifecycleV1::Terminal(_))
                                && pending_gtc_edit(order)
                                && (self.modeled_maintenance_enabled()
                                    || (order.place.reduce_only && self.shared_close_rights())))))
            }) {
                if self.hedge_order_side(order.place.order_id)? == position_side
                    && !self.unadmitted_placement(order)
                {
                    // A working GTC owns only its unfilled, accepted lots.
                    // A pending amendment or cancel has no effect until resolution.
                    if !order.place.reduce_only
                        || order.place.tif != OrderTimeInForceV1::Gtc
                        || order.place.symbol != authority.symbol
                        || i64::from(order.place.side) != -lots.signum()
                        || !matches!(order.place.demand, OrderDemandV1::Lots(_))
                        || !order.lifecycle.lifecycle().is_working()
                        || !self.shared_close_rights()
                    {
                        return Ok(None);
                    }
                    let held = i64::try_from(order.lifecycle.quantities().working)
                        .map_err(|_| FinancialErrorV1::Overflow)?;
                    if held >= free_lots {
                        return Ok(None);
                    }
                    free_lots -= held;
                }
            }
        }
        let margin_pool = pool_id(risk, authority.account);
        let delayed = orders.profile.submit_latency_ns > 0
            || orders
                .business_plan
                .as_ref()
                .is_some_and(|plan| !plan.responses.is_empty());
        if let Some(pool) = margin_pool.filter(|_| delayed) {
            let outstanding = self.economic.values().any(|source| {
                let CarryActionV1::Order(
                    OrderActionV1::MaintenanceCheck(other)
                    | OrderActionV1::MaintenanceCheckBySide {
                        authority: other, ..
                    },
                ) = &source.action
                else {
                    return false;
                };
                if source.available_at > at
                    || authority.order_id == other.order_id
                    || pool_id(risk, other.account) != Some(pool)
                {
                    return false;
                }
                orders
                    .aliases
                    .resolve(other.order_id as i64)
                    .and_then(|handle| orders.orders.get(handle))
                    .is_some_and(|order| {
                        order.lifecycle.lifecycle().is_working()
                            || order.lifecycle.pending_action().is_some()
                    })
            });
            if outstanding {
                return Ok(None);
            }
        }
        let mut request = self.current_order_risk_request(risk, at)?;
        if risk
            .profiles
            .iter()
            .any(|profile| profile.method.is_binance_account() || profile.method.is_okx_account())
        {
            self.pending_order_risk(
                &mut request,
                Some(authority.order_id),
                &[],
                false,
                None,
                |account| account == authority.account,
            )?;
        }
        let ladder = self.liquidity_ladder()?;
        let snapshot = if let Some(seal_at) = modeled_seal
            && self.account.last_available_at.is_some_and(|ts| ts > at)
        {
            assess_risk_on_modeled_bar(&self.account, &request, &ladder, seal_at)?
        } else {
            assess_risk_with_working_quota(&self.account, &request, &ladder, None, Some(0))?.actual
        };
        let physical = snapshot
            .units
            .iter()
            .find(|u| u.account == authority.account)
            .ok_or(FinancialErrorV1::UnknownAccount)?;
        let (eligible, maintenance, deficit) = match margin_pool {
            Some(id) => {
                let pool = find_pool(&snapshot, id)?;
                (
                    pool.eligible_collateral,
                    pool.maintenance_margin,
                    pool.maintenance_shortfall,
                )
            }
            None => (
                physical.eligible_collateral,
                physical.maintenance_margin,
                physical.maintenance_shortfall,
            ),
        };
        let (Some(eligible), Some(maintenance), Some(deficit)) = (eligible, maintenance, deficit)
        else {
            return Ok(None);
        };
        let breached = if physical
            .method
            .as_ref()
            .is_some_and(RiskMethodV1::is_binance_account)
        {
            maintenance > 0.0 && eligible <= 1.05 * maintenance
        } else if okx {
            maintenance > 0.0 && eligible <= maintenance
        } else {
            deficit > tolerance(eligible, maintenance)
        };
        if physical.flags.unavailable || !breached {
            return Ok(None);
        }
        let size = free_lots
            .min(authority.maximum_lots)
            .min(binding.maximum_lots);
        Ok(Some(OrderPlaceV1 {
            order_id: authority.order_id,
            task_id: authority.task_id,
            revision_id: 0,
            account: authority.account,
            symbol: authority.symbol,
            side: -(lots.signum() as i8),
            style: OrderStyleV1::Limit {
                price_ticks: authority.limit_ticks,
            },
            tif: OrderTimeInForceV1::Ioc,
            demand: OrderDemandV1::Lots(size),
            reduce_only: true,
            post_only: false,
        }))
    }

    pub(in crate::account::carry::orders) fn check_maintenance_ioc(
        &mut self,
        event: &CarryEventV1,
        authority: &OrderMaintenanceCheckV1,
    ) -> FinancialResult<()> {
        self.check_bound_maintenance_ioc(event, authority, PositionSideV1::Net)
    }

    pub(in crate::account::carry::orders) fn check_maintenance_ioc_by_side(
        &mut self,
        event: &CarryEventV1,
        authority: &OrderMaintenanceCheckV1,
        position_side: PositionSideV1,
    ) -> FinancialResult<()> {
        if position_side == PositionSideV1::Net {
            return invalid("physical-side maintenance requires Long or Short authority");
        }
        self.check_bound_maintenance_ioc(event, authority, position_side)
    }

    fn check_bound_maintenance_ioc(
        &mut self,
        event: &CarryEventV1,
        authority: &OrderMaintenanceCheckV1,
        position_side: PositionSideV1,
    ) -> FinancialResult<()> {
        let cancel_working = self.order_execution.as_ref()
            .and_then(|orders| orders.risk.as_ref())
            .is_some_and(|risk| risk.profiles.iter().any(|profile| {
                profile.account == authority.account
                    && profile.method.is_binance_account()
            }))
            && event.causes.iter().any(|cause| self.economic.get(cause).is_some_and(|source| {
                matches!(&source.action, CarryActionV1::Order(OrderActionV1::Opportunity(quote))
                    if quote.symbol == authority.symbol && quote.price_ticks == authority.limit_ticks)
            }));
        if cancel_working
            && !self
                .working_cross_margin_orders(authority.account)
                .is_empty()
        {
            if self
                .maintenance_place(authority, position_side, event.available_at, None, true)?
                .is_none()
            {
                return Ok(());
            }
            return self.schedule_order_actions(
                ActorV1::Native,
                event.event_id,
                vec![(
                    OrderActionV1::VenueMaintenanceCancelWorking {
                        source_event: event.event_id,
                    },
                    event_times(event),
                )],
            );
        }
        self.stage_maintenance_ioc(event, authority, position_side, ActorV1::Native)
    }

    fn working_cross_margin_orders(&self, account: quantbt_domain::ids::AccountId) -> Vec<u64> {
        let orders = self
            .order_execution
            .as_ref()
            .expect("maintenance has an order owner");
        orders
            .indexes
            .active_priority_iter()
            .filter_map(|handle| orders.orders.get(handle))
            .filter(|order| {
                order.place.account == account
                    && orders
                        .bindings
                        .get(&order.place.symbol)
                        .is_some_and(|binding| {
                            matches!(binding.kind, OrderInstrumentKindV1::Spot { .. })
                        })
            })
            .map(|order| order.place.order_id)
            .collect()
    }

    pub(in crate::account::carry::orders) fn venue_maintenance_cancel_working(
        &mut self,
        event: &CarryEventV1,
        source_event: u64,
    ) -> FinancialResult<()> {
        let source = self
            .economic
            .get(&source_event)
            .ok_or(FinancialErrorV1::InvalidInput(
                "venue cancellation requires its native maintenance decision",
            ))?;
        let (authority, side) = match &source.action {
            CarryActionV1::Order(OrderActionV1::MaintenanceCheck(authority)) => {
                (authority.clone(), PositionSideV1::Net)
            }
            CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide {
                authority,
                position_side,
            }) => (authority.clone(), *position_side),
            _ => return invalid("venue cancellation requires its native maintenance decision"),
        };
        // Exchange cancellation is effective before the next IOC admission.
        // Recheck the account if anything else changed at the frontier.
        if self
            .maintenance_place(&authority, side, event.available_at, None, true)?
            .is_none()
        {
            return Ok(());
        }
        for order in self.working_cross_margin_orders(authority.account) {
            self.terminate_order(event, order, "VENUE_MAINTENANCE_CANCEL_WORKING")?;
        }
        self.stage_maintenance_ioc(event, &authority, side, ActorV1::Exchange)
    }

    fn stage_maintenance_ioc(
        &mut self,
        event: &CarryEventV1,
        authority: &OrderMaintenanceCheckV1,
        position_side: PositionSideV1,
        by: ActorV1,
    ) -> FinancialResult<()> {
        let Some(place) =
            self.maintenance_place(authority, position_side, event.available_at, None, false)?
        else {
            return Ok(());
        };
        let orders = self
            .order_execution
            .as_ref()
            .expect("maintenance has an order owner");
        if orders.commands.contains_key(&authority.command_id)
            || orders.aliases.resolve(authority.order_id as i64).is_some()
            || orders
                .orders
                .iter()
                .any(|(_, order)| order.place.task_id == authority.task_id)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let command = OrderCommandV1 {
            command_id: authority.command_id,
            kind: OrderCommandKindV1::Place(place),
        };
        self.stage_actor_order_step(
            event.event_id,
            &[command],
            event.available_at,
            SubmissionActor {
                by,
                local: by == ActorV1::Exchange,
            },
            Vec::new(),
            CommandWorkOriginV1::Algorithm,
        )
    }

    // Only an authored, dispatched side mandate has this authority. An
    // ordinary manual IOC on the same side remains an independent order.
    pub(super) fn pooled_side_mandate(
        &self,
        order: &NativeOrderV1,
    ) -> Option<&OrderMaintenanceCheckV1> {
        let orders = self.order_execution.as_ref()?;
        if !order.place.reduce_only
            || order.place.tif != OrderTimeInForceV1::Ioc
            || ((orders.profile.submit_latency_ns == 0 || self.account.plan.accounts.len() != 2)
                && !self.shared_close_rights())
            || self.hedge_order_sides().is_none()
        {
            return None;
        }
        // Bind the originating placement, never the last edit command.
        self.economic.values().find_map(|source| {
            let CarryActionV1::Order(OrderActionV1::MaintenanceCheckBySide { authority, .. }) =
                &source.action
            else {
                return None;
            };
            if authority.order_id != order.place.order_id {
                return None;
            }
            let sent = orders.commands.get(&authority.command_id)?;
            (source.available_at == sent.requested_at
                && matches!(&sent.command.kind, OrderCommandKindV1::Place(place)
                    if place.order_id == authority.order_id))
            .then_some(authority)
        })
    }

    // A resting order may restore the pool in the execution microstep
    // after the exchange has accepted this IOC. Re-read committed books
    // before allocating even one lot, without changing the dispatched cap.
    pub(in crate::account::carry::orders) fn pooled_mandate_changed(
        &self,
        order: &NativeOrderV1,
        at: i64,
    ) -> FinancialResult<bool> {
        let Some(authority) = self.pooled_side_mandate(order) else {
            return Ok(false);
        };
        self.maintenance_changed(authority, &order.place, at)
    }

    fn maintenance_changed(
        &self,
        authority: &OrderMaintenanceCheckV1,
        place: &OrderPlaceV1,
        at: i64,
    ) -> FinancialResult<bool> {
        let side = self.hedge_order_side(authority.order_id)?;
        let mut bound = authority.clone();
        // A cancel can free more inventory after dispatch. Keep the original
        // IOC size in that case. Less free inventory invalidates the mandate.
        if side != PositionSideV1::Net && self.shared_close_rights() {
            let sent = self
                .order_execution
                .as_ref()
                .and_then(|orders| orders.commands.get(&authority.command_id));
            let Some(OrderCommandKindV1::Place(original)) = sent.map(|row| &row.command.kind)
            else {
                return Ok(true);
            };
            if original != place {
                return Ok(true);
            }
            if let OrderDemandV1::Lots(lots) = original.demand {
                bound.maximum_lots = bound.maximum_lots.min(lots);
            }
        }
        let actual = self.maintenance_place(&bound, side, at, None, false)?;
        Ok(actual.as_ref() != Some(place))
    }

    pub(in crate::account::carry::orders) fn maintenance_arrival_refusal(
        &self,
        event: &CarryEventV1,
        command: &OrderCommandV1,
    ) -> FinancialResult<Option<&'static str>> {
        let OrderCommandKindV1::Place(place) = &command.kind else {
            return Ok(None);
        };
        let Some(authority) = self.maintenance_source(event, command.command_id) else {
            return Ok(None);
        };
        Ok(self
            .maintenance_changed(authority, place, event.available_at)?
            .then_some("MAINTENANCE_MANDATE_CHANGED"))
    }

    pub(in crate::account::carry::orders) fn maintenance_source(
        &self,
        event: &CarryEventV1,
        command_id: u64,
    ) -> Option<&OrderMaintenanceCheckV1> {
        match &self.maintenance_source_event(event, command_id)?.action {
            CarryActionV1::Order(
                OrderActionV1::MaintenanceCheck(authority)
                | OrderActionV1::MaintenanceCheckBySide { authority, .. },
            ) => Some(authority),
            _ => None,
        }
    }

    pub(in crate::account::carry::orders) fn maintenance_quote(
        &self,
        event: &CarryEventV1,
        command_id: u64,
    ) -> Option<u64> {
        if self.modeled_bar_path_enabled() {
            return None;
        }
        let account = self.maintenance_source(event, command_id)?.account;
        let risk = self.order_execution.as_ref()?.risk.as_ref()?;
        if !risk.profiles.iter().any(|p| {
            p.account == account && (p.method.is_binance_account() || p.method.is_okx_options())
        }) {
            return None;
        }
        let source = self.maintenance_source_event(event, command_id)?;
        source
            .causes
            .iter()
            .find_map(|cause| match &self.economic.get(cause)?.action {
                CarryActionV1::Order(OrderActionV1::Opportunity(quote)) => Some(quote.liquidity_id),
                _ => None,
            })
    }

    fn maintenance_source_event(
        &self,
        event: &CarryEventV1,
        command_id: u64,
    ) -> Option<&CarryEventV1> {
        if let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
            action: ModeledBarProtectionActionV1::MaintenanceOrder { source_event, .. },
            ..
        }) = &event.action
        {
            let source = self.economic.get(source_event)?;
            return match &source.action {
                CarryActionV1::Order(
                    OrderActionV1::MaintenanceCheck(authority)
                    | OrderActionV1::MaintenanceCheckBySide { authority, .. },
                ) if authority.command_id == command_id => Some(source),
                _ => None,
            };
        }
        event.causes.iter().find_map(|id| {
            let cause = self.economic.get(id)?;
            let source =
                if let CarryActionV1::Order(OrderActionV1::VenueMaintenanceCancelWorking {
                    source_event,
                }) = &cause.action
                {
                    self.economic.get(source_event)?
                } else {
                    cause
                };
            match &source.action {
                CarryActionV1::Order(
                    OrderActionV1::MaintenanceCheck(authority)
                    | OrderActionV1::MaintenanceCheckBySide { authority, .. },
                ) if authority.command_id == command_id => Some(source),
                _ => None,
            }
        })
    }

    pub(in crate::account::carry::orders) fn modeled_maintenance_proposal(
        &self,
        authority: &OrderMaintenanceCheckV1,
        at: i64,
        seal_at: i64,
    ) -> FinancialResult<Option<OrderPlaceV1>> {
        self.maintenance_place(
            authority,
            self.hedge_order_side(authority.order_id)?,
            at,
            Some(seal_at),
            false,
        )
    }
}
