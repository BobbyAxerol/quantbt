use super::*;
use crate::account::{carry::*, native_currency::*};

impl CarrySessionV1 {
    pub(crate) fn product_event(
        &self,
        event: &CarryEventV1,
        state: &mut CarryStateV1,
        frame: &mut FinancialValuationFrameV1,
        operations: &mut Vec<FinancialOperationV1>,
        carry: &mut CarryTraceV1,
    ) -> FinancialResult<Option<ProductTraceV1>> {
        let CarryActionV1::Product(action) = &event.action else {
            return Ok(None);
        };
        use ProductActionV1 as A;
        let mut row = ProductTraceV1 {
            event_id: event.event_id,
            account: None,
            instrument: None,
            action: 0,
            fixing: 0,
            quantity_before: 0,
            quantity_after: 0,
            currency: frame.reporting_currency,
            amount: 0,
            remaining: 0,
            trade_basis: 0.0,
            settlement_basis: 0.0,
        };
        match action {
            A::AuthorizeFillRestatementV3 {
                correction_operation_id,
            } => {
                self.validate_modeled_authorization_v3(event, *correction_operation_id)?;
                row.action = 9;
                row.fixing = *correction_operation_id;
                carry.disposition = CarryDispositionV1::Observation;
            }
            A::Define(p) => {
                self.account
                    .validate_position(self.account.plan.accounts[0], p.instrument)?;
                let definition = &self.account.plan.instruments[p.instrument.0 as usize];
                self.account
                    .validate_key((self.account.plan.accounts[0], p.quote))?;
                self.account
                    .validate_key((self.account.plan.accounts[0], p.settlement))?;
                if event.economic_at != event.available_at
                    || definition.product != p.kind.native_product()
                    || p.last_trade > p.expires_at
                    || p.fixing_start > p.fixing_end
                    || p.fixing_end > p.expires_at
                    || p.earliest_payment < p.expires_at
                    || (p.kind.option() && decimal_float(p.strike)? <= 0.0)
                    || (definition.product != FinancialProductV1::Premium
                        && definition.settlement != p.settlement)
                    || (!p.kind.option()
                        && (definition.settlement != p.settlement
                            || decimal_float(p.strike)? != 0.0))
                    || (p.kind.inverse_option() && p.quote == p.settlement)
                    || (p.kind == ProductKindV1::InverseFuture && p.quote == p.settlement)
                    || (p.kind == ProductKindV1::LinearFuture && p.quote != p.settlement)
                    || (p.kind.option() && !p.kind.inverse_option() && p.quote != p.settlement)
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "product convention/calendar/unit binding",
                    ));
                }
                if let Some(old) = state.products.profiles.get(&p.instrument)
                    && old != p
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "economic definition change needs qualified transformation",
                    ));
                }
                state.products.profiles.insert(p.instrument, p.clone());
                for (&key, pos) in &self.account.state().positions {
                    if key.1 == p.instrument {
                        state
                            .products
                            .trade_basis
                            .entry(key)
                            .or_insert(pos.average_entry);
                    }
                }
                row.instrument = Some(p.instrument);
                row.currency = p.settlement;
                carry.disposition = CarryDispositionV1::Observation;
            }
            A::Fixing {
                instrument,
                value,
                window_start,
                window_end,
                final_fixing,
            } => {
                let p = state.products.profiles.get(instrument).ok_or(
                    FinancialErrorV1::InvalidInput("fixing before product definition"),
                )?;
                let d = &self.account.plan.instruments[instrument.0 as usize];
                let price = decimal_float(*value)?;
                if *window_start > *window_end
                    || *window_end > event.economic_at
                    || (*final_fixing
                        && (*window_start != p.fixing_start || *window_end != p.fixing_end))
                    || ((p.kind.option() && *final_fixing
                        || p.kind == ProductKindV1::InverseFuture)
                        && price <= 0.0)
                    || ((!*final_fixing || !p.kind.option()) && !d.accepts_price(price))
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "official fixing role/window/domain",
                    ));
                }
                state.products.fixings.insert(
                    event.event_id,
                    ProductFixingV1 {
                        instrument: *instrument,
                        value: *value,
                        final_fixing: *final_fixing,
                        economic_at: *window_end,
                        available_at: event.available_at,
                    },
                );
                row.instrument = Some(*instrument);
                row.currency = p.settlement;
                row.fixing = event.event_id;
                row.action = 1;
                carry.disposition = CarryDispositionV1::Observation;
            }
            A::Halt { instrument, halted } => {
                if !state.products.profiles.contains_key(instrument) {
                    return Err(FinancialErrorV1::InvalidInput(
                        "status before product definition",
                    ));
                }
                if *halted {
                    state.products.halted.insert(*instrument);
                } else {
                    state.products.halted.remove(instrument);
                }
                row.instrument = Some(*instrument);
                row.action = 5;
                carry.disposition = CarryDispositionV1::Observation;
            }
            A::Risk(request) => {
                let risk_frame = self.product_frame(state, frame, event.available_at);
                let mut request = request.clone();
                for (_, scenario) in &mut request.scenarios {
                    if scenario.instrument_marks.len() != self.account.plan.instruments.len()
                        || scenario.fx_to_reporting.len() != self.account.plan.currencies.len()
                    {
                        return Err(FinancialErrorV1::InvalidInput("risk scenario dimensions"));
                    }
                    if scenario.as_of != event.available_at {
                        return Err(FinancialErrorV1::InvalidInput(
                            "risk scenario knowledge frontier",
                        ));
                    }
                    *scenario = self.product_frame(state, scenario, event.available_at);
                }
                state.products.risk = Some(risk::evaluate_product_risk_v1(
                    &self.account,
                    &risk_frame,
                    &request,
                )?);
                state.products.risk_event = Some((event.event_id, event.available_at));
                row.action = 7;
                carry.disposition = CarryDispositionV1::Observation;
            }
            _ => self.product_settlement(event, action, state, frame, operations, &mut row)?,
        }
        carry.account = row.account;
        carry.currency = Some(row.currency);
        carry.eligible_count = row.quantity_before;
        carry.amount_count = row.amount;
        Ok(Some(row))
    }

    pub(crate) fn product_frame(
        &self,
        state: &CarryStateV1,
        frame: &FinancialValuationFrameV1,
        as_of: i64,
    ) -> FinancialValuationFrameV1 {
        let mut result = frame.clone();
        result.as_of = as_of;
        for instrument in &state.products.managed {
            let unavailable = state
                .products
                .profiles
                .get(instrument)
                .is_none_or(|p| as_of >= p.expires_at);
            if unavailable {
                result.instrument_marks[instrument.0 as usize] = None;
            }
        }
        result
    }

    pub(crate) fn validate_product_financial(
        &self,
        op: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        if let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            ..
        } = op.kind
            && self.state.products.managed.contains(&instrument)
        {
            let profile = self.state.products.profiles.get(&instrument).ok_or(
                FinancialErrorV1::InvalidInput("fill before known product definition"),
            )?;
            if op.economic_at >= profile.last_trade
                || self.state.products.closed.contains(&(account, instrument))
                || self.state.products.halted.contains(&instrument)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "product is not tradable at this frontier",
                ));
            }
        }
        self.validate_product_fill_revision(op)
    }

    pub(crate) fn update_trade_basis(
        &self,
        state: &mut CarryStateV1,
        op: &FinancialOperationV1,
    ) -> FinancialResult<()> {
        let before = if let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            ..
        } = op.kind
        {
            self.account
                .state()
                .positions
                .get(&(account, instrument))
                .copied()
                .unwrap_or_default()
        } else {
            FinancialPositionV1::default()
        };
        self.update_trade_basis_from_position(state, op, before)
    }

    pub(crate) fn update_trade_basis_from_position(
        &self,
        state: &mut CarryStateV1,
        op: &FinancialOperationV1,
        old: FinancialPositionV1,
    ) -> FinancialResult<()> {
        if let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            lots,
            price,
        } = op.kind
            && state.products.managed.contains(&instrument)
        {
            let key = (account, instrument);
            let d = &self.account.plan.instruments[instrument.0 as usize];
            let basis = state
                .products
                .trade_basis
                .get(&key)
                .copied()
                .unwrap_or(old.average_entry);
            let change = product_position_delta(
                d.product,
                decimal_float(d.quantity_quantum.amount(old.lots)?)?,
                basis,
                decimal_float(d.quantity_quantum.amount(lots)?)?,
                decimal_float(price)?,
                decimal_float(d.multiplier)?,
            );
            if !change.new_avg_entry.is_finite() {
                return Err(FinancialErrorV1::Overflow);
            }
            state.products.trade_basis.insert(key, change.new_avg_entry);
            state
                .products
                .position_changed_at
                .insert(key, op.economic_at);
        }
        Ok(())
    }
}
