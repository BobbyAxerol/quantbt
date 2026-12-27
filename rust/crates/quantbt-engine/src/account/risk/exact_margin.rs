//! Recompute collateral and margin of a large account from its native inputs.
//!
//! The report keeps its doubles. This pass runs only when the account is so
//! large that one unit of its money can disappear in them.
use super::{
    exact::{ExactV1, is_traded_price},
    tiered,
    types::*,
    validation::current_price,
};
use crate::account::native_currency::*;
use quantbt_domain::ids::{AccountId, CurrencyId};

/// Collateral less margin, kept beyond one double.
#[derive(Clone, Debug, PartialEq)]
pub struct RiskExactMarginV1 {
    nav: ExactV1,
    collateral: ExactV1,
    initial: ExactV1,
    maintenance: ExactV1,
    /// Stressed NAV and collateral in request order.
    stressed: Vec<(ExactV1, ExactV1)>,
    /// What an averaged entry price has already lost.
    rounding: f64,
}

impl RiskExactMarginV1 {
    pub(crate) fn rounding(&self) -> f64 {
        self.rounding
    }

    /// Margin less collateral. Two parts carry about 32 digits, so what is
    /// left below that is not money.
    fn gap(&self, margin: ExactV1) -> f64 {
        let gap = margin.minus(self.collateral).value();
        let noise = 1e-28 * (margin.value().abs() + self.collateral.value().abs());
        if gap.abs() <= noise { 0.0 } else { gap }
    }

    pub(crate) fn initial_gap(&self) -> f64 {
        self.gap(self.initial)
    }

    pub(crate) fn maintenance_gap(&self) -> f64 {
        self.gap(self.maintenance)
    }

    /// How much `new` holds less collateral than `self`.
    pub(crate) fn collateral_drop(&self, new: &Self) -> f64 {
        self.collateral.minus(new.collateral).value()
    }

    /// How much more margin `new` needs than `self`: initial, maintenance.
    pub(crate) fn margin_growth(&self, new: &Self) -> (f64, f64) {
        (
            new.initial.minus(self.initial).value(),
            new.maintenance.minus(self.maintenance).value(),
        )
    }

    fn is_finite(&self) -> bool {
        [self.nav, self.collateral, self.initial, self.maintenance]
            .iter()
            .chain(self.stressed.iter().flat_map(|(a, b)| [a, b]))
            .all(|value| value.is_finite())
            && self.rounding.is_finite()
    }
}

/// Whether one unit of the account's money can vanish in the doubles that
/// decide its margin. The factors are generous: a needless pass is only slower.
/// Members of a pool answer alike, because the pool needs all of them or none.
pub(super) fn is_needed(
    account: &FinancialAccountV1,
    base: &FinancialValuationV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    collateral: f64,
    margin: (f64, f64),
) -> FinancialResult<bool> {
    let fx = &request.frame.fx_to_reporting;
    let rate = |currency: CurrencyId| fx[currency.0 as usize].map_or(0.0, |price| price.value);
    let pool = profile.method.pool_id();
    let counts = |id: AccountId| {
        id == profile.account
            || pool.is_some()
                && request
                    .profiles
                    .iter()
                    .any(|row| row.account == id && row.method.pool_id() == pool)
    };
    // The margin of one member must not decide for that member alone.
    let mut amount = if pool.is_some() {
        0.0
    } else {
        collateral.abs() + margin.0.abs() + margin.1.abs()
    };
    for row in base.exposures.iter().filter(|row| counts(row.account)) {
        let owned = row.available.abs() + row.reserved.abs() + row.locked.abs();
        let owed = row.principal + row.interest + row.payable + row.receivable;
        amount += (owned + owed) * rate(row.currency);
    }
    for row in base.positions.iter().filter(|row| counts(row.key.0)) {
        let (_, instrument, _) = split_position_key_v1(row.key)?;
        let index = instrument.0 as usize;
        let mark = request.frame.instrument_marks[index].map_or(0.0, |price| price.value);
        let exposure = match account.plan.instruments[index].product {
            FinancialProductV1::Inverse if mark != 0.0 => row.multiplier_units / mark,
            _ => row.multiplier_units * mark,
        };
        let value = row.economic_value_native.unwrap_or(0.0);
        amount += (exposure.abs() + value.abs()) * rate(row.settlement);
    }
    let mut least = f64::INFINITY;
    for (index, spec) in account.plan.currencies.iter().enumerate() {
        if let Some(fx) = fx[index] {
            least = least.min(native_float(spec, 1)? * fx.value);
        }
    }
    let noise = 32.0 * f64::EPSILON * amount;
    let gap = (margin.0 - collateral)
        .abs()
        .min((margin.1 - collateral).abs());
    let averaged =
        account.state.positions.iter().any(|(key, pos)| {
            counts(key.0) && pos.lots != 0 && !is_traded_price(pos.average_entry)
        });
    // A pool decides on the sum, so no member is far from its limit.
    // An averaged entry price may lose more than one unit when booked by a close or reversal.
    Ok(noise > 0.5 * least && (pool.is_some() || averaged || gap <= noise + least))
}

struct Values {
    nav: ExactV1,
    collateral: ExactV1,
    gross: ExactV1,
    rounding: f64,
}

fn values(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    profile: &RiskProfileV1,
    shock: Option<&[f64]>,
) -> FinancialResult<Option<Values>> {
    let mut total = Values {
        nav: ExactV1::ZERO,
        collateral: ExactV1::ZERO,
        gross: ExactV1::ZERO,
        rounding: 0.0,
    };
    let price = |value| current_price(value, frame.as_of).map(ExactV1::written);
    for ((owner, currency), balance) in &account.state.balances {
        if *owner != profile.account || balance.fields().iter().all(|count| *count == 0) {
            continue;
        }
        let index = currency.0 as usize;
        let Some(fx) = price(frame.fx_to_reporting[index]) else {
            return Ok(None);
        };
        let unit = ExactV1::decimal(account.plan.currencies[index].quantum.step()).times(fx);
        total.nav = total
            .nav
            .plus(ExactV1::integer(i128::from(balance.net()?)).times(unit));
        let schedule = profile
            .collateral
            .iter()
            .find(|row| row.currency == *currency);
        let wide = |count: i64| i128::from(count);
        let mut positive = wide(balance.available.max(0)) + wide(balance.reserved.max(0));
        if schedule.is_some_and(|row| row.locked_eligible) {
            positive += wide(balance.locked.max(0));
        }
        let negative = wide(balance.available.min(0))
            + wide(balance.reserved.min(0))
            + wide(balance.locked.min(0))
            - wide(balance.principal)
            - wide(balance.interest)
            - wide(balance.payable);
        let step = ExactV1::decimal(account.plan.currencies[index].quantum.step());
        let eligible = schedule
            .map_or(ExactV1::ZERO, |row| {
                discounted(ExactV1::integer(positive).times(step), row)
            })
            .times(shock.map_or(ExactV1::float(1.0), |row| ExactV1::written(row[index])));
        total.collateral = total
            .collateral
            .plus(eligible.times(fx))
            .plus(ExactV1::integer(negative).times(unit));
    }
    for (key, position) in &account.state.positions {
        if key.0 != profile.account || position.lots == 0 {
            continue;
        }
        let (_, instrument, _) = split_position_key_v1(*key)?;
        let index = instrument.0 as usize;
        let definition = &account.plan.instruments[index];
        let (Some(mark), Some(fx)) = (
            price(frame.instrument_marks[index]),
            price(frame.fx_to_reporting[definition.settlement.0 as usize]),
        ) else {
            return Ok(None);
        };
        let units = ExactV1::integer(i128::from(position.lots))
            .times(ExactV1::decimal(definition.quantity_quantum.step()))
            .times(ExactV1::decimal(definition.multiplier))
            .times(fx);
        let entry = ExactV1::written(position.average_entry);
        let one = ExactV1::float(1.0);
        let (value, exposure, basis) = match definition.product {
            FinancialProductV1::Linear => (mark.minus(entry), mark, entry),
            FinancialProductV1::Premium => (mark, mark, ExactV1::ZERO),
            FinancialProductV1::Inverse => {
                let (entry, mark) = (one.over(entry), one.over(mark));
                (entry.minus(mark), mark, entry)
            }
        };
        let value = units.times(value);
        total.nav = total.nav.plus(value);
        total.collateral = total.collateral.plus(value);
        total.gross = total.gross.plus(units.times(exposure).magnitude());
        if !is_traded_price(position.average_entry) {
            total.rounding += 4.0 * f64::EPSILON * units.times(basis).value().abs();
        }
    }
    Ok(Some(total))
}

/// The same tiers as the report uses, without rounding between them.
fn discounted(amount: ExactV1, schedule: &RiskCollateralScheduleV1) -> ExactV1 {
    let (mut lower, mut result) = (ExactV1::ZERO, ExactV1::ZERO);
    for tier in &schedule.tiers {
        let factor = ExactV1::written(tier.factor);
        let upper = tier.upper_bound.map(ExactV1::written);
        let inside = upper.is_none_or(|upper| !amount.above(upper));
        if schedule.mode == RiskTierModeV1::WholeBalance {
            if inside {
                return amount.times(factor);
            }
        } else {
            let part = upper.map_or(amount, |upper| amount.min(upper)).minus(lower);
            result = result.plus(part.max(ExactV1::ZERO).times(factor));
            if inside {
                break;
            }
        }
        lower = upper.unwrap_or(lower);
    }
    result
}

fn required(rate: f64, basis: ExactV1, addon: f64, floor: f64, charge: f64) -> ExactV1 {
    ExactV1::written(rate)
        .times(basis)
        .plus(ExactV1::written(addon))
        .max(ExactV1::written(floor))
        .plus(ExactV1::written(charge))
}

fn worst_loss(nav: ExactV1, collateral: ExactV1, stressed: &[(ExactV1, ExactV1)]) -> ExactV1 {
    stressed.iter().fold(ExactV1::ZERO, |worst, row| {
        worst.max(nav.minus(row.0)).max(collateral.minus(row.1))
    })
}

/// None for a venue profile: its published formula is defined on doubles.
pub(super) fn assess(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    base: &FinancialValuationV1,
    profile: &RiskProfileV1,
    charges: (f64, f64),
) -> FinancialResult<Option<RiskExactMarginV1>> {
    let method = &profile.method;
    if !matches!(
        method,
        RiskMethodV1::Gross | RiskMethodV1::CrossGross(_) | RiskMethodV1::TieredGross(_)
    ) && !method.is_scenario()
    {
        return Ok(None);
    }
    let Some(now) = values(account, &request.frame, profile, None)? else {
        return Ok(None);
    };
    let mut rounding = now.rounding;
    let mut stressed = Vec::new();
    if method.is_scenario() {
        for scenario in &request.scenarios {
            let shock = Some(scenario.collateral_factors.as_slice());
            let Some(row) = values(account, &scenario.frame, profile, shock)? else {
                return Ok(None);
            };
            // The entry price cancels in a loss but not in the collateral.
            rounding = rounding.max(row.rounding);
            stressed.push((row.nav, row.collateral));
        }
    }
    let basis = if method.is_scenario() {
        worst_loss(now.nav, now.collateral, &stressed)
    } else {
        now.gross
    };
    let terms = &profile.margin;
    let initial = required(
        terms.initial_rate,
        basis,
        terms.initial_addon,
        terms.initial_floor,
        charges.0,
    );
    let maintenance = if let RiskMethodV1::TieredGross(schedule) = method {
        let frame = &request.frame;
        let found = tiered::maintenance_terms(account, base, frame, profile.account, schedule)?;
        let Some((_, tier)) = found else {
            return Ok(None);
        };
        let currency = account.plan.instruments[schedule.instrument.0 as usize].settlement;
        let fx = current_price(frame.fx_to_reporting[currency.0 as usize], frame.as_of);
        let Some(fx) = fx.map(ExactV1::written) else {
            return Ok(None);
        };
        // The scope holds one instrument, so gross is its notional.
        tier.map_or(ExactV1::ZERO, |tier| {
            now.gross
                .times(ExactV1::written(tier.rate))
                .minus(ExactV1::written(tier.deduction).times(fx))
                .max(ExactV1::ZERO)
        })
        .max(ExactV1::written(terms.maintenance_floor))
        .plus(ExactV1::written(charges.1))
    } else {
        required(
            terms.maintenance_rate,
            basis,
            terms.maintenance_addon,
            terms.maintenance_floor,
            charges.1,
        )
    };
    let exact = RiskExactMarginV1 {
        nav: now.nav,
        collateral: now.collateral,
        initial,
        maintenance,
        stressed,
        rounding,
    };
    Ok(exact.is_finite().then_some(exact))
}

/// Add the members of a pool. A joint scenario pool nets their losses first.
pub(super) fn pooled(
    members: &[&RiskUnitReportV1],
    joint: Option<(&RiskMarginParametersV1, (f64, f64))>,
) -> Option<RiskExactMarginV1> {
    let mut rows = members.iter().map(|unit| unit.exact_margin.as_ref());
    let mut total = rows.next()??.clone();
    for row in rows {
        let row = row?;
        total.nav = total.nav.plus(row.nav);
        total.collateral = total.collateral.plus(row.collateral);
        total.initial = total.initial.plus(row.initial);
        total.maintenance = total.maintenance.plus(row.maintenance);
        total.rounding += row.rounding;
        for (sum, value) in total.stressed.iter_mut().zip(&row.stressed) {
            *sum = (sum.0.plus(value.0), sum.1.plus(value.1));
        }
    }
    if let Some((terms, charges)) = joint {
        let loss = worst_loss(total.nav, total.collateral, &total.stressed);
        total.initial = required(
            terms.initial_rate,
            loss,
            terms.initial_addon,
            terms.initial_floor,
            charges.0,
        );
        total.maintenance = required(
            terms.maintenance_rate,
            loss,
            terms.maintenance_addon,
            terms.maintenance_floor,
            charges.1,
        );
    }
    total.is_finite().then_some(total)
}

pub(super) fn charges(
    request: &RiskRequestV1,
    completed: u16,
    owns: impl Fn(AccountId) -> bool,
) -> (f64, f64) {
    let mut sum = (0.0, 0.0);
    for (index, row) in request.commitments.iter().enumerate() {
        if completed & (1 << index) == 0 && owns(row.account) {
            sum.0 += row.initial_charge;
            sum.1 += row.maintenance_charge;
        }
    }
    sum
}
