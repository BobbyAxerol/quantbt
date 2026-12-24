use super::*;
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::liquidity_v1::{LiquidityLevelViewV1, LiquidityStateV1};

/// Borrow the actor's projection for one decision. Only the selected
/// rank needs its source clock. Neither clock is cached by the policy.
#[derive(Clone, Copy)]
pub(super) struct ReferenceLevels<'a> {
    pub rows: &'a [LiquidityLevelViewV1],
    pub source: Option<&'a LiquidityStateV1>,
    pub rules: Option<KnownRules<'a>>,
}

/// The instrument definition this actor knows, beside the one each report was
/// judged by. A refusal under an earlier definition says nothing about the
/// same order now. Absent while the definition has never changed.
#[derive(Clone, Copy)]
pub(crate) struct KnownRules<'a> {
    pub revision: u64,
    pub judged_by: &'a std::collections::BTreeMap<u64, u64>,
}

impl KnownRules<'_> {
    pub(super) fn already_judged(&self, report_id: u64) -> bool {
        self.judged_by
            .get(&report_id)
            .is_some_and(|judged| *judged >= self.revision)
    }
}

/// Price-encoding counts are quantized passively for the requested order side.
pub(super) fn quantize(value: i64, side: i8, multiple: i64) -> FinancialResult<i64> {
    if value <= 0 || multiple <= 0 || !matches!(side, -1 | 1) {
        return Err(Error::InvalidInput("algorithm price/grid"));
    }
    let remainder = value % multiple;
    let value = if side == 1 {
        value - remainder
    } else if remainder == 0 {
        value
    } else {
        value
            .checked_add(multiple - remainder)
            .ok_or(Error::Overflow)?
    };
    if value <= 0 {
        return Err(Error::InvalidInput("algorithm quantized zero price"));
    }
    Ok(value)
}

impl AlgorithmStateV1 {
    pub(super) fn resolve_reference(
        &mut self,
        reference: BboReferenceV1,
        at: i64,
        levels: ReferenceLevels<'_>,
        multiple: i64,
    ) -> FinancialResult<i64> {
        let side = if reference.same_side {
            self.spec.template.side
        } else {
            -self.spec.template.side
        };
        // Selection never consults available/consumed overlay. MAIN supplies
        // actor-visible source rows; invalid/missing ranks cannot be invented.
        let mut selected: Vec<_> = levels
            .rows
            .iter()
            .filter(|row| {
                row.symbol == self.spec.template.symbol
                    && row.side == side
                    && row.displayed_lots != 0
            })
            .take(1_001)
            .collect();
        if selected.len() > 1_000 {
            return Err(Error::Capacity);
        }
        selected.sort_by_key(|row| {
            if side == 1 {
                -i128::from(row.price_ticks)
            } else {
                i128::from(row.price_ticks)
            }
        });
        if selected
            .windows(2)
            .any(|pair| pair[0].price_ticks == pair[1].price_ticks)
        {
            return Err(Error::InvalidInput(
                "algorithm duplicate reference price level",
            ));
        }
        let row = selected
            .get(reference.level - 1)
            .ok_or(Error::InvalidInput("algorithm reference depth unavailable"))?;
        let observed_at = match levels.source {
            Some(source) => source.reference_observed_at(row)?,
            None => row.known_at,
        };
        let age = at.abs_diff(observed_at);
        if !row.valid
            || row.price_ticks <= 0
            || row.displayed_lots <= 0
            || observed_at > row.known_at
            || row.known_at > at
            || age > reference.maximum_age_ns as u64
        {
            return Err(Error::InvalidInput(
                "algorithm reference invalid/stale/unavailable",
            ));
        }
        let raw = row
            .price_ticks
            .checked_add(reference.offset_ticks)
            .ok_or(Error::Overflow)?;
        let result = quantize(raw, self.spec.template.side, multiple)?;
        self.push_trace(
            at,
            None,
            AlgorithmTraceKindV1::Reference {
                resolve: reference.resolve,
                side,
                level: reference.level,
                known_at: row.known_at,
                age_ns: age as i64, // bounded by the validated signed maximum
                price_ticks: result,
            },
        );
        Ok(result)
    }
}
