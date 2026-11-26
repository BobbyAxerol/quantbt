//! Piecewise-constant actual residual reduction; no fills or financial state.
use crate::account::native_currency::{FinancialErrorV1, FinancialResult};
use quantbt_domain::ids::{AccountId, CurrencyId};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ResidualIdentityV1 {
    pub account: AccountId,
    pub factor_id: u64,
    pub factor_unit: u8,
    pub risk_currency: CurrencyId,
}

#[derive(Clone, Copy, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ResidualObservationV1 {
    pub economic_at: i64,
    pub actual_delta: Option<f64>,
    pub target: f64,
    pub tolerance: f64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ResidualStatisticsV1 {
    pub valid_duration_ns: u128,
    pub unknown_duration_ns: u128,
    pub time_above_band_ns: u128,
    /// Residual factor units times seconds; never currency PnL.
    pub absolute_residual_time: f64,
    pub peak_absolute_residual: Option<f64>,
    pub observed_target_revisions: u64,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct ResidualAccumulatorV1 {
    pub identity: ResidualIdentityV1,
    last: Option<ResidualObservationV1>,
    statistics: ResidualStatisticsV1,
}

impl ResidualAccumulatorV1 {
    pub fn new(identity: ResidualIdentityV1) -> FinancialResult<Self> {
        if identity.factor_unit > 3 {
            return Err(FinancialErrorV1::InvalidInput("residual factor unit"));
        }
        Ok(Self {
            identity,
            last: None,
            statistics: ResidualStatisticsV1::default(),
        })
    }

    pub fn observe(
        &mut self,
        identity: ResidualIdentityV1,
        next: ResidualObservationV1,
    ) -> FinancialResult<()> {
        if identity != self.identity
            || !next.target.is_finite()
            || !next.tolerance.is_finite()
            || next.tolerance < 0.0
            || next.actual_delta.is_some_and(|v| !v.is_finite())
        {
            return Err(FinancialErrorV1::InvalidInput(
                "residual identity/observation",
            ));
        }
        let mut staged = self.statistics_through(next.economic_at)?;
        if let Some(last) = self.last {
            if next.target != last.target {
                staged.observed_target_revisions = staged
                    .observed_target_revisions
                    .checked_add(1)
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
        }
        if let Some(delta) = next.actual_delta {
            let residual = (delta - next.target).abs();
            if !residual.is_finite() {
                return Err(FinancialErrorV1::Overflow);
            }
            staged.peak_absolute_residual = Some(
                staged
                    .peak_absolute_residual
                    .map_or(residual, |p| p.max(residual)),
            );
        }
        self.last = Some(next);
        self.statistics = staged;
        Ok(())
    }

    /// Repeated reads never accrue time twice. No observation before the first
    /// registered boundary is inferred, and unpriceable intervals stay unknown.
    pub fn statistics_through(&self, economic_at: i64) -> FinancialResult<ResidualStatisticsV1> {
        let mut result = self.statistics;
        if let Some(last) = self.last {
            if economic_at < last.economic_at {
                return Err(FinancialErrorV1::InvalidInput(
                    "retrograde residual observation",
                ));
            }
            let ns = (i128::from(economic_at) - i128::from(last.economic_at)) as u128;
            if let Some(delta) = last.actual_delta {
                let residual = (delta - last.target).abs();
                result.valid_duration_ns = result
                    .valid_duration_ns
                    .checked_add(ns)
                    .ok_or(FinancialErrorV1::Overflow)?;
                result.absolute_residual_time += residual * (ns as f64 / 1_000_000_000.0);
                if residual > last.tolerance {
                    result.time_above_band_ns = result
                        .time_above_band_ns
                        .checked_add(ns)
                        .ok_or(FinancialErrorV1::Overflow)?;
                }
                if !result.absolute_residual_time.is_finite() {
                    return Err(FinancialErrorV1::Overflow);
                }
            } else {
                result.unknown_duration_ns = result
                    .unknown_duration_ns
                    .checked_add(ns)
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
        }
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id() -> ResidualIdentityV1 {
        ResidualIdentityV1 {
            account: AccountId(7),
            factor_id: 17,
            factor_unit: 0,
            risk_currency: CurrencyId(0),
        }
    }
    fn point(seconds: i64, delta: Option<f64>) -> ResidualObservationV1 {
        ResidualObservationV1 {
            economic_at: seconds * 1_000_000_000,
            actual_delta: delta,
            target: 0.0,
            tolerance: 0.1,
        }
    }
    #[test]
    fn golden_partial_hedge_integral_is_27_not_projected_zero() {
        let mut r = ResidualAccumulatorV1::new(id()).unwrap();
        for (t, delta) in [(10, 3.0), (16, 1.0), (22, 0.5), (28, 0.0)] {
            r.observe(id(), point(t, Some(delta))).unwrap();
        }
        let result = r.statistics_through(28_000_000_000).unwrap();
        assert_eq!(result.absolute_residual_time, 27.0);
        assert_eq!(result.peak_absolute_residual, Some(3.0));
        assert_eq!(result.time_above_band_ns, 18_000_000_000);
        assert_eq!(result.valid_duration_ns, 18_000_000_000);
        assert_eq!(result.unknown_duration_ns, 0);
        assert_eq!(result, r.statistics_through(28_000_000_000).unwrap());
    }
    #[test]
    fn missing_risk_is_unknown_and_target_revision_is_not_retroactive() {
        let mut r = ResidualAccumulatorV1::new(id()).unwrap();
        r.observe(id(), point(10, Some(2.0))).unwrap();
        r.observe(id(), point(12, None)).unwrap();
        let mut next = point(16, Some(2.0));
        next.target = 1.0;
        r.observe(id(), next).unwrap();
        let result = r.statistics_through(18_000_000_000).unwrap();
        assert_eq!(result.absolute_residual_time, 6.0);
        assert_eq!(result.unknown_duration_ns, 4_000_000_000);
        assert_eq!(result.valid_duration_ns, 4_000_000_000);
        assert_eq!(result.observed_target_revisions, 1);
    }
    #[test]
    fn invalid_identity_time_or_numeric_input_preserves_reducer() {
        let mut r = ResidualAccumulatorV1::new(id()).unwrap();
        r.observe(id(), point(10, Some(2.0))).unwrap();
        let before = r.clone();
        let mut other = id();
        other.risk_currency = CurrencyId(1);
        assert!(r.observe(other, point(12, Some(2.0))).is_err());
        assert_eq!(r, before);
        assert!(r.observe(id(), point(9, Some(2.0))).is_err());
        assert_eq!(r, before);
        assert!(r.observe(id(), point(12, Some(f64::NAN))).is_err());
        assert_eq!(r, before);
    }
}
