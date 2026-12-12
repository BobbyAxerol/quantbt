use super::*;
use crate::orders::execution_v1::OrderRiskObservationSourceV1;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn configure_order_risk_observations(
        &mut self,
        source: OrderRiskObservationSourceV1,
        at: i64,
    ) -> FinancialResult<()> {
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "order-risk observations require configured orders",
            ))?;
        let risk = orders
            .risk
            .as_deref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "order-risk observations require initial risk policies",
            ))?;
        let extended = source != OrderRiskObservationSourceV1::CommittedCarryPricesV1;
        let recorded = source == OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1;
        let venue = source == OrderRiskObservationSourceV1::CommittedCarryPricesV2
            && risk
                .profiles
                .as_slice()
                .first()
                .is_some_and(|p| p.method.is_venue_admission())
            && risk.profiles.len() == 1;
        let joint = source == OrderRiskObservationSourceV1::CommittedCarryPricesV2
            && risk
                .profiles
                .iter()
                .all(|profile| profile.method.is_pooled_scenario())
            && !risk.scenarios.is_empty();
        let options = venue && risk.profiles[0].method.is_okx_options();
        let option_expiry = options
            && self.economic.values().all(|event| match &event.action {
                crate::account::carry::CarryActionV1::Product(action) => {
                    action.supports_modeled_okx_expiry()
                }
                _ => true,
            });
        if orders.risk_observations.is_some()
            || risk.frame.as_of != at
            || (!recorded && !option_expiry && !self.state.products.managed.is_empty())
            || self.account.operation_count() != 0
            || risk.frame.reporting_currency != self.frame.reporting_currency
            || risk.frame.fx_to_reporting.len() != self.frame.fx_to_reporting.len()
            || risk.frame.instrument_marks.len() != self.frame.instrument_marks.len()
            || risk.profiles.is_empty()
            || risk.profiles.iter().any(|p| {
                (p.method != RiskMethodV1::Gross
                    && !(extended && p.method.is_gross())
                    && !joint
                    && !venue)
                    || (recorded && matches!(p.method, RiskMethodV1::TieredGross(_)))
            })
            || ((!joint && !options) && !risk.scenarios.is_empty())
            || !risk.commitments.is_empty()
            || (!extended && (!risk.obligations.is_empty() || !risk.horizons.is_empty()))
            || risk.planner.is_some()
            || !risk.factor_bands.is_empty()
            || risk
                .frame
                .fx_to_reporting
                .iter()
                .chain(&risk.frame.instrument_marks)
                .flatten()
                .any(|p| p.maximum_age_ns < 0)
        {
            return invalid("unsupported committed order-risk observation contract");
        }
        if recorded && self.economic.values().any(|event| matches!(&event.action,
            crate::account::carry::CarryActionV1::Product(action) if !action.supports_recorded_gross_margin())) {
            return invalid("recorded order risk requires ordinary linear futures expiry and payment");
        }
        self.order_execution.as_mut().unwrap().risk_observations = Some(source);
        Ok(())
    }

    // This BAR1M profile shocks the mark only. Settlement conversion
    // follows the same committed price and age policy as the base book.
    pub(super) fn project_bar_scenario_fx(&self, request: &mut RiskRequestV1) {
        if self.modeled_maintenance_enabled() && request.uses_joint_portfolio_margin() {
            for scenario in &mut request.scenarios {
                scenario
                    .frame
                    .fx_to_reporting
                    .clone_from(&request.frame.fx_to_reporting);
            }
        }
    }

    pub(super) fn current_order_risk_request(
        &self,
        template: &RiskRequestV1,
        at: i64,
    ) -> FinancialResult<RiskRequestV1> {
        let mut request = order_risk_request(template, at)?;
        if self
            .order_execution
            .as_ref()
            .is_some_and(|o| o.risk_observations.is_some())
        {
            if template.frame.reporting_currency != self.frame.reporting_currency {
                return invalid("committed order-risk price numeraire mismatch");
            }
            // Only committed source prices are projected. Keep risk rules and
            // their age budgets; neither NAV's report horizon nor the preflight
            // clock is a price observation timestamp.
            project_prices(
                &mut request.frame.fx_to_reporting,
                &self.frame.fx_to_reporting,
            )?;
            project_prices(
                &mut request.frame.instrument_marks,
                &self.frame.instrument_marks,
            )?;
            self.project_bar_scenario_fx(&mut request);
            if !self.state.products.managed.is_empty() {
                request.frame = self.product_order_risk_frame(&request, at);
            }
        }
        Ok(request)
    }

    pub(super) fn product_order_risk_frame(
        &self,
        request: &RiskRequestV1,
        at: i64,
    ) -> FinancialValuationFrameV1 {
        let mut frame = self.product_frame(&self.state, &request.frame, at);
        if let [profile] = request.profiles.as_slice()
            && profile.method.is_okx_options()
        {
            // Settled options have no remaining execution or exposure. Keep
            // the original observation solely to qualify the immutable grid.
            for &(account, instrument) in &self.state.products.closed {
                if account == profile.account {
                    let index = instrument.0 as usize;
                    frame.instrument_marks[index] = request.frame.instrument_marks[index];
                }
            }
        }
        frame
    }
}

pub(super) fn project_prices(
    policies: &mut [Option<FinancialPriceV1>],
    observations: &[Option<FinancialPriceV1>],
) -> FinancialResult<()> {
    if policies.len() != observations.len() {
        return invalid("committed order-risk price dimensions differ");
    }
    for (policy, observation) in policies.iter_mut().zip(observations) {
        *policy = match (*policy, *observation) {
            (Some(limit), Some(mut source)) => {
                source.maximum_age_ns = source.maximum_age_ns.min(limit.maximum_age_ns);
                Some(source)
            }
            _ => None,
        };
    }
    Ok(())
}
