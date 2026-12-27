//! Independent risk observations and executable IOC depth on the modeled BAR agenda.

use super::{
    depth_fills::{DepthDebit, DepthFillPolicy},
    modeled_path_suffix::Source,
    scheduling::ModeledProtectionCommandPhase,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, lifecycle_v1::PendingActionV1, liquidity_v1::BookLevelV1},
    session::causal_clock::ActorV1,
};

const RISK: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_ACTIVE_MAINTENANCE_SOURCE");
const EXPOSURE: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_MAINTENANCE_PENDING_EXPOSURE");

pub(super) fn pending_gtc_edit(order: &NativeOrderV1) -> bool {
    order.place.tif == OrderTimeInForceV1::Gtc
        && matches!(order.place.style, OrderStyleV1::Limit { .. })
        && matches!(
            order.lifecycle.pending_action(),
            Some(PendingActionV1::Amend(_) | PendingActionV1::Cancel(_))
        )
}

impl CarrySessionV1 {
    pub(super) fn modeled_maintenance_enabled(&self) -> bool {
        self.order_execution
            .as_ref()
            .and_then(|order| order.liquidity.as_ref())
            .is_some_and(|book| book.spec().fidelity.has_modeled_maintenance())
    }

    pub(in crate::account::carry) fn defer_modeled_risk_input(&self, event: &CarryEventV1) -> bool {
        self.modeled_maintenance_enabled()
            && self
                .modeled_path_suffix_bounds()
                .is_some_and(|(open, end)| (open..end).contains(&event.available_at))
            && matches!(
                event.action,
                CarryActionV1::MarkObservation { .. }
                    | CarryActionV1::FxObservation { .. }
                    | CarryActionV1::FundingEntitlement { .. }
                    | CarryActionV1::FundingEntitlementBySide { .. }
                    | CarryActionV1::FundingPayment { .. }
                    | CarryActionV1::FundingCorrection { .. }
                    | CarryActionV1::Order(
                        OrderActionV1::MaintenanceCheck(_)
                            | OrderActionV1::MaintenanceCheckBySide { .. }
                            | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. }
                            | OrderActionV1::Opportunity(_)
                    )
            )
    }

    pub(super) fn modeled_risk_input(
        &self,
        source: &Source,
        id: u64,
    ) -> FinancialResult<&CarryEventV1> {
        let row = self.economic.get(&id).ok_or(RISK)?;
        if !self.defer_modeled_risk_input(row)
            || !(source.open_at..source.close_at).contains(&row.available_at)
            || !self
                .clock
                .registered_dispatch_v1(id)
                .is_some_and(|(_, serial)| serial.is_some())
        {
            return Err(RISK);
        }
        Ok(row)
    }

    pub(super) fn execute_modeled_risk_observation(
        &mut self,
        source: &Source,
        source_event: u64,
    ) -> FinancialResult<()> {
        let point = self.modeled_risk_input(source, source_event)?.clone();
        if !matches!(
            point.action,
            CarryActionV1::MarkObservation { .. } | CarryActionV1::FxObservation { .. }
        ) {
            return Err(RISK);
        }
        // Install the independent price at this cursor, retaining its exact
        // source clocks and validity. Older trades used the earlier frame.
        self.process_staged(&point, None)
    }

    fn modeled_maintenance_terms(
        &self,
        source: &Source,
        source_event: u64,
    ) -> FinancialResult<(&CarryEventV1, &OrderMaintenanceCheckV1)> {
        let event = self.modeled_risk_input(source, source_event)?;
        let CarryActionV1::Order(action) = &event.action else {
            return Err(RISK);
        };
        Ok((event, action.maintenance_authority().ok_or(RISK)?))
    }

    pub(super) fn modeled_maintenance_detection_id(&self, arrival: &CarryEventV1) -> Option<u64> {
        arrival.causes.iter().copied().find(|id| {
            self.economic.get(id).is_some_and(|row| {
                matches!(&row.action, CarryActionV1::Order(action) if action.maintenance_authority().is_some())
            })
        })
    }

    fn declared_cross_minute_detection(&self, detection: u64) -> bool {
        self.economic.get(&detection).is_some_and(|row| {
            matches!(
                row.action,
                CarryActionV1::Order(OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. })
            )
        })
    }

    pub(super) fn modeled_maintenance_is_detection(&self, detection: u64) -> bool {
        self.declared_cross_minute_detection(detection)
            || self.economic.values().any(|row| {
                matches!(
                    row.action,
                    CarryActionV1::Order(OrderActionV1::MaintenanceCheck(_))
                ) && self.modeled_maintenance_detection_id(row) == Some(detection)
            })
    }

    pub(super) fn modeled_maintenance_breached(
        &self,
        agenda: u64,
        detection: u64,
    ) -> FinancialResult<bool> {
        let across_close = self.declared_cross_minute_detection(detection);
        let arrival_close = self.economic.get(&agenda).ok_or(RISK)?.available_at;
        let mut witnessed = None;
        for row in self.economic.values() {
            if let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                agenda: owner,
                action:
                    ModeledBarProtectionActionV1::MaintenanceDetection {
                        source_event,
                        breached,
                    },
                failed: false,
                ..
            }) = &row.action
                && (if across_close {
                    row.available_at < arrival_close
                } else {
                    *owner == agenda
                })
                && *source_event == detection
                && self
                    .clock
                    .registered_dispatch_v1(row.event_id)
                    .is_some_and(|(_, serial)| serial.is_some())
                && witnessed.replace(*breached).is_some()
            {
                return Err(RISK);
            }
        }
        witnessed.ok_or(RISK)
    }

    pub(super) fn modeled_maintenance_quote(
        &self,
        source: &Source,
        source_event: u64,
    ) -> FinancialResult<Option<(&CarryEventV1, &OrderOpportunityV1)>> {
        let (mandate, authority) = self.modeled_maintenance_terms(source, source_event)?;
        let mut quote = None;
        for cause in &mandate.causes {
            let row = self.economic.get(cause).ok_or(RISK)?;
            let CarryActionV1::Order(OrderActionV1::Opportunity(opportunity)) = &row.action else {
                continue;
            };
            let row = self.modeled_risk_input(source, *cause)?;
            if quote.is_some()
                || opportunity.symbol != authority.symbol
                || opportunity.role != OrderLiquidityRoleV1::Taker
                || row.received_at > mandate.available_at
                || mandate
                    .available_at
                    .checked_sub(row.economic_at)
                    .is_none_or(|age| !(0..=opportunity.maximum_age_ns).contains(&age))
            {
                return Err(RISK);
            }
            quote = Some((row, opportunity));
        }
        Ok(quote)
    }

    pub(super) fn modeled_maintenance_quote_remaining(
        &self,
        mandate: &CarryEventV1,
        quote_event: u64,
        quote: &OrderOpportunityV1,
    ) -> FinancialResult<i64> {
        if mandate.microstep == 0 {
            return Ok(quote.lots);
        }
        let mut remaining = quote.lots;
        for visit in self.economic.values() {
            let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                action:
                    ModeledBarProtectionActionV1::MaintenanceMatch {
                        source_event,
                        order_id,
                    },
                failed: false,
                ..
            }) = &visit.action
            else {
                continue;
            };
            let earlier = self.economic.get(source_event).ok_or(RISK)?;
            if earlier.available_at != mandate.available_at
                || !(1..mandate.microstep).contains(&earlier.microstep)
                || !earlier.causes.contains(&quote_event)
                || !self
                    .clock
                    .registered_dispatch_v1(visit.event_id)
                    .is_some_and(|(_, serial)| serial.is_some())
            {
                continue;
            }
            // A skipped mandate's numeric order ID can never claim depth.
            // Only fills from its own dispatched maintenance match debit it.
            let (_, order) = self.order_snapshot(*order_id)?;
            let consumed = i64::try_from(order.lifecycle.quantities().filled).map_err(|_| RISK)?;
            remaining = remaining
                .checked_sub(consumed)
                .filter(|lots| *lots >= 0)
                .ok_or(RISK)?;
        }
        Ok(remaining)
    }

    pub(super) fn validate_modeled_maintenance_action(
        &self,
        source: &Source,
        action: &ModeledBarProtectionActionV1,
    ) -> FinancialResult<()> {
        use ModeledBarProtectionActionV1::{MaintenanceMatch, MaintenanceOrder};
        let source_event = match action {
            MaintenanceOrder { source_event, .. } | MaintenanceMatch { source_event, .. } => {
                *source_event
            }
            _ => return Err(RISK),
        };
        let (_, authority) = self.modeled_maintenance_terms(source, source_event)?;
        self.modeled_maintenance_quote(source, source_event)?;
        match action {
            MaintenanceOrder { command, .. }
                if command.command_id == authority.command_id
                    && matches!(&command.kind, OrderCommandKindV1::Place(place)
                        if place.order_id == authority.order_id && place.task_id == authority.task_id
                            && place.account == authority.account && place.symbol == authority.symbol
                            && place.revision_id == 0 && place.reduce_only && !place.post_only
                            && place.tif == OrderTimeInForceV1::Ioc
                            && matches!(place.demand, OrderDemandV1::Lots(lots) if (1..=authority.maximum_lots).contains(&lots))
                            && place.style == (OrderStyleV1::Limit { price_ticks: authority.limit_ticks })) =>
            {
                Ok(())
            }
            MaintenanceMatch { order_id, .. } if *order_id == authority.order_id => Ok(()),
            _ => Err(RISK),
        }
    }

    /// At a breach, retire the campaign protection and the standing GTCs on
    /// this physical position before submitting its reduction.
    pub(super) fn stage_modeled_maintenance_point(
        &mut self,
        event: &CarryEventV1,
        source: &Source,
        source_event: u64,
        phase: ModeledProtectionCommandPhase,
    ) -> FinancialResult<bool> {
        let (mandate, authority) = self.modeled_maintenance_terms(source, source_event)?;
        let authority = authority.clone();
        let markets = self.modeled_cross_markets();
        let joint = markets.is_some();
        let assessment_at = if joint {
            mandate.available_at
        } else {
            source.close_at
        };
        if markets.map_or(authority.symbol != phase.symbol, |markets| {
            !markets.symbols().any(|symbol| symbol == authority.symbol)
        }) {
            return Err(RISK);
        }
        let orders = self.order_execution.as_ref().ok_or(RISK)?;
        if let Some(markets) = markets
            && !markets.symbols().skip(1).all(|symbol| {
                orders.orders.iter().any(|(_, order)| {
                    order.place.symbol == symbol
                        && !order.place.reduce_only
                        && markets.trades(order.place.account, self.account.plan.accounts[0])
                        && order.lifecycle.quantities().filled > 0
                })
            })
        {
            return Err(FinancialErrorV1::InvalidInput(
                "MODELED_BAR_CROSS_MARKET_HEDGE_NOT_FILLED",
            ));
        }
        if let Some(detection) = self.modeled_maintenance_detection_id(mandate)
            && !self.modeled_maintenance_breached(phase.agenda, detection)?
        {
            return Ok(false);
        }
        if self.modeled_maintenance_is_detection(source_event) {
            let breached = self
                .modeled_maintenance_proposal(&authority, assessment_at, source.close_at)?
                .is_some();
            self.schedule_order_actions(
                ActorV1::Exchange,
                event.event_id,
                vec![(
                    phase.visit(ModeledBarProtectionActionV1::MaintenanceDetection {
                        source_event,
                        breached,
                    }),
                    phase.times,
                )],
            )?;
            return Ok(true);
        }
        if let Some((quote_event, quote)) = self.modeled_maintenance_quote(source, source_event)?
            && mandate.microstep != 0
            && self.modeled_maintenance_quote_remaining(mandate, quote_event.event_id, quote)? == 0
        {
            return Ok(false);
        }
        // Earlier modeled touches are already posted on the sealed ledger at
        // close. Only the mark/FX visited by this cursor are installed, and
        // the finite contract requires the cited observations to cover close.
        let Some(place) =
            self.modeled_maintenance_proposal(&authority, assessment_at, source.close_at)?
        else {
            return Ok(false);
        };
        if joint
            && self
                .modeled_maintenance_proposal(&authority, source.close_at, source.close_at)?
                .is_none()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "MODELED_BAR_CROSS_MARKET_PRICE_COVERAGE",
            ));
        }
        let orders = self.order_execution.as_ref().ok_or(RISK)?;
        let side = self.hedge_order_side(authority.order_id)?;
        let mut policy_id = None;
        for (&id, owner) in &orders.algorithms {
            let template = &owner.spec().template;
            if template.account == authority.account
                && template.symbol == authority.symbol
                && self.hedge_order_side(template.order_id)? == side
                && policy_id.replace(id).is_some()
            {
                return Err(RISK);
            }
        }
        if orders.commands.contains_key(&authority.command_id)
            || orders.aliases.resolve(authority.order_id as i64).is_some()
            || orders
                .orders
                .iter()
                .any(|(_, row)| row.place.task_id == authority.task_id)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let mut cancellations = Vec::new();
        for (_, order) in orders.orders.iter() {
            if order.place.account == authority.account
                && order.place.symbol == authority.symbol
                && (order.lifecycle.lifecycle().is_working()
                    || order.lifecycle.pending_action().is_some())
            {
                if self.hedge_order_side(order.place.order_id)? != side
                    || self.unadmitted_placement(order)
                {
                    continue;
                }
                let owned = policy_id
                    .and_then(|id| orders.algorithms.get(&id))
                    .is_some_and(|owner| owner.owns_order(order.place.order_id));
                let standing_limit = order.place.tif == OrderTimeInForceV1::Gtc
                    && matches!(order.place.style, OrderStyleV1::Limit { .. });
                // A pending edit cannot add exposure after the venue retires
                // its target. Keep its identity for the later command response.
                // A placement still in transit was left for its own cursor above.
                if (!owned && !standing_limit)
                    || (order.lifecycle.pending_action().is_some() && !pending_gtc_edit(order))
                {
                    return Err(EXPOSURE);
                }
                if order.lifecycle.lifecycle().is_working() {
                    cancellations.push((order.sequence, order.place.order_id));
                }
            }
        }
        // A canceled order keeps its retained slot. Check room for the IOC
        // before retiring working protection.
        orders.check_submission_capacity(1, 1)?;
        cancellations.sort_unstable();
        for (_, order_id) in cancellations {
            self.terminate_order(event, order_id, "MODELED_BAR_MAINTENANCE_CANCEL")?;
        }
        self.reconcile_modeled_protection_reports(event)?;
        if let Some(policy_id) = policy_id {
            self.order_execution
                .as_mut()
                .and_then(|orders| orders.algorithms.get_mut(&policy_id))
                .ok_or(RISK)?
                .stop_for_modeled_maintenance(event.available_at)?;
        }

        let command = OrderCommandV1 {
            command_id: authority.command_id,
            kind: OrderCommandKindV1::Place(place),
        };
        let orders = self.order_execution.as_ref().ok_or(RISK)?;
        let prepared =
            orders.prepare_submissions(std::slice::from_ref(&command), event.available_at)?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![
                (
                    phase.visit(ModeledBarProtectionActionV1::MaintenanceOrder {
                        source_event,
                        command,
                    }),
                    phase.times,
                ),
                (
                    phase.visit(ModeledBarProtectionActionV1::MaintenanceMatch {
                        source_event,
                        order_id: authority.order_id,
                    }),
                    phase.times,
                ),
                (
                    phase.visit(ModeledBarProtectionActionV1::Continue),
                    phase.times,
                ),
            ],
        )?;
        self.order_execution
            .as_mut()
            .ok_or(RISK)?
            .commit_submissions(prepared)?;
        Ok(true)
    }

    pub(super) fn match_modeled_maintenance_point(
        &mut self,
        event: &CarryEventV1,
        source: &Source,
        source_event: u64,
        order_id: u64,
    ) -> FinancialResult<()> {
        let (mandate, authority) = self.modeled_maintenance_terms(source, source_event)?;
        if authority.order_id != order_id {
            return Err(RISK);
        }
        let (handle, order) = self.order_snapshot(order_id)?;
        if !order.lifecycle.lifecycle().is_working() {
            return Ok(());
        }
        let quote = self.modeled_maintenance_quote(source, source_event)?;
        let level = if let Some((quote_event, quote)) = quote {
            let price_eligible = if order.place.side == 1 {
                quote.price_ticks <= authority.limit_ticks
            } else {
                quote.price_ticks >= authority.limit_ticks
            };
            let lots =
                self.modeled_maintenance_quote_remaining(mandate, quote_event.event_id, quote)?;
            (quote.side == order.place.side && price_eligible && lots > 0).then_some(BookLevelV1 {
                side: -quote.side,
                price_ticks: quote.price_ticks,
                lots,
            })
        } else {
            None
        };
        self.fill_depth_order_with_remainder(
            event,
            handle,
            order,
            level.as_slice(),
            OrderLiquidityRoleV1::Taker,
            DepthFillPolicy {
                debit: DepthDebit::None,
                cancel_remainder: None,
            },
        )?;
        Ok(())
    }
}
