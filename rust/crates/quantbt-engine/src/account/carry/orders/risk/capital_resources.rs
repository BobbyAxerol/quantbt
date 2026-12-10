//! Bounded account resources for the controller at a held client decision.
use super::*;
use quantbt_domain::ids::CurrencyId;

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
    /// Read actual state from this pending decision. No receipt delivery, matching,
    /// financial posting or order ID allocation follows from the read.
    pub fn capital_resources_at_pending_decision_v1(
        &self,
        expected_decision_id: u64,
        expected_event_id: u64,
    ) -> FinancialResult<CapitalResourceSnapshotV1> {
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "capital resources require orders",
            ))?;
        let (decision_id, received_at) = orders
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
            || orders.liquidity.is_some()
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

        let state = self.account.state();
        let balances = state
            .balances
            .get(&(*account, quote))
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
            if order.place.account != *account
                || !matches!(order.place.demand, OrderDemandV1::Lots(_))
            {
                return invalid("capital resources require working orders in native lots");
            }
            let reservation = order
                .reservation_id
                .and_then(|id| state.reservations.get(&id));
            let reserved_count = if let Some(reservation) = reservation {
                if reservation.account != *account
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
            self.pending_order_risk(&mut projected, None, &[], true, None, |key| key == *account)?;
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
                        (unit.account == *account && headroom.is_finite())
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
            (unit.account == *account)
                .then(|| gross_amounts(unit))
                .flatten()
        });
        let nav = self.valuation()?.nav;
        Ok(CapitalResourceSnapshotV1 {
            decision_id,
            event_id: expected_event_id,
            received_at,
            microstep: frontier.microstep,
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
        })
    }
}
