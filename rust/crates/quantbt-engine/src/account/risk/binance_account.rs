//! Unified account margin for USD-M, COIN-M positions and spot Cross Margin.

use super::{
    assessment::tier_value,
    tiered,
    types::*,
    validation::{current_price, finite, invalid, nonnegative},
};
use crate::account::native_currency::*;
use quantbt_domain::ids::CurrencyId;

pub fn declared_binance_inverse_hedge(request: &RiskRequestV1, plan: &FinancialPlanV1) -> bool {
    let ([profile], [instrument]) = (request.profiles.as_slice(), plan.instruments.as_slice())
    else {
        return false;
    };
    plan.accounts.as_slice() == [profile.account]
        && plan.currencies.len() == 2
        && instrument.settlement != request.frame.reporting_currency
        && instrument.product == FinancialProductV1::Inverse
        && profile.method.is_binance_account()
}

pub(super) fn validate(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    policy: &RiskBinanceAccountPolicyV1,
) -> FinancialResult<()> {
    if !account.plan.accounts.contains(&profile.account)
        || profile.collateral.len() != account.plan.currencies.len()
        || profile
            .collateral
            .iter()
            .any(|item| item.mode != RiskTierModeV1::Marginal || item.locked_eligible)
        || policy.futures.len() != account.plan.instruments.len()
        || policy.loans.len() > account.plan.currencies.len()
        || !request.scenarios.is_empty()
        || !request.obligations.is_empty()
        || request.planner.is_some()
        || !request.factor_bands.is_empty()
        || request
            .commitments
            .iter()
            .any(|p| p.initial_charge != 0.0 || p.maintenance_charge != 0.0)
        || [&policy.source_sha256, &policy.policy_sha256]
            .iter()
            .any(|sha| {
                sha.len() != 64
                    || !sha
                        .bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
        || [
            profile.margin.initial_rate,
            profile.margin.maintenance_rate,
            profile.margin.initial_floor,
            profile.margin.maintenance_floor,
            profile.margin.initial_addon,
            profile.margin.maintenance_addon,
        ]
        .into_iter()
        .any(|v| v != 0.0)
    {
        return invalid(
            "Binance account margin requires qualified schedules and one native net account",
        );
    }
    for (ordinal, futures) in policy.futures.iter().enumerate() {
        let schedule = &futures.schedule;
        tiered::validate(account, schedule)?;
        if schedule.instrument.0 as usize != ordinal
            || !matches!(
                schedule.basis,
                RiskMaintenanceBasisV1::SettlementNotional
                    | RiskMaintenanceBasisV1::InverseSettlementNotional
            )
            || !(0.0 < futures.initial_rate && futures.initial_rate <= 1.0)
            || schedule
                .tiers
                .iter()
                .any(|tier| tier.rate > futures.initial_rate)
        {
            return invalid("Binance account futures initial margin or maintenance tiers");
        }
    }
    let mut loans = std::collections::BTreeSet::new();
    for loan in &policy.loans {
        if loan.currency.0 as usize >= account.plan.currencies.len()
            || !loans.insert(loan.currency)
            || !nonnegative(loan.maintenance_rate)
            || !nonnegative(loan.initial_rate)
            || loan.initial_rate < loan.maintenance_rate
        {
            return invalid("Binance account loan margin schedule");
        }
    }
    Ok(())
}

struct AssetEquity<'a> {
    net_usd: f64,
    index: f64,
    collateral: &'a RiskCollateralScheduleV1,
}

impl AssetEquity<'_> {
    fn adjusted(&self, net_usd: f64) -> FinancialResult<f64> {
        finite(tier_value(net_usd.max(0.0), self.collateral)? + net_usd.min(0.0))
    }
}

pub(super) fn assess(
    account: &FinancialAccountV1,
    valuation: &FinancialValuationV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    policy: &RiskBinanceAccountPolicyV1,
    completed: u16,
) -> FinancialResult<Option<RiskBinanceAccountAssessmentV1>> {
    if valuation
        .accounts
        .get(&profile.account)
        .copied()
        .flatten()
        .is_none()
    {
        return Ok(None);
    }
    let frame = &request.frame;
    let mut net = vec![0.0; account.plan.currencies.len()];
    let mut debt = vec![0.0; net.len()];
    let mut gross_units = vec![0.0; policy.futures.len()];
    for row in valuation
        .exposures
        .iter()
        .filter(|row| row.account == profile.account)
    {
        if row.locked != 0.0 || row.receivable != 0.0 || row.payable != 0.0 {
            return invalid(
                "Binance account margin requires settled custody across qualified assets",
            );
        }
        let i = row.currency.0 as usize;
        net[i] = row.net_actual;
        debt[i] = finite(row.principal + row.interest)?;
    }
    let mut futures_im = 0.0;
    let mut futures_mm = 0.0;
    for row in valuation
        .positions
        .iter()
        .filter(|row| row.key.0 == profile.account)
    {
        let (_, instrument, side) = split_position_key_v1(row.key)?;
        if side != PositionSideV1::Net && !declared_binance_inverse_hedge(request, &account.plan) {
            return invalid("Binance account margin requires net futures positions");
        }
        let Some(upl) = row.economic_value_native else {
            return Ok(None);
        };
        let i = instrument.0 as usize;
        let settlement = row.settlement.0 as usize;
        net[settlement] = finite(net[settlement] + upl)?;
        gross_units[i] = finite(gross_units[i] + row.multiplier_units.abs())?;
    }
    for (i, (&units, terms)) in gross_units.iter().zip(&policy.futures).enumerate() {
        if units == 0.0 {
            continue;
        }
        let settlement = account.plan.instruments[i].settlement.0 as usize;
        let (Some(mark), Some(index)) = (
            current_price(frame.instrument_marks[i], frame.as_of),
            current_price(frame.fx_to_reporting[settlement], frame.as_of),
        ) else {
            return Ok(None);
        };
        let Some((mm, _)) = tiered::maintenance_for_instrument(
            account,
            valuation,
            frame,
            profile.account,
            &terms.schedule,
            false,
        )?
        else {
            return Ok(None);
        };
        let inverse = matches!(
            terms.schedule.basis,
            RiskMaintenanceBasisV1::InverseSettlementNotional
        );
        let notional = tiered::settlement_notional(units, mark, inverse)?;
        futures_im = finite(futures_im + notional * index * terms.initial_rate)?;
        futures_mm = finite(futures_mm + mm)?;
    }

    let asset = |currency: CurrencyId| -> FinancialResult<Option<AssetEquity<'_>>> {
        let i = currency.0 as usize;
        let Some(index) = current_price(frame.fx_to_reporting[i], frame.as_of) else {
            return Ok(None);
        };
        let collateral = profile
            .collateral
            .iter()
            .find(|row| row.currency == currency)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing Binance asset collateral schedule",
            ))?;
        Ok(Some(AssetEquity {
            net_usd: finite(net[i] * index)?,
            index,
            collateral,
        }))
    };
    let mut equity = 0.0;
    let mut loan_im = 0.0;
    let mut loan_mm = 0.0;
    for (i, (&net, &liability)) in net.iter().zip(&debt).enumerate() {
        if net == 0.0 && liability == 0.0 {
            continue;
        }
        let currency = CurrencyId(u16::try_from(i).map_err(|_| FinancialErrorV1::UnknownCurrency)?);
        let Some(asset) = asset(currency)? else {
            return Ok(None);
        };
        equity = finite(equity + asset.adjusted(asset.net_usd)?)?;
        if liability != 0.0 {
            let terms = policy
                .loans
                .iter()
                .find(|row| row.currency == currency)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "missing Binance loan terms for live debt",
                ))?;
            loan_im = finite(loan_im + liability * asset.index * terms.initial_rate)?;
            loan_mm = finite(loan_mm + liability * asset.index * terms.maintenance_rate)?;
        }
    }

    let mut individual_loss = 0.0;
    let mut working_spot_deltas = std::collections::BTreeMap::new();
    for (i, commitment) in request.commitments.iter().enumerate() {
        if completed & (1 << i) != 0 || commitment.account != profile.account {
            continue;
        }
        for op in &commitment.operations {
            let FinancialOperationKindV1::SpotFill {
                account: physical,
                base,
                quote,
                base_count,
                price,
            } = op.kind
            else {
                continue;
            };
            let (pay, receive) =
                account.spot_fill_resources(physical, base, quote, base_count, price)?;
            let (Some(pay_asset), Some(receive_asset)) =
                (asset(pay.currency)?, asset(receive.currency)?)
            else {
                return Ok(None);
            };
            let usd = |resource: ResourceAmountV1, index: f64| {
                finite(
                    decimal_float(
                        account.plan.currencies[resource.currency.0 as usize]
                            .quantum
                            .amount(resource.count)?,
                    )? * index,
                )
            };
            let paid = usd(pay, pay_asset.index)?;
            let received = usd(receive, receive_asset.index)?;
            let pay_change = pay_asset.adjusted(pay_asset.net_usd)?
                - pay_asset.adjusted(finite(pay_asset.net_usd - paid)?)?;
            let receive_change = receive_asset
                .adjusted(finite(receive_asset.net_usd + received)?)?
                - receive_asset.adjusted(receive_asset.net_usd)?;
            individual_loss = finite(individual_loss + (pay_change - receive_change).max(0.0))?;
            let pay_delta = working_spot_deltas.entry(pay.currency).or_insert(0.0);
            *pay_delta = finite(*pay_delta - paid)?;
            let receive_delta = working_spot_deltas.entry(receive.currency).or_insert(0.0);
            *receive_delta = finite(*receive_delta + received)?;
        }
    }
    // Reprice the combined working exposure through each asset's tiers. Keep
    // the per-order floor so a separate profitable order cannot erase its loss.
    let mut working_loss = 0.0;
    for (currency, delta) in working_spot_deltas {
        let Some(asset) = asset(currency)? else {
            return Ok(None);
        };
        let change =
            asset.adjusted(asset.net_usd)? - asset.adjusted(finite(asset.net_usd + delta)?)?;
        working_loss = finite(working_loss + change)?;
    }
    Ok(Some(RiskBinanceAccountAssessmentV1 {
        equity_before_open_loss: equity,
        open_loss: individual_loss.max(working_loss),
        futures_initial_margin: futures_im,
        futures_maintenance_margin: futures_mm,
        loan_initial_margin: loan_im,
        loan_maintenance_margin: loan_mm,
    }))
}
