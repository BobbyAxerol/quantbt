//! One protection law for absolute V1 and actual-fill resolved policies.
use super::{state::AlgorithmStateV1, types::*, validation::count};
use crate::account::native_currency::FinancialResult;
#[cfg(test)]
mod tests;

pub(super) struct BracketRulesV1<'a> {
    pub source: TriggerSourceV1,
    pub stop_ticks: i64,
    pub stop_limit_ticks: Option<i64>,
    pub take_profits: &'a [ProfitTargetV1],
}

impl AlgorithmStateV1 {
    pub fn initialize_contingent_grid(&mut self, multiple: i64) -> FinancialResult<()> {
        if let Some(state) = &mut self.fill_bracket {
            state.bind_grid(multiple)?;
        }
        Ok(())
    }

    pub(super) fn reconcile_fill_bracket(&mut self, at: i64) -> FinancialResult<()> {
        if self.fill_bracket.is_none() {
            return Ok(());
        }
        let (filled, lots, _) = self.entry_totals()?;
        let full = filled == count(self.spec.template.demand) && lots > 0;
        let terminal = self
            .children
            .iter()
            .any(|child| child.role == AlgorithmChildRoleV1::Entry)
            && self
                .children
                .iter()
                .filter(|child| child.role == AlgorithmChildRoleV1::Entry)
                .all(|child| child.terminal);
        self.fill_bracket
            .as_mut()
            .expect("checked fill bracket")
            .reconcile(lots, full, terminal, at)
    }

    pub(super) fn bracket_oco(&self) -> Option<OcoCancelV1> {
        match &self.spec.policy {
            AlgorithmPolicyV1::Bracket { oco, .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { oco, .. } => Some(*oco),
            AlgorithmPolicyV1::FillBracket { spec } => Some(spec.oco),
            _ => None,
        }
    }

    pub(super) fn bracket_source(&self) -> Option<TriggerSourceV1> {
        match &self.spec.policy {
            AlgorithmPolicyV1::Bracket { source, .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { source, .. }
            | AlgorithmPolicyV1::Trailing { source, .. } => Some(*source),
            AlgorithmPolicyV1::FillBracket { spec } => Some(spec.source),
            _ => None,
        }
    }

    pub(super) fn bracket_rules(&self) -> Option<BracketRulesV1<'_>> {
        match &self.spec.policy {
            AlgorithmPolicyV1::Bracket {
                source,
                stop_ticks,
                stop_limit_ticks,
                take_profits,
                ..
            }
            | AlgorithmPolicyV1::BracketHandoffV2 {
                source,
                stop_ticks,
                stop_limit_ticks,
                take_profits,
                ..
            } => Some(BracketRulesV1 {
                source: *source,
                stop_ticks: *stop_ticks,
                stop_limit_ticks: *stop_limit_ticks,
                take_profits,
            }),
            AlgorithmPolicyV1::FillBracket { spec } => {
                self.fill_bracket
                    .as_ref()?
                    .resolved()
                    .map(|resolved| BracketRulesV1 {
                        source: spec.source,
                        stop_ticks: resolved.stop_ticks,
                        stop_limit_ticks: resolved.stop_limit_ticks,
                        take_profits: &resolved.take_profits,
                    })
            }
            _ => None,
        }
    }
}
