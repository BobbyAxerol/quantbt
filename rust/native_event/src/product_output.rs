//! Cold typed product buffers; no financial replay or pricing in the adapter.
use crate::financial_output::FinancialReplayOutputCore;
use quantbt_engine::account::products::{ProductStateV1, ProductTraceV1};

impl FinancialReplayOutputCore {
    pub(crate) fn attach_product(&mut self, state: &ProductStateV1, trace: &[ProductTraceV1]) {
        for row in trace {
            self.product_trace_meta.extend([
                row.event_id as i64,
                row.account.map_or(-1, |v| v.0 as i64),
                row.instrument.map_or(-1, |v| v.0 as i64),
                row.action as i64,
                row.fixing as i64,
                row.quantity_before,
                row.quantity_after,
                row.currency.0 as i64,
                row.amount,
                row.remaining,
            ]);
            self.product_trace_basis
                .extend([row.trade_basis, row.settlement_basis]);
        }
        for (&id, c) in &state.claims {
            self.product_claims.extend([
                id as i64,
                c.account.0 as i64,
                c.instrument.0 as i64,
                c.currency.0 as i64,
                c.amount,
                c.remaining,
                c.earliest_payment,
                c.revision as i64,
            ]);
        }
        for (&(a, i), &basis) in &state.trade_basis {
            self.product_basis_keys.extend([a.0, i.0]);
            self.product_trade_basis.push(basis);
        }
        for (&i, p) in &state.profiles {
            self.product_profile_meta.extend([
                i.0 as i64,
                p.kind as i64,
                p.quote.0 as i64,
                p.settlement.0 as i64,
                p.last_trade,
                p.fixing_start,
                p.fixing_end,
                p.expires_at,
                p.earliest_payment,
            ]);
            self.product_profile_strike.push(
                p.strike
                    .to_string()
                    .parse::<f64>()
                    .expect("committed profile has validated strike"),
            );
            self.product_status.push(format!(
                "instrument{}:{:?};expiry={};halted={}",
                i.0,
                p.kind,
                p.expires_at,
                state.halted.contains(&i)
            ));
        }
        if let Some(risk) = &state.risk {
            self.product_risk_base_nav = risk.base_nav;
            if let Some((id, ts)) = state.risk_event {
                self.product_risk_event_id = Some(id);
                self.product_risk_as_of = Some(ts);
            }
            for row in &risk.factors {
                self.product_risk_meta.extend([
                    row.factor_id as i64,
                    row.unit as i64,
                    row.status as i64,
                ]);
                self.product_risk_values
                    .extend([row.delta.unwrap_or(f64::NAN), row.gamma.unwrap_or(f64::NAN)]);
                self.product_risk_valid
                    .push(row.delta.is_some() && row.gamma.is_some());
            }
            for (id, value) in &risk.scenarios {
                self.product_scenario_ids.push(*id);
                self.product_scenario_values.push(value.unwrap_or(f64::NAN));
                self.product_scenario_valid.push(value.is_some());
            }
        }
    }
}
