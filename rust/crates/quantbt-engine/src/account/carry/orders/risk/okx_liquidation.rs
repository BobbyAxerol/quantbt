//! Quote-bound modeled OKX liquidation on the existing order and account owners.
use super::{
    check_transition, invalid, money_units::MoneyUnitsV1,
    okx_liquidation_ingress::okx_liquidation_units, policy::tolerance,
};
use crate::{
    account::{
        carry::{CarryActionV1, CarryEventV1, CarrySessionV1, CommandWorkOriginV1},
        native_currency::{
            FinancialAdmissionV1, FinancialErrorV1, FinancialProductV1, FinancialResult,
            PositionSideV1,
        },
        risk::{RiskReportV1, RiskSnapshotV1, assess_risk_with_working_quota},
    },
    orders::execution_v1::*,
    session::causal_clock::ActorV1,
};
use quantbt_domain::ids::{AccountId, InstrumentId};

#[path = "okx_liquidation_search.rs"]
mod search;

type QuotedCommands = Vec<(OrderCommandV1, OrderOpportunityV1)>;

#[derive(Clone, Copy)]
struct OkxLiquidationGate {
    account: AccountId,
    before_headroom: f64,
    old_mm: f64,
    target: f64,
}

struct QuotedLeg {
    instrument: InstrumentId,
    quote: OrderOpportunityV1,
    maximum_lots: i64,
    minimum_lots: i64,
}

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn schedule_okx_liquidation(
        &mut self,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        self.schedule_order_actions(
            ActorV1::Native,
            event.event_id,
            vec![(
                OrderActionV1::OkxLiquidationExecutionV1 {
                    source_event: event.event_id,
                },
                super::super::metadata::event_times(event),
            )],
        )
    }

    pub(in crate::account::carry::orders) fn execute_okx_liquidation(
        &mut self,
        event: &CarryEventV1,
        source_event: u64,
    ) -> FinancialResult<()> {
        let source = self
            .economic
            .get(&source_event)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing OKX liquidation mandate",
            ))?;
        let (mandate, size_step) = match &source.action {
            CarryActionV1::Order(OrderActionV1::OkxLiquidationCheckV1(mandate)) => (mandate, None),
            CarryActionV1::Order(OrderActionV1::OkxLiquidationSearchV1(search)) => {
                (&search.mandate, Some(search.size_step))
            }
            _ => return invalid("missing OKX liquidation mandate"),
        };
        if self.mode != FinancialAdmissionV1::ModelProposal
            || !self.live_order_risk_v2()
            || source.available_at != event.available_at
            || !event.causes.contains(&source_event)
        {
            return invalid("OKX liquidation requires the immediate modeled frontier");
        }
        let mandate = mandate.clone();
        let Some(leg) = mandate.legs.first() else {
            return invalid("empty OKX liquidation mandate");
        };
        let account = leg.authority.account;
        let before = self.okx_liquidation_risk(account, event.available_at)?;
        let (Some((before_headroom, old_mm)), Some((target, stresses))) = (
            headroom(&before.actual, account),
            stress(&before.actual, account, &mandate),
        ) else {
            return Ok(());
        };
        let index = mandate.phase.stress_index();
        if before_headroom > 0.
            || target <= 0.
            || (mandate.phase == OkxLiquidationPhaseV1::Ddh2
                && !self.okx_ddh2_has_open_option(&before.actual, account, mandate.unit_id))
            || stresses
                .iter()
                .enumerate()
                .any(|(i, value)| i != index && *value >= target - tolerance(*value, target))
        {
            return Ok(());
        }

        let gate = OkxLiquidationGate {
            account,
            before_headroom,
            old_mm,
            target,
        };
        if let Some(step) = size_step {
            return self.search_okx_liquidation(event, &mandate, step, &before, gate);
        }
        let Some(commands) = self.okx_liquidation_commands(&mandate, event.available_at)? else {
            return Ok(());
        };
        if let Some((workspace, _, _)) =
            self.preview_okx_liquidation(event, &commands, &mandate, &before, gate, true)?
        {
            self.install_order_transaction(workspace);
        }
        Ok(())
    }

    fn preview_okx_liquidation(
        &mut self,
        event: &CarryEventV1,
        commands: &[(OrderCommandV1, OrderOpportunityV1)],
        mandate: &OkxLiquidationMandateV1,
        before: &RiskReportV1,
        gate: OkxLiquidationGate,
        count_failed_work: bool,
    ) -> FinancialResult<Option<(Self, f64, f64)>> {
        // The existing transaction fork keeps every candidate private until
        // selection. The fixed path retains its attempted-command accounting.
        let mut workspace = self.checkpoint()?;
        workspace.observe_submitted_commands(CommandWorkOriginV1::Algorithm, commands.len());
        let result = workspace.apply_okx_liquidation(event, commands);
        if count_failed_work {
            self.submitted_command_work = workspace.submitted_command_work;
        }
        match result {
            Ok(true) => (),
            Ok(false) => return Ok(None),
            Err(error) if super::super::quantities::business_error(&error).is_some() => {
                return Ok(None);
            }
            Err(error) => return Err(error),
        }
        let after = workspace.okx_liquidation_risk(gate.account, event.available_at)?;
        let (Some((next_headroom, next_mm)), Some((next_target, _))) = (
            headroom(&after.actual, gate.account),
            stress(&after.actual, gate.account, mandate),
        ) else {
            return Ok(None);
        };
        let Some(risk) = self
            .order_execution
            .as_ref()
            .and_then(|orders| orders.risk.as_ref())
        else {
            return Ok(None);
        };
        let money = MoneyUnitsV1::new(&self.account.plan, &risk.frame)?;
        if next_target >= gate.target - tolerance(next_target, gate.target)
            || next_mm > gate.old_mm + tolerance(next_mm, gate.old_mm)
            || next_headroom
                <= gate.before_headroom + tolerance(next_headroom, gate.before_headroom)
            || !okx_completion_paths_preserved(before, &after, gate.account, &money)
        {
            return Ok(None);
        }
        Ok(Some((workspace, next_headroom, next_target)))
    }

    fn okx_ddh2_has_open_option(
        &self,
        snapshot: &RiskSnapshotV1,
        account: AccountId,
        unit_id: u64,
    ) -> bool {
        let Some(row) = snapshot.units.iter().find(|row| row.account == account) else {
            return false;
        };
        row.method
            .as_ref()
            .and_then(okx_liquidation_units)
            .and_then(|units| units.iter().find(|unit| unit.unit_id == unit_id))
            .is_some_and(|unit| {
                unit.contracts.iter().any(|contract| {
                    self.account.plan.instruments[contract.instrument.0 as usize].product
                        == FinancialProductV1::Premium
                        && row.position_lots.iter().any(|(instrument, lots)| {
                            *instrument == contract.instrument && *lots != 0
                        })
                })
            })
    }

    fn okx_liquidation_risk(&self, account: AccountId, at: i64) -> FinancialResult<RiskReportV1> {
        let template = self
            .order_execution
            .as_ref()
            .and_then(|order| order.risk.as_deref())
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing OKX liquidation profile",
            ))?;
        let mut request = self.current_order_risk_request(template, at)?;
        self.pending_order_risk(&mut request, None, &[], false, None, |owner| {
            owner == account
        })?;
        assess_risk_with_working_quota(
            &self.account,
            &request,
            &self.liquidity_ladder()?,
            None,
            Some(0),
        )
    }

    fn okx_liquidation_commands(
        &self,
        mandate: &OkxLiquidationMandateV1,
        at: i64,
    ) -> FinancialResult<Option<QuotedCommands>> {
        let mut commands = Vec::with_capacity(mandate.legs.len());
        let basis = mandate.phase == OkxLiquidationPhaseV1::Basis;
        for leg in &mandate.legs {
            let Some(executable) = self.quoted_okx_liquidation_leg(leg, at, basis)? else {
                return Ok(None);
            };
            if executable.maximum_lots < leg.authority.maximum_lots {
                return Ok(None);
            }
            commands.push(okx_liquidation_command(
                leg,
                &executable.quote,
                leg.authority.maximum_lots,
                basis,
            ));
        }
        Ok(Some(commands))
    }

    fn quoted_okx_liquidation_leg(
        &self,
        leg: &OkxLiquidationLegV1,
        at: i64,
        basis: bool,
    ) -> FinancialResult<Option<QuotedLeg>> {
        let orders = self
            .order_execution
            .as_ref()
            .expect("qualified order owner");
        let authority = &leg.authority;
        let Some(source) = self.economic.get(&leg.quote_event_id) else {
            return invalid("missing OKX liquidation quote source");
        };
        let CarryActionV1::Order(OrderActionV1::Opportunity(quote)) = &source.action else {
            return invalid("missing OKX liquidation quote source");
        };
        let Some(current) = orders
            .current_liquidity
            .get(&(authority.symbol, quote.side))
            .filter(|row| {
                row.opportunity == *quote
                    && row.available_at == source.available_at
                    && row.is_fresh_at(at)
            })
        else {
            return Ok(None);
        };
        let binding = &orders.bindings[&authority.symbol];
        let OrderInstrumentKindV1::Position { instrument } = binding.kind else {
            return invalid("OKX liquidation requires a position instrument");
        };
        if self
            .account
            .has_hedge_position(authority.account, instrument)?
            || orders.indexes.active_priority_iter().any(|handle| {
                orders.orders.get(handle).is_some_and(|pending| {
                    pending.place.account == authority.account
                        && pending.place.symbol == authority.symbol
                })
            })
        {
            return Ok(None);
        }
        let lots = self
            .account
            .position(authority.account, instrument, PositionSideV1::Net)?
            .lots;
        let mut maximum = authority.maximum_lots.min(current.remaining_lots);
        // A DDH may open or add to a future. A reducing quote cannot cross the
        // native position through flat, and a basis leg must reduce owned lots.
        let reduces = lots != 0 && lots.signum() != i64::from(quote.side);
        if basis && !reduces {
            return Ok(None);
        }
        if reduces {
            maximum = maximum.min(lots.saturating_abs());
        }
        Ok(Some(QuotedLeg {
            instrument,
            quote: quote.clone(),
            maximum_lots: maximum,
            minimum_lots: binding.minimum_lots,
        }))
    }

    fn apply_okx_liquidation(
        &mut self,
        event: &CarryEventV1,
        commands: &[(OrderCommandV1, OrderOpportunityV1)],
    ) -> FinancialResult<bool> {
        let submitted: Vec<_> = commands
            .iter()
            .map(|(command, _)| command.clone())
            .collect();
        let orders = self
            .order_execution
            .as_mut()
            .expect("qualified order owner");
        let prepared = orders.prepare_submissions(&submitted, event.available_at)?;
        if prepared.commands().len() != commands.len()
            || prepared
                .commands()
                .iter()
                .any(|row| row.early_rejection.is_some())
        {
            return Ok(false);
        }
        orders.commit_submissions(prepared)?;
        // The indivisible proposal checks actual funding on each leg and
        // checks joint account risk before the workspace can be installed.
        orders.package_atomic_preview = true;
        for (command, quote) in commands {
            let OrderCommandKindV1::Place(place) = &command.kind else {
                unreachable!("qualified order place")
            };
            let OrderDemandV1::Lots(expected) = place.demand else {
                unreachable!("qualified fixed lots")
            };
            self.order_command_arrival(event, command)?;
            let (handle, order) = self.order_snapshot(place.order_id)?;
            if !order.lifecycle.lifecycle().is_working()
                || self.would_self_trade(&order)?
                || self.funded_demand_lots(&order, quote.price_ticks, quote.role, expected)?
                    != expected
            {
                return Ok(false);
            }
            self.fill_order_opportunity(event, handle, order, quote, expected, true)?;
            let (_, filled) = self.order_snapshot(place.order_id)?;
            if filled.actual_fill_lots != expected
                || filled.lifecycle.lifecycle().is_working()
                || filled.reservation_id.is_some()
            {
                return Ok(false);
            }
        }
        self.order_execution
            .as_mut()
            .expect("qualified order owner")
            .package_atomic_preview = false;
        Ok(true)
    }
}

fn okx_liquidation_command(
    leg: &OkxLiquidationLegV1,
    quote: &OrderOpportunityV1,
    lots: i64,
    reduce_only: bool,
) -> (OrderCommandV1, OrderOpportunityV1) {
    let authority = &leg.authority;
    (
        OrderCommandV1 {
            command_id: authority.command_id,
            kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id: authority.order_id,
                task_id: authority.task_id,
                revision_id: 0,
                account: authority.account,
                symbol: authority.symbol,
                side: quote.side,
                style: OrderStyleV1::Limit {
                    price_ticks: authority.limit_ticks,
                },
                tif: OrderTimeInForceV1::Fok,
                demand: OrderDemandV1::Lots(lots),
                reduce_only,
                post_only: false,
            }),
        },
        quote.clone(),
    )
}

// A joint phase may improve the current exposure and still invalidate an
// earlier working order's resources. Keep every reachable completion covered.
fn okx_completion_paths_preserved(
    before: &RiskReportV1,
    after: &RiskReportV1,
    account: AccountId,
    money: &MoneyUnitsV1,
) -> bool {
    before.completion_paths.len() == after.completion_paths.len()
        && before
            .completion_paths
            .iter()
            .zip(&after.completion_paths)
            .all(|(old, new)| {
                old.completed_commitments == new.completed_commitments
                    && old
                        .snapshot
                        .as_ref()
                        .zip(new.snapshot.as_ref())
                        .is_some_and(|(old, new)| {
                            check_transition(old, new, Some(account), money).is_ok()
                        })
            })
}

fn headroom(snapshot: &RiskSnapshotV1, account: AccountId) -> Option<(f64, f64)> {
    let unit = snapshot.units.iter().find(|unit| unit.account == account)?;
    let mm = unit.maintenance_margin?;
    (!unit.flags.unavailable).then_some((unit.eligible_collateral? - mm, mm))
}

fn stress<'a>(
    snapshot: &'a RiskSnapshotV1,
    account: AccountId,
    mandate: &OkxLiquidationMandateV1,
) -> Option<(f64, &'a [f64])> {
    let unit = snapshot.units.iter().find(|unit| unit.account == account)?;
    let risk_unit = unit
        .okx_options
        .as_ref()?
        .units
        .iter()
        .find(|unit| unit.unit_id == mandate.unit_id)?;
    Some((
        risk_unit.stresses[mandate.phase.stress_index()],
        &risk_unit.stresses,
    ))
}
