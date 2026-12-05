//! Frozen-actual-state risk, subordinate to native-currency full valuation.
//! No pricing model, surface, strategy, financial mutation or persistent cache
//! lives here. Option mark derivatives and shocked marks come from the caller's
//! declared model/source (for example the existing Python Black76 model).

use quantbt_domain::ids::AccountId;
use std::collections::BTreeSet;

use crate::account::native_currency::{
    FinancialAccountV1, FinancialErrorV1, FinancialProductV1, FinancialResult,
    FinancialValuationFrameV1, FinancialValuationIssueV1, FinancialValuationV1,
    split_position_key_v1,
};

pub const PRODUCT_FACTOR_UNIT_PRICE_V1: u8 = 0;
pub const PRODUCT_FACTOR_UNIT_VOLATILITY_V1: u8 = 1;
pub const PRODUCT_FACTOR_UNIT_TIME_YEAR_V1: u8 = 2;
pub const PRODUCT_FACTOR_UNIT_FX_V1: u8 = 3;

pub const PRODUCT_RISK_STATUS_OK_V1: u8 = 0;
pub const PRODUCT_RISK_STATUS_MISSING_V1: u8 = 1;
pub const PRODUCT_RISK_STATUS_UNAVAILABLE_V1: u8 = 2;
pub const PRODUCT_RISK_STATUS_STALE_V1: u8 = 3;
pub const PRODUCT_RISK_STATUS_NONDIFFERENTIABLE_V1: u8 = 4;

pub const PRODUCT_RISK_MAX_FACTORS_V1: usize = 64;
pub const PRODUCT_RISK_MAX_SCENARIOS_V1: usize = 1024;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductFactorV1 {
    pub factor_id: u64,
    /// 0: price unit, 1: absolute volatility unit, 2: year, 3: FX-rate unit.
    /// Conversion to vega per vol point belongs at the reporting boundary.
    pub unit: u8,
    pub available_at: i64,
    pub economic_at: i64,
    pub maximum_age_ns: i64,
    /// False at an expiry/payoff kink or other nondifferentiable model point.
    pub smooth: bool,
    /// Dense currency-ID order, derivatives of native-to-reporting FX.
    pub fx_d1: Vec<Option<f64>>,
    pub fx_d2: Vec<Option<f64>>,
    /// Dense instrument-ID order, derivatives of the supplied native mark.
    /// These are mark derivatives, not already quantity-scaled NAV Greeks.
    pub mark_d1: Vec<Option<f64>>,
    pub mark_d2: Vec<Option<f64>>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductRiskRequestV1 {
    pub factors: Vec<ProductFactorV1>,
    /// Full hypothetical frames at the same knowledge frontier and numeraire.
    /// A model time/volatility shock changes marks, not observed future data.
    pub scenarios: Vec<(u64, FinancialValuationFrameV1)>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductFactorResultV1 {
    pub factor_id: u64,
    pub unit: u8,
    /// Reporting-currency NAV per factor unit (gamma per squared unit).
    pub delta: Option<f64>,
    pub gamma: Option<f64>,
    /// See PRODUCT_RISK_STATUS_*_V1. Non-OK always has both Greeks absent.
    pub status: u8,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductRiskOutputV1 {
    pub base_nav: Option<f64>,
    pub factors: Vec<ProductFactorResultV1>,
    /// Scenario NAV, not PnL and not a local Taylor approximation.
    pub scenarios: Vec<(u64, Option<f64>)>,
}

/// All value amounts come from `full_valuation`; only their derivatives are
/// assembled here. For each native value V and FX X, the contributions are
/// V'X + VX' and V''X + 2V'X' + VX''. Wallet V includes custody, principal,
/// interest and claims exactly once through `NativeExposureV1::net_actual`.
///
/// A required None derivative means missing, never an assumed zero. Entries
/// unrelated to actual nonzero exposures need not be supplied. Reporting-FX
/// derivatives, if supplied, must be zero because the numeraire is fixed.
/// Invalid contracts and nonfinite arithmetic return errors. Future/stale
/// inputs and nonsmooth points return absent Greeks with explicit status.
/// No cached result can hide a changed frame, knowledge frontier or FX input.
pub fn evaluate_product_risk_v1(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    request: &ProductRiskRequestV1,
) -> FinancialResult<ProductRiskOutputV1> {
    evaluate_scoped_risk(account, frame, request, None)
}

/// The same whole-value derivative law restricted to a physical account.
/// This is not collateral netting and never constructs a second account book.
pub fn evaluate_account_product_risk_v1(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    request: &ProductRiskRequestV1,
    physical: AccountId,
) -> FinancialResult<ProductRiskOutputV1> {
    if !account.plan.accounts.contains(&physical) {
        return Err(FinancialErrorV1::UnknownAccount);
    }
    evaluate_scoped_risk(account, frame, request, Some(physical))
}

fn evaluate_scoped_risk(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    request: &ProductRiskRequestV1,
    physical: Option<AccountId>,
) -> FinancialResult<ProductRiskOutputV1> {
    validate_request(account, frame, request)?;
    let mut base = account.full_valuation(frame)?;
    if let Some(id) = physical {
        base.nav = base.accounts.get(&id).copied().flatten();
        base.exposures.retain(|e| e.account == id);
        base.positions.retain(|p| p.key.0 == id);
    }
    let mut scenarios = Vec::with_capacity(request.scenarios.len());
    for (id, scenario) in &request.scenarios {
        let value = account.full_valuation(scenario)?;
        scenarios.push((
            *id,
            physical.map_or(value.nav, |p| value.accounts.get(&p).copied().flatten()),
        ));
    }
    let mut factors = Vec::with_capacity(request.factors.len());
    for factor in &request.factors {
        factors.push(evaluate_factor(account, frame, &base, factor)?);
    }
    Ok(ProductRiskOutputV1 {
        base_nav: base.nav,
        factors,
        scenarios,
    })
}

fn validate_request(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    request: &ProductRiskRequestV1,
) -> FinancialResult<()> {
    if request.factors.len() > PRODUCT_RISK_MAX_FACTORS_V1
        || request.scenarios.len() > PRODUCT_RISK_MAX_SCENARIOS_V1
    {
        return Err(FinancialErrorV1::Capacity);
    }
    let currencies = account.plan.currencies.len();
    let instruments = account.plan.instruments.len();
    let mut factor_ids = BTreeSet::new();
    for factor in &request.factors {
        if !factor_ids.insert(factor.factor_id) {
            return Err(FinancialErrorV1::InvalidInput("duplicate risk factor ID"));
        }
        if factor.unit > PRODUCT_FACTOR_UNIT_FX_V1
            || factor.fx_d1.len() != currencies
            || factor.fx_d2.len() != currencies
            || factor.mark_d1.len() != instruments
            || factor.mark_d2.len() != instruments
        {
            return Err(FinancialErrorV1::InvalidInput(
                "risk factor unit/dimensions",
            ));
        }
        if factor.maximum_age_ns < 0 || factor.available_at < factor.economic_at {
            return Err(FinancialErrorV1::InvalidInput("risk factor timestamps"));
        }
        if factor
            .fx_d1
            .iter()
            .chain(&factor.fx_d2)
            .chain(&factor.mark_d1)
            .chain(&factor.mark_d2)
            .flatten()
            .any(|value| !value.is_finite())
        {
            return Err(FinancialErrorV1::InvalidInput("risk factor derivative"));
        }
        let reporting = frame.reporting_currency.0 as usize;
        if factor
            .fx_d1
            .get(reporting)
            .into_iter()
            .chain(factor.fx_d2.get(reporting))
            .flatten()
            .any(|value| *value != 0.0)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "risk FX numeraire derivative",
            ));
        }
    }
    let mut scenario_ids = BTreeSet::new();
    for (id, scenario) in &request.scenarios {
        if !scenario_ids.insert(*id) {
            return Err(FinancialErrorV1::InvalidInput("duplicate risk scenario ID"));
        }
        if scenario.reporting_currency != frame.reporting_currency {
            return Err(FinancialErrorV1::InvalidInput("risk scenario numeraire"));
        }
        if scenario.as_of != frame.as_of {
            return Err(FinancialErrorV1::InvalidInput(
                "risk scenario knowledge frontier",
            ));
        }
    }
    Ok(())
}

fn absent(factor: &ProductFactorV1, status: u8) -> ProductFactorResultV1 {
    ProductFactorResultV1 {
        factor_id: factor.factor_id,
        unit: factor.unit,
        delta: None,
        gamma: None,
        status,
    }
}

fn base_status(base: &FinancialValuationV1) -> u8 {
    // Unavailable takes precedence over stale, which takes precedence over
    // missing if the full valuation reports more than one kind of issue.
    if base.issues.iter().any(|issue| {
        matches!(
            issue,
            FinancialValuationIssueV1::UnavailableFx(_)
                | FinancialValuationIssueV1::UnavailableMark(_)
        )
    }) {
        PRODUCT_RISK_STATUS_UNAVAILABLE_V1
    } else if base.issues.iter().any(|issue| {
        matches!(
            issue,
            FinancialValuationIssueV1::StaleFx(_) | FinancialValuationIssueV1::StaleMark(_)
        )
    }) {
        PRODUCT_RISK_STATUS_STALE_V1
    } else {
        PRODUCT_RISK_STATUS_MISSING_V1
    }
}

fn evaluate_factor(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    base: &FinancialValuationV1,
    factor: &ProductFactorV1,
) -> FinancialResult<ProductFactorResultV1> {
    if factor.available_at > frame.as_of || factor.economic_at > frame.as_of {
        return Ok(absent(factor, PRODUCT_RISK_STATUS_UNAVAILABLE_V1));
    }
    if i128::from(frame.as_of) - i128::from(factor.economic_at) > i128::from(factor.maximum_age_ns)
    {
        return Ok(absent(factor, PRODUCT_RISK_STATUS_STALE_V1));
    }
    if !factor.smooth {
        return Ok(absent(factor, PRODUCT_RISK_STATUS_NONDIFFERENTIABLE_V1));
    }
    if base.nav.is_none() {
        return Ok(absent(factor, base_status(base)));
    }

    let mut delta = 0.0;
    let mut gamma = 0.0;
    for exposure in &base.exposures {
        if exposure.net_actual == 0.0 {
            continue;
        }
        let currency = exposure.currency.0 as usize;
        let (Some(d1), Some(d2)) = (factor.fx_d1[currency], factor.fx_d2[currency]) else {
            return Ok(absent(factor, PRODUCT_RISK_STATUS_MISSING_V1));
        };
        delta = finite(delta + finite(exposure.net_actual * d1)?)?;
        gamma = finite(gamma + finite(exposure.net_actual * d2)?)?;
    }
    for position in &base.positions {
        let (_, instrument, _) = split_position_key_v1(position.key)?;
        let instrument = instrument.0 as usize;
        let currency = position.settlement.0 as usize;
        let (Some(mark_d1), Some(mark_d2), Some(fx_d1), Some(fx_d2)) = (
            factor.mark_d1[instrument],
            factor.mark_d2[instrument],
            factor.fx_d1[currency],
            factor.fx_d2[currency],
        ) else {
            return Ok(absent(factor, PRODUCT_RISK_STATUS_MISSING_V1));
        };
        let (Some(native), Some(mark), Some(fx)) = (
            position.economic_value_native,
            frame.instrument_marks[instrument],
            frame.fx_to_reporting[currency],
        ) else {
            return Ok(absent(factor, PRODUCT_RISK_STATUS_MISSING_V1));
        };
        let units = position.multiplier_units;
        let (native_d1, native_d2) = match account.plan.instruments[instrument].product {
            FinancialProductV1::Linear | FinancialProductV1::Premium => {
                (finite(units * mark_d1)?, finite(units * mark_d2)?)
            }
            FinancialProductV1::Inverse => {
                if mark.value <= 0.0 {
                    return Err(FinancialErrorV1::InvalidInput("inverse risk mark domain"));
                }
                let slope = finite(units / mark.value / mark.value)?;
                let curvature = finite(-2.0 * slope / mark.value)?;
                (
                    finite(slope * mark_d1)?,
                    finite(finite(curvature * mark_d1 * mark_d1)? + finite(slope * mark_d2)?)?,
                )
            }
        };
        let first = finite(finite(native_d1 * fx.value)? + finite(native * fx_d1)?)?;
        let second = finite(
            finite(native_d2 * fx.value)?
                + finite(2.0 * native_d1 * fx_d1)?
                + finite(native * fx_d2)?,
        )?;
        delta = finite(delta + first)?;
        gamma = finite(gamma + second)?;
    }
    Ok(ProductFactorResultV1 {
        factor_id: factor.factor_id,
        unit: factor.unit,
        delta: Some(delta),
        gamma: Some(gamma),
        status: PRODUCT_RISK_STATUS_OK_V1,
    })
}

fn finite(value: f64) -> FinancialResult<f64> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(FinancialErrorV1::Overflow)
    }
}
