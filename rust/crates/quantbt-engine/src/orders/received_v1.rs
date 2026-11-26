//! Client-known projection of committed facts, not another financial authority.
//! No fee, PnL, margin, basis or fill equation is evaluated here.

use crate::account::native_currency::{
    BalanceKeyV1, FinancialEffectsV1, FinancialErrorV1, FinancialResult, FinancialStateV1,
    PositionKeyV1,
};
use std::collections::BTreeMap;
#[path = "received_valuation.rs"]
mod valuation;

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ReceivedFinancialFactV1 {
    pub report_id: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub received_at: i64,
    pub effects: FinancialEffectsV1,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ReceivedProjectionV1 {
    /// Wider transient counts permit out-of-order receipts without wrapping.
    /// Consumers must expose validity if a known sum does not fit its i64 unit.
    pub balances: BTreeMap<BalanceKeyV1, [i128; 7]>,
    pub positions: BTreeMap<PositionKeyV1, i128>,
    pub as_of: i64,
    delivered: BTreeMap<u64, ReceivedFinancialFactV1>,
    maximum_reports: usize,
}

impl ReceivedProjectionV1 {
    pub fn new(
        opening: &FinancialStateV1,
        as_of: i64,
        maximum_reports: usize,
    ) -> FinancialResult<Self> {
        if maximum_reports == 0 || maximum_reports > 1_000_000 {
            return Err(FinancialErrorV1::InvalidInput(
                "received projection capacity",
            ));
        }
        Ok(Self {
            balances: opening
                .balances
                .iter()
                .map(|(&key, balance)| (key, balance.fields().map(i128::from)))
                .collect(),
            positions: opening
                .positions
                .iter()
                .map(|(&key, position)| (key, i128::from(position.lots)))
                .collect(),
            as_of,
            delivered: BTreeMap::new(),
            maximum_reports,
        })
    }

    pub fn delivered_count(&self) -> usize {
        self.delivered.len()
    }

    /// Call only after the native owner has successfully committed the original
    /// effects. Delivery folds those facts, never recomputes their economics.
    pub fn deliver(&mut self, fact: ReceivedFinancialFactV1, cutoff: i64) -> FinancialResult<bool> {
        if let Some(old) = self.delivered.get(&fact.report_id) {
            return if old == &fact {
                Ok(false)
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        if self.delivered.len() >= self.maximum_reports {
            return Err(FinancialErrorV1::Capacity);
        }
        if fact.available_at < fact.economic_at
            || fact.received_at < fact.available_at
            || cutoff < fact.received_at
            || cutoff < self.as_of
        {
            return Err(FinancialErrorV1::InvalidInput(
                "received projection frontier",
            ));
        }
        let mut balances = Vec::with_capacity(fact.effects.balances.len());
        let mut positions = Vec::with_capacity(fact.effects.positions.len());
        for effect in &fact.effects.balances {
            if balances.iter().any(|(key, _)| key == &effect.key) {
                return Err(FinancialErrorV1::InvalidInput(
                    "duplicate received balance effect",
                ));
            }
            let mut known = self.balances.get(&effect.key).copied().unwrap_or([0; 7]);
            for ((value, before), after) in known
                .iter_mut()
                .zip(effect.before.fields())
                .zip(effect.after.fields())
            {
                *value = value
                    .checked_add(i128::from(after) - i128::from(before))
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
            balances.push((effect.key, known));
        }
        for effect in &fact.effects.positions {
            if positions.iter().any(|(key, _)| key == &effect.key) {
                return Err(FinancialErrorV1::InvalidInput(
                    "duplicate received position effect",
                ));
            }
            let known = self
                .positions
                .get(&effect.key)
                .copied()
                .unwrap_or(0)
                .checked_add(i128::from(effect.after.lots) - i128::from(effect.before.lots))
                .ok_or(FinancialErrorV1::Overflow)?;
            positions.push((effect.key, known));
        }
        self.balances.extend(balances);
        self.positions.extend(positions);
        self.as_of = cutoff;
        self.delivered.insert(fact.report_id, fact);
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::account::native_currency::{FinancialPositionEffectV1, FinancialPositionV1};
    use quantbt_domain::ids::{AccountId, InstrumentId};

    fn opening() -> FinancialStateV1 {
        FinancialStateV1 {
            balances: BTreeMap::new(),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        }
    }
    fn fact(id: u64, before: i64, after: i64, received: i64) -> ReceivedFinancialFactV1 {
        ReceivedFinancialFactV1 {
            report_id: id,
            economic_at: 10,
            available_at: 10,
            received_at: received,
            effects: FinancialEffectsV1 {
                balances: Vec::new(),
                positions: vec![FinancialPositionEffectV1 {
                    key: (AccountId(0), InstrumentId(0)),
                    before: FinancialPositionV1 {
                        lots: before,
                        ..Default::default()
                    },
                    after: FinancialPositionV1 {
                        lots: after,
                        ..Default::default()
                    },
                }],
            },
        }
    }
    #[test]
    fn fill_at_ten_is_unknown_before_receive_twelve() {
        let mut view = ReceivedProjectionV1::new(&opening(), 0, 10).unwrap();
        let before = view.clone();
        assert!(view.deliver(fact(1, 0, 3, 12), 11).is_err());
        assert_eq!(view, before);
        assert!(view.deliver(fact(1, 0, 3, 12), 12).unwrap());
        assert_eq!(view.positions[&(AccountId(0), InstrumentId(0))], 3);
        assert!(!view.deliver(fact(1, 0, 3, 12), 12).unwrap());
        assert_eq!(view.delivered_count(), 1);
    }
    #[test]
    fn out_of_order_reports_do_not_import_an_unreceived_before_state() {
        let mut view = ReceivedProjectionV1::new(&opening(), 0, 10).unwrap();
        view.deliver(fact(2, 3, 4, 12), 12).unwrap();
        assert_eq!(view.positions[&(AccountId(0), InstrumentId(0))], 1);
        view.deliver(fact(1, 0, 3, 14), 14).unwrap();
        assert_eq!(view.positions[&(AccountId(0), InstrumentId(0))], 4);
        let before = view.clone();
        assert_eq!(
            view.deliver(fact(1, 0, 4, 14), 14),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        assert_eq!(view, before);
    }
    #[test]
    fn report_capacity_is_explicit_not_silent_eviction() {
        let mut view = ReceivedProjectionV1::new(&opening(), 0, 1).unwrap();
        view.deliver(fact(1, 0, 3, 12), 12).unwrap();
        let before = view.clone();
        assert_eq!(
            view.deliver(fact(2, 3, 4, 14), 14),
            Err(FinancialErrorV1::Capacity)
        );
        assert_eq!(view, before);
    }
}
