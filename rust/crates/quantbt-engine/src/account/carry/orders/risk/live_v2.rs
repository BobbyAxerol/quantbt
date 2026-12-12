//! Immutable V2 price policies over native or received source prices.
use super::observations::project_prices;
use super::*;

impl CarrySessionV1 {
    /// Read risk against this owner's committed quotes at the report frontier.
    /// The diagnostic template retains its own policies and price age limits.
    pub fn assess_committed_order_risk_v2(
        &self,
        template: &RiskRequestV1,
    ) -> FinancialResult<RiskReportV1> {
        if !self.uses_committed_gross_order_risk() || template.frame.as_of != self.frame.as_of {
            return invalid(
                "committed risk report requires live V2 prices at the current frontier",
            );
        }
        let mut request = match self.order_execution.as_ref() {
            Some(orders)
                if orders.risk_observations
                    == Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1) =>
            {
                let original = orders.risk.as_deref().ok_or({
                    FinancialErrorV1::InvalidInput("missing recorded order risk policy")
                })?;
                order_risk_request(original, self.frame.as_of)?
            }
            _ => template.clone(),
        };
        request.frame =
            Self::project_live_risk_frame_v2(&request.frame, &self.frame, self.frame.as_of)?;
        self.project_bar_scenario_fx(&mut request);
        if !self.state.products.managed.is_empty() {
            request.frame = self.product_order_risk_frame(&request, self.frame.as_of);
        }
        let order_start = request.commitments.len();
        if request
            .profiles
            .iter()
            .any(|row| row.method.is_binance_account() || row.method.is_okx_options())
        {
            self.pending_order_risk(&mut request, None, &[], false, None, |_| true)?;
        }
        assess_risk_with_working_quota(
            &self.account,
            &request,
            &self.liquidity_ladder()?,
            None,
            Some(order_start),
        )
    }

    pub(in crate::account::carry::orders) fn live_order_risk_v2(&self) -> bool {
        self.order_execution.as_ref().is_some_and(|order| {
            order.risk_observations == Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2)
        })
    }

    pub(in crate::account::carry::orders) fn uses_committed_gross_order_risk(&self) -> bool {
        self.order_execution.as_ref().is_some_and(|order| {
            matches!(
                order.risk_observations,
                Some(
                    OrderRiskObservationSourceV1::CommittedCarryPricesV2
                        | OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1
                )
            )
        })
    }

    pub(in crate::account::carry::orders) fn validate_live_order_risk_v2(
        &self,
        request: &RiskRequestV1,
    ) -> FinancialResult<()> {
        if request.frame.reporting_currency != self.frame.reporting_currency
            || request.frame.fx_to_reporting.len() != self.frame.fx_to_reporting.len()
            || request.frame.instrument_marks.len() != self.frame.instrument_marks.len()
            || request.profiles.is_empty()
            || request
                .profiles
                .iter()
                .any(|p| !matches!(p.method, RiskMethodV1::Gross | RiskMethodV1::TieredGross(_)))
            || !request.scenarios.is_empty()
            || !request.commitments.is_empty()
            || request.planner.is_some()
            || !request.factor_bands.is_empty()
            || request
                .frame
                .fx_to_reporting
                .iter()
                .chain(&request.frame.instrument_marks)
                .flatten()
                .any(|p| p.maximum_age_ns < 0)
        {
            return invalid("live V2 requires declared gross policies and price dimensions");
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn project_live_risk_frame_v2(
        policy: &FinancialValuationFrameV1,
        source: &FinancialValuationFrameV1,
        at: i64,
    ) -> FinancialResult<FinancialValuationFrameV1> {
        if policy.reporting_currency != source.reporting_currency {
            return invalid("live V2 price source numeraire mismatch");
        }
        let mut frame = policy.clone();
        frame.as_of = at;
        project_prices(&mut frame.fx_to_reporting, &source.fx_to_reporting)?;
        project_prices(&mut frame.instrument_marks, &source.instrument_marks)?;
        Ok(frame)
    }

    pub(in crate::account::carry::orders) fn configure_order_risk_observations_v2(
        &mut self,
        opening: &FinancialValuationFrameV1,
        at: i64,
    ) -> FinancialResult<()> {
        let mut opening = opening.clone();
        if opening.reporting_currency != self.frame.reporting_currency
            || opening.fx_to_reporting.len() > self.frame.fx_to_reporting.len()
            || opening.instrument_marks.len() > self.frame.instrument_marks.len()
        {
            return invalid("live V2 received opening price dimensions");
        }
        opening
            .fx_to_reporting
            .resize(self.frame.fx_to_reporting.len(), None);
        opening
            .instrument_marks
            .resize(self.frame.instrument_marks.len(), None);
        opening.as_of = at;
        self.configure_order_risk_observations(
            OrderRiskObservationSourceV1::CommittedCarryPricesV2,
            at,
        )?;
        // Saved original input prices, never a copy of an already advanced
        // physical frame whose source receipts may not have arrived yet.
        self.order_execution
            .as_mut()
            .unwrap()
            .package_client_display_frame = Some(opening);
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_live_risk_v2(
        &self,
        template: &RiskRequestV1,
        at: i64,
        native: bool,
    ) -> FinancialResult<Option<RiskRequestV1>> {
        if !self.live_order_risk_v2() {
            return Ok(None);
        }
        self.validate_live_order_risk_v2(template)?;
        let mut request = order_risk_request(template, at)?;
        let source = if native {
            &self.frame
        } else {
            self.order_execution
                .as_ref()
                .and_then(|order| order.package_client_display_frame.as_ref())
                .ok_or(FinancialErrorV1::InvalidInput(
                    "live V2 received prices unavailable",
                ))?
        };
        request.frame = Self::project_live_risk_frame_v2(&template.frame, source, at)?;
        Ok(Some(request))
    }
}
