//! Deterministic exact preview of a bounded authorized lot lattice.
use super::{OkxLiquidationGate, QuotedLeg, invalid, okx_liquidation_command};
use crate::{
    account::{
        carry::{CarryEventV1, CarrySessionV1},
        native_currency::{FinancialInstrumentV1, FinancialResult},
        risk::RiskReportV1,
    },
    orders::execution_v1::{
        MAX_OKX_LIQUIDATION_TRIALS_V1, OkxLiquidationMandateV1, OkxLiquidationPhaseV1,
    },
};
use std::cmp::Ordering;

struct SearchGroup {
    indices_and_lots: Vec<(usize, i64)>,
    start: i64,
    end: i64,
}

impl SearchGroup {
    fn new(quoted: &[(usize, QuotedLeg)], indices_and_lots: Vec<(usize, i64)>) -> Option<Self> {
        let mut start = 1;
        let mut end = i64::MAX;
        for &(index, lot_step) in &indices_and_lots {
            let quote = &quoted[index].1;
            let min = quote.minimum_lots;
            let minimum_units = min / lot_step + i64::from(min % lot_step != 0);
            start = start.max(minimum_units);
            end = end.min(quote.maximum_lots / lot_step);
        }
        (start <= end).then_some(Self {
            indices_and_lots,
            start,
            end,
        })
    }
}

struct SearchScore {
    headroom: f64,
    stress: f64,
    lots: i128,
}

impl SearchScore {
    fn better_than(&self, other: &Self) -> bool {
        self.headroom
            .total_cmp(&other.headroom)
            .then_with(|| other.stress.total_cmp(&self.stress))
            .then_with(|| other.lots.cmp(&self.lots))
            == Ordering::Greater
    }
}

impl CarrySessionV1 {
    pub(super) fn search_okx_liquidation(
        &mut self,
        event: &CarryEventV1,
        mandate: &OkxLiquidationMandateV1,
        step: i64,
        before: &RiskReportV1,
        gate: OkxLiquidationGate,
    ) -> FinancialResult<()> {
        let basis = mandate.phase == OkxLiquidationPhaseV1::Basis;
        let mut quoted = Vec::with_capacity(mandate.legs.len());
        for (index, leg) in mandate.legs.iter().enumerate() {
            if let Some(quote) = self.quoted_okx_liquidation_leg(leg, event.available_at, basis)? {
                quoted.push((index, quote));
            }
        }
        quoted.sort_unstable_by_key(|(_, leg)| (leg.quote.symbol, leg.quote.liquidity_id));
        let mut groups = Vec::new();
        for (i, (source, quote)) in quoted.iter().enumerate() {
            if !basis {
                groups.extend(SearchGroup::new(&quoted, vec![(i, step)]));
                continue;
            }
            for (j, (other_source, other)) in quoted.iter().enumerate().skip(i + 1) {
                if quote.instrument == other.instrument
                    || quote.quote.side == other.quote.side
                    || mandate.legs[*source].expiry_at == mandate.legs[*other_source].expiry_at
                {
                    continue;
                }
                let left = &self.account.plan.instruments[quote.instrument.0 as usize];
                let right = &self.account.plan.instruments[other.instrument.0 as usize];
                let Some((a, b)) = equal_underlying_lot_ratio(left, right, step) else {
                    continue;
                };
                groups.extend(SearchGroup::new(&quoted, vec![(i, a), (j, b)]));
            }
        }

        let trials: i128 = groups
            .iter()
            .map(|group| i128::from(group.end - group.start + 1))
            .sum();
        if trials > MAX_OKX_LIQUIDATION_TRIALS_V1 as i128 {
            return invalid("OKX liquidation search exceeds the authorized preview budget");
        }

        let mut best: Option<(Self, SearchScore)> = None;
        for group in groups {
            for units in group.start..=group.end {
                let mut lots = 0_i128;
                let commands: Vec<_> = group
                    .indices_and_lots
                    .iter()
                    .map(|&(index, lot_step)| {
                        let (source, quote) = &quoted[index];
                        // The upper unit bound proved this product fits in i64.
                        let size = units * lot_step;
                        lots += i128::from(size);
                        okx_liquidation_command(&mandate.legs[*source], &quote.quote, size, basis)
                    })
                    .collect();
                let Some((workspace, headroom, stress)) =
                    self.preview_okx_liquidation(event, &commands, mandate, before, gate, false)?
                else {
                    continue;
                };
                let score = SearchScore {
                    headroom,
                    stress,
                    lots,
                };
                if best.as_ref().is_none_or(|(_, old)| score.better_than(old)) {
                    best = Some((workspace, score));
                }
            }
        }
        if let Some((workspace, _)) = best {
            self.install_order_transaction(workspace);
        }
        Ok(())
    }
}

fn equal_underlying_lot_ratio(
    left: &FinancialInstrumentV1,
    right: &FinancialInstrumentV1,
    step: i64,
) -> Option<(i64, i64)> {
    if left.settlement != right.settlement {
        return None;
    }
    let (a, a_scale) = underlying_lot(left)?;
    let (b, b_scale) = underlying_lot(right)?;
    let scale = a_scale.max(b_scale);
    let a = a.checked_mul(10_i128.checked_pow(scale - a_scale)?)?;
    let b = b.checked_mul(10_i128.checked_pow(scale - b_scale)?)?;
    let (mut high, mut low) = (a, b);
    while low != 0 {
        (high, low) = (low, high % low);
    }
    Some((
        i64::try_from(b / high).ok()?.checked_mul(step)?,
        i64::try_from(a / high).ok()?.checked_mul(step)?,
    ))
}

fn underlying_lot(instrument: &FinancialInstrumentV1) -> Option<(i128, u32)> {
    let quantity = instrument.quantity_quantum.step();
    let multiplier = instrument.multiplier;
    let amount = quantity
        .coefficient()
        .checked_mul(multiplier.coefficient())?;
    (amount > 0).then_some((amount, quantity.scale() + multiplier.scale()))
}
