//! Market facts delivered by source delta, never a copy of hidden physical state.
use crate::account::native_currency::*;
use quantbt_domain::ids::CurrencyId;

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct PackageFrameDeltaV1 {
    pub display_currency: CurrencyId,
    pub fx: Vec<(usize, Option<FinancialPriceV1>)>,
    pub marks: Vec<(usize, Option<FinancialPriceV1>)>,
}
fn eligible_replace(old: Option<FinancialPriceV1>, new: Option<FinancialPriceV1>) -> bool {
    new.is_none()
        || old.is_none_or(|old| new.is_some_and(|new| new.available_at >= old.available_at))
}
impl PackageFrameDeltaV1 {
    pub fn preserve_newer_known(
        incoming: &mut FinancialValuationFrameV1,
        known: &FinancialValuationFrameV1,
        packet_at: i64,
    ) -> FinancialResult<()> {
        if incoming.reporting_currency != known.reporting_currency
            || incoming.fx_to_reporting.len() != known.fx_to_reporting.len()
            || incoming.instrument_marks.len() != known.instrument_marks.len()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "risk packet knowledge binding",
            ));
        }
        for (new, old) in incoming
            .fx_to_reporting
            .iter_mut()
            .zip(&known.fx_to_reporting)
            .chain(
                incoming
                    .instrument_marks
                    .iter_mut()
                    .zip(&known.instrument_marks),
            )
        {
            if old.is_some_and(|p| p.available_at > new.map_or(packet_at, |p| p.available_at)) {
                *new = *old;
            }
        }
        Ok(())
    }
    pub fn between(
        before: &FinancialValuationFrameV1,
        after: &FinancialValuationFrameV1,
    ) -> FinancialResult<Self> {
        if before.reporting_currency != after.reporting_currency
            || before.fx_to_reporting.len() != after.fx_to_reporting.len()
            || before.instrument_marks.len() != after.instrument_marks.len()
        {
            return Err(FinancialErrorV1::InvalidInput(
                "package market frame identity",
            ));
        }
        Ok(Self {
            display_currency: after.reporting_currency,
            fx: before
                .fx_to_reporting
                .iter()
                .zip(&after.fx_to_reporting)
                .enumerate()
                .filter_map(|(i, (a, b))| (a != b).then_some((i, *b)))
                .collect(),
            marks: before
                .instrument_marks
                .iter()
                .zip(&after.instrument_marks)
                .enumerate()
                .filter_map(|(i, (a, b))| (a != b).then_some((i, *b)))
                .collect(),
        })
    }
    pub fn apply_display(
        &self,
        known: &mut FinancialValuationFrameV1,
        at: i64,
    ) -> FinancialResult<()> {
        if known.reporting_currency != self.display_currency {
            return Err(FinancialErrorV1::InvalidInput("received display identity"));
        }
        for &(i, p) in &self.fx {
            let row = known
                .fx_to_reporting
                .get_mut(i)
                .ok_or(FinancialErrorV1::UnknownCurrency)?;
            if eligible_replace(*row, p) {
                *row = p;
            }
        }
        for &(i, p) in &self.marks {
            let row = known
                .instrument_marks
                .get_mut(i)
                .ok_or(FinancialErrorV1::UnknownInstrument)?;
            if eligible_replace(*row, p) {
                *row = p;
            }
        }
        known.as_of = at;
        Ok(())
    }
    pub fn apply_risk(
        &self,
        display: &FinancialValuationFrameV1,
        risk: &mut FinancialValuationFrameV1,
        at: i64,
    ) -> FinancialResult<()> {
        if display.reporting_currency != self.display_currency
            || display.fx_to_reporting.len() != risk.fx_to_reporting.len()
        {
            return Err(FinancialErrorV1::InvalidInput("package risk FX binding"));
        }
        if !self.fx.is_empty() {
            let reference = display.fx_to_reporting[risk.reporting_currency.0 as usize];
            for (i, row) in risk.fx_to_reporting.iter_mut().enumerate() {
                let next = if i == risk.reporting_currency.0 as usize {
                    Some(FinancialPriceV1 {
                        value: 1.,
                        economic_at: at,
                        available_at: at,
                        revision: 0,
                        maximum_age_ns: i64::MAX,
                    })
                } else {
                    cross_price(display.fx_to_reporting[i], reference)?
                };
                if eligible_replace(*row, next) {
                    *row = next;
                }
            }
        }
        for &(i, p) in &self.marks {
            let row = risk
                .instrument_marks
                .get_mut(i)
                .ok_or(FinancialErrorV1::UnknownInstrument)?;
            if eligible_replace(*row, p) {
                *row = p;
            }
        }
        risk.as_of = at;
        Ok(())
    }
}
fn cross_price(
    a: Option<FinancialPriceV1>,
    b: Option<FinancialPriceV1>,
) -> FinancialResult<Option<FinancialPriceV1>> {
    let (Some(a), Some(b)) = (a, b) else {
        return Ok(None);
    };
    if a.value <= 0. || b.value <= 0. {
        return Err(FinancialErrorV1::InvalidInput(
            "package risk FX source domain",
        ));
    }
    let economic = a.economic_at.max(b.economic_at);
    let available = a.available_at.max(b.available_at);
    let expires = (i128::from(a.economic_at) + i128::from(a.maximum_age_ns))
        .min(i128::from(b.economic_at) + i128::from(b.maximum_age_ns));
    if expires < i128::from(available) {
        return Ok(None);
    }
    let value = a.value / b.value;
    if !value.is_finite() || value <= 0. {
        return Err(FinancialErrorV1::Overflow);
    }
    let age = (expires - i128::from(economic)).min(i128::from(i64::MAX));
    Ok(Some(FinancialPriceV1 {
        value,
        economic_at: economic,
        available_at: available,
        revision: a.revision.max(b.revision),
        maximum_age_ns: age as i64,
    }))
}
#[cfg(test)]
mod tests {
    use super::*;
    fn price(v: f64, t: i64) -> Option<FinancialPriceV1> {
        Some(FinancialPriceV1 {
            value: v,
            economic_at: t,
            available_at: t,
            revision: 1,
            maximum_age_ns: 100,
        })
    }
    fn frame() -> FinancialValuationFrameV1 {
        FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: CurrencyId(0),
            fx_to_reporting: vec![price(1., 0), price(10., 0)],
            instrument_marks: vec![price(10., 0)],
            collateral_haircuts: vec![1.; 2],
            locked_collateral_eligible: vec![false; 2],
            profile_revision: 1,
        }
    }
    #[test]
    fn unrelated_carry_cannot_revert_newer_explicit_risk_snapshot() {
        let display = frame();
        let delta = PackageFrameDeltaV1::between(&display, &display).unwrap();
        let mut risk = display.clone();
        risk.instrument_marks[0] = price(20., 5);
        delta.apply_risk(&display, &mut risk, 6).unwrap();
        assert_eq!(risk.instrument_marks[0], price(20., 5));
    }
    #[test]
    fn received_delta_does_not_import_hidden_mark() {
        let initial = frame();
        let mut physical = initial.clone();
        physical.instrument_marks[0] = price(20., 5);
        let mut after = physical.clone();
        after.fx_to_reporting[1] = price(11., 6);
        let delta = PackageFrameDeltaV1::between(&physical, &after).unwrap();
        let mut client = initial.clone();
        delta.apply_display(&mut client, 7).unwrap();
        let mut risk = initial;
        delta.apply_risk(&client, &mut risk, 7).unwrap();
        assert_eq!(risk.instrument_marks[0], price(10., 0));
        assert_eq!(risk.fx_to_reporting[1].unwrap().value, 11.);
    }
    #[test]
    fn risk_numeraire_is_independent_of_display_fx() {
        let mut display = frame();
        display.reporting_currency = CurrencyId(1);
        display.fx_to_reporting = vec![price(0.8, 5), price(1., 5)];
        let before = frame();
        let delta = PackageFrameDeltaV1 {
            display_currency: CurrencyId(1),
            fx: vec![(0, price(0.8, 5))],
            marks: vec![],
        };
        let mut risk = before;
        delta.apply_risk(&display, &mut risk, 5).unwrap();
        assert_eq!(risk.fx_to_reporting[0].unwrap().value, 1.);
        assert_eq!(risk.fx_to_reporting[1].unwrap().value, 1.25);
    }
}
