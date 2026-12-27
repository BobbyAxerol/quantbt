//! Bounded account resources for the controller at a held client decision.
use super::*;
use crate::{
    account::carry::CarryActionV1,
    orders::liquidity_v1::LiquidityFidelityV1,
    session::causal_clock::{ActorV1, EventIdV1, ObservationV1},
};
use quantbt_domain::ids::{AccountId, CurrencyId};
use std::collections::BTreeMap;

pub struct CapitalWorkingOrderResourceV1 {
    pub order_id: u64,
    pub revision_id: u64,
    pub symbol: u32,
    pub working_lots: u64,
    pub reduce_only: bool,
    pub reservation_id: Option<u64>,
    pub reserved_count: i64,
}

pub struct CapitalResourceSnapshotV1 {
    pub decision_id: u64,
    pub event_id: u64,
    pub received_at: i64,
    pub microstep: u32,
    pub account: u32,
    pub account_generation: u64,
    pub last_committed_operation: Option<u64>,
    pub last_available_at: Option<i64>,
    pub balances: [i64; 7],
    pub positions: Vec<(u32, i64, f64, i64)>,
    pub working_orders: Vec<CapitalWorkingOrderResourceV1>,
    pub nav: Option<f64>,
    pub eligible_collateral: Option<f64>,
    pub initial_margin: Option<f64>,
    pub maintenance_margin: Option<f64>,
    pub completion_headroom: Option<f64>,
    pub received: Option<ReceivedCapitalResourcesV1>,
}

/// Policy-facing evidence from delivered facts. Never used for native admission.
pub struct ReceivedCapitalResourcesV1 {
    pub exposed_instruments: Vec<u32>,
    pub unacknowledged_orders: Vec<u64>,
    pub nav: Option<f64>,
    pub margin: Option<f64>,
    pub headroom: Option<f64>,
}

struct ReceivedAmounts {
    nav: Option<f64>,
    gross: Option<(f64, f64, f64)>,
}

struct CapitalResourceFrontier<'a> {
    orders: &'a OrderExecutionStateV1,
    template: &'a RiskRequestV1,
    account: AccountId,
    received_at: i64,
    microstep: u32,
}

fn gross_amounts(unit: &RiskUnitReportV1) -> Option<(f64, f64, f64)> {
    if unit.flags.unavailable || unit.method != Some(RiskMethodV1::Gross) {
        return None;
    }
    let values = (
        unit.eligible_collateral?,
        unit.initial_margin?,
        unit.maintenance_margin?,
    );
    (values.0.is_finite() && values.1.is_finite() && values.2.is_finite()).then_some(values)
}

impl CarrySessionV1 {
    fn capital_resource_frontier(
        &self,
        expected_decision_id: u64,
        expected_event_id: u64,
        allow_observed_l2: bool,
    ) -> FinancialResult<CapitalResourceFrontier<'_>> {
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "capital resources require orders",
            ))?;
        let (_, received_at) = orders
            .last_decision
            .filter(|(id, _)| *id == expected_decision_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "capital resource decision mismatch",
            ))?;
        let frontier = self
            .clock
            .frontier()
            .filter(|clock| clock.ts.0 == received_at && self.frame.as_of == received_at)
            .ok_or(FinancialErrorV1::InvalidInput(
                "capital resource clock mismatch",
            ))?;
        if !self.order_callbacks
            || !orders.paused_for_callback
            || orders.last_decision_event != Some(expected_event_id)
            || orders.callback_failed()
            || self.failed_event.is_some()
            || self.poisoned
            || self.account.poisoned()
            || orders.owner != self.account.owner
        {
            return invalid("capital resources require the current healthy pending decision");
        }

        let plan = self.account.plan.as_ref();
        let [account] = plan.accounts.as_slice() else {
            return invalid("capital resources require one physical account");
        };
        let [currency] = plan.currencies.as_slice() else {
            return invalid("capital resources require one quote currency");
        };
        let quote = CurrencyId(0);
        let template = orders
            .risk
            .as_deref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "capital resources require a gross risk profile",
            ))?;
        let [profile] = template.profiles.as_slice() else {
            return invalid("capital resources require one gross risk profile");
        };
        if self.mode != FinancialAdmissionV1::ModelProposal
            || self.retention != FinancialRetentionV1::Audit
            || self.frame.reporting_currency != quote
            || currency.principal_limit != 0
            || profile.account != *account
            || profile.method != RiskMethodV1::Gross
            || !self.live_order_risk_v2()
            || !self.state.products.managed.is_empty()
            || self.hedge_scopes().next().is_some()
            || self.account.has_hedge_positions()
            || !orders.algorithms.is_empty()
            || !orders.packages.is_empty()
            || !orders.close_all.is_empty()
            || orders.liquidity.as_ref().is_some_and(|book| {
                !allow_observed_l2 || book.spec().fidelity != LiquidityFidelityV1::ObservedL2
            })
            || plan.instruments.is_empty()
            || plan.instruments.iter().any(|instrument| {
                instrument.product != FinancialProductV1::Linear || instrument.settlement != quote
            })
            || orders
                .bindings
                .values()
                .any(|binding| !matches!(binding.kind, OrderInstrumentKindV1::Position { .. }))
        {
            return invalid("unsupported MAC native capital resource profile");
        }
        Ok(CapitalResourceFrontier {
            orders,
            template,
            account: *account,
            received_at,
            microstep: frontier.microstep,
        })
    }

    /// Project sizing NAV from the delivered account and price frontier.
    pub fn received_nav_at_pending_decision_v1(
        &self,
        expected_decision_id: u64,
        expected_event_id: u64,
    ) -> FinancialResult<Option<f64>> {
        let frontier =
            self.capital_resource_frontier(expected_decision_id, expected_event_id, true)?;
        Ok(self
            .received_capital_amounts(frontier.orders, frontier.template, frontier.received_at)
            .and_then(|amounts| amounts.nav))
    }

    /// Read actual state from this pending decision. No receipt delivery, matching,
    /// financial posting or order ID allocation follows from the read.
    pub fn capital_resources_at_pending_decision_v1(
        &self,
        expected_decision_id: u64,
        expected_event_id: u64,
        include_received: bool,
    ) -> FinancialResult<CapitalResourceSnapshotV1> {
        let CapitalResourceFrontier {
            orders,
            template,
            account,
            received_at,
            microstep,
        } = self.capital_resource_frontier(expected_decision_id, expected_event_id, false)?;
        let quote = CurrencyId(0);

        let state = self.account.state();
        let balances = state
            .balances
            .get(&(account, quote))
            .copied()
            .unwrap_or_default()
            .fields();
        let positions = state
            .positions
            .iter()
            .map(|(&(_, instrument), row)| {
                (
                    instrument.0,
                    row.lots,
                    row.average_entry,
                    row.realized_native_count,
                )
            })
            .collect();
        let mut working_orders = Vec::new();
        for handle in orders.indexes.active_priority_iter() {
            let order = orders
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "stale capital resource order index",
                ))?;
            let working_lots = order.lifecycle.quantities().working;
            if !order.lifecycle.lifecycle().is_working() || working_lots == 0 {
                continue;
            }
            if working_orders.len() == RISK_MAX_COMMITMENTS_V1 {
                return Err(FinancialErrorV1::Capacity);
            }
            if order.place.account != account
                || !matches!(order.place.demand, OrderDemandV1::Lots(_))
            {
                return invalid("capital resources require working orders in native lots");
            }
            let reservation = order
                .reservation_id
                .and_then(|id| state.reservations.get(&id));
            let reserved_count = if let Some(reservation) = reservation {
                if reservation.account != account
                    || reservation
                        .remaining
                        .iter()
                        .any(|row| row.currency != quote)
                {
                    return invalid("capital resources require the order's own quote reservation");
                }
                reservation.remaining.iter().try_fold(0_i64, |total, row| {
                    total
                        .checked_add(row.count)
                        .ok_or(FinancialErrorV1::Overflow)
                })?
            } else {
                0
            };
            working_orders.push(CapitalWorkingOrderResourceV1 {
                order_id: order.place.order_id,
                revision_id: order.place.revision_id,
                symbol: order.place.symbol,
                working_lots,
                reduce_only: order.place.reduce_only,
                reservation_id: reservation.map(|row| row.id),
                reserved_count,
            });
        }

        let actual_template = self.current_order_risk_request(template, received_at)?;
        let risk = (|| {
            let mut projected = actual_template.clone();
            self.pending_order_risk(&mut projected, None, &[], true, None, |key| key == account)?;
            assess_risk_with_working_quota(
                &self.account,
                &projected,
                &self.liquidity_ladder()?,
                None,
                Some(0),
            )
        })();
        let completion_headroom = risk
            .as_ref()
            .ok()
            .and_then(|report| {
                report
                    .completion_paths
                    .iter()
                    .try_fold(f64::INFINITY, |minimum, path| {
                        let [unit] = path.snapshot.as_ref()?.units.as_slice() else {
                            return None;
                        };
                        let (collateral, initial, maintenance) = gross_amounts(unit)?;
                        let headroom = collateral - initial.max(maintenance);
                        (unit.account == account && headroom.is_finite())
                            .then_some(minimum.min(headroom))
                    })
            })
            .filter(|value| value.is_finite());
        // Keep the valid actual margin view even when a working completion is
        // unavailable. Only the complete set of paths can qualify headroom.
        let actual = risk
            .ok()
            .or_else(|| self.assess_committed_order_risk_v2(&actual_template).ok());
        let margin = actual.as_ref().and_then(|report| {
            let [unit] = report.actual.units.as_slice() else {
                return None;
            };
            (unit.account == account)
                .then(|| gross_amounts(unit))
                .flatten()
        });
        let nav = self.valuation()?.nav;
        Ok(CapitalResourceSnapshotV1 {
            decision_id: expected_decision_id,
            event_id: expected_event_id,
            received_at,
            microstep,
            account: account.0,
            account_generation: self.account.generation,
            last_committed_operation: self.account.last_committed_operation(),
            last_available_at: self.account.last_available_at,
            balances,
            positions,
            working_orders,
            nav,
            eligible_collateral: margin.map(|value| value.0),
            initial_margin: margin.map(|value| value.1),
            maintenance_margin: margin.map(|value| value.2),
            completion_headroom,
            received: if include_received {
                Some(self.received_capital_resources(orders, template, received_at))
            } else {
                None
            },
        })
    }

    fn received_capital_resources(
        &self,
        orders: &OrderExecutionStateV1,
        template: &RiskRequestV1,
        at: i64,
    ) -> ReceivedCapitalResourcesV1 {
        let acknowledged: BTreeSet<_> = orders
            .received_report_ids
            .iter()
            .map(|id| &orders.reports[id].report)
            .filter(|report| {
                matches!(
                    report.kind,
                    OrderReportKindV1::Accepted
                        | OrderReportKindV1::Rejected
                        | OrderReportKindV1::Canceled
                        | OrderReportKindV1::Amended
                )
            })
            .map(|report| report.command_id)
            .collect();
        let pending: BTreeSet<_> = orders
            .commands
            .values()
            .filter(|row| !acknowledged.contains(&row.command.command_id))
            .map(|row| match &row.command.kind {
                OrderCommandKindV1::Place(place) => place.order_id,
                OrderCommandKindV1::Cancel { order_id }
                | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
            })
            .collect();
        let amounts = self.received_capital_amounts(orders, template, at);
        let gross = amounts.as_ref().and_then(|value| value.gross);
        ReceivedCapitalResourcesV1 {
            exposed_instruments: orders
                .received
                .positions
                .iter()
                .filter_map(|((_, instrument), &lots)| (lots != 0).then_some(instrument.0))
                .collect(),
            unacknowledged_orders: pending.into_iter().collect(),
            nav: amounts.and_then(|value| value.nav),
            margin: gross.map(|(_, initial, maintenance)| initial.max(maintenance)),
            headroom: gross
                .map(|(collateral, initial, maintenance)| collateral - initial.max(maintenance))
                .filter(|value| value.is_finite()),
        }
    }

    fn received_capital_amounts(
        &self,
        orders: &OrderExecutionStateV1,
        template: &RiskRequestV1,
        at: i64,
    ) -> Option<ReceivedAmounts> {
        let mut frame = orders.package_client_display_frame.clone()?;
        frame.as_of = at;
        // Retain the newest dispatched vintage per input, among sources known
        // to the current client wake. Receipt order alone can regress a mark.
        let mut prices = BTreeMap::new();
        for event in self.economic.values() {
            let (mark, key, value, maximum_age_ns) = match event.action {
                CarryActionV1::MarkObservation {
                    instrument,
                    value,
                    maximum_age_ns,
                } => (true, instrument.0, value, maximum_age_ns),
                CarryActionV1::FxObservation {
                    asset,
                    value,
                    maximum_age_ns,
                } => (false, u32::from(asset.0), value, maximum_age_ns),
                _ => continue,
            };
            if event.received_at > at {
                continue;
            }
            let Some((registered, Some(order))) = self.clock.registered_dispatch_v1(event.event_id)
            else {
                continue;
            };
            let observation = [ObservationV1 {
                id: EventIdV1(event.event_id),
                times: registered.times,
                revision: event.revision,
                corrects: None,
            }];
            if self
                .clock
                .known_observations(ActorV1::Client, &observation)
                .next()
                .is_none()
            {
                continue;
            }
            let price = FinancialPriceV1 {
                value,
                economic_at: event.economic_at,
                available_at: event.available_at,
                revision: u64::from(event.revision),
                maximum_age_ns,
            };
            let latest = prices.entry((mark, key)).or_insert((order, price));
            if order > latest.0 {
                *latest = (order, price);
            }
        }
        for ((mark, key), (_, price)) in prices {
            let slots = if mark {
                &mut frame.instrument_marks
            } else {
                &mut frame.fx_to_reporting
            };
            *slots.get_mut(key as usize)? = Some(price);
        }
        let snapshot = orders
            .received
            .valuation_snapshot(&orders.received_opening, &self.account.plan)
            .ok()?;
        let view = FinancialObservedViewV1::new(
            self.account.plan.clone(),
            snapshot,
            orders.received.as_of,
        )
        .ok()?;
        let risk = (|| {
            let mut request = order_risk_request(template, at).ok()?;
            request.frame = Self::project_live_risk_frame_v2(&template.frame, &frame, at).ok()?;
            view.actual_risk(&request, &BTreeSet::new()).ok()
        })();
        let unit = risk
            .as_ref()
            .and_then(|snapshot| match snapshot.units.as_slice() {
                [unit] => Some(unit),
                _ => None,
            });
        Some(ReceivedAmounts {
            nav: unit
                .and_then(|unit| unit.nav)
                .or_else(|| view.nav(&frame).ok().flatten())
                .filter(|value| value.is_finite()),
            gross: unit.and_then(gross_amounts),
        })
    }
}
