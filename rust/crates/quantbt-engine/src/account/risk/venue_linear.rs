//! Venue component projection over an actual or counterfactual native account.
use super::{
    assessment::tier_value,
    tiered,
    types::*,
    validation::{current_price, finite, invalid, nonnegative},
};
use crate::account::native_currency::*;

pub(super) fn validate(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    profile: &RiskProfileV1,
    policy: &RiskVenueLinearPolicyV1,
) -> FinancialResult<()> {
    let [instrument] = account.plan.instruments.as_slice() else {
        return invalid("venue linear margin needs one instrument");
    };
    let [collateral] = profile.collateral.as_slice() else {
        return invalid("venue linear margin needs one settlement collateral schedule");
    };
    if account.plan.accounts.as_slice() != [profile.account]
        || account.plan.currencies.len() != 2
        || account
            .plan
            .currencies
            .iter()
            .any(|currency| currency.principal_limit != 0)
        || instrument.product != FinancialProductV1::Linear
        || !instrument.accepts_price(1.0)
        || instrument.accepts_price(0.0)
        || collateral.currency != instrument.settlement
        || collateral.mode != RiskTierModeV1::Marginal
        || collateral.locked_eligible
        || request.frame.reporting_currency == instrument.settlement
        || !request.scenarios.is_empty()
        || !request.obligations.is_empty()
        || request.planner.is_some()
        || !request.factor_bands.is_empty()
        || request
            .commitments
            .iter()
            .any(|c| c.initial_charge != 0.0 || c.maintenance_charge != 0.0)
        || profile.margin.initial_floor != 0.0
        || profile.margin.maintenance_floor != 0.0
        || profile.margin.initial_addon != 0.0
        || profile.margin.maintenance_addon != 0.0
        || profile.margin.maintenance_rate != 0.0
        || [&policy.source_sha256, &policy.policy_sha256]
            .iter()
            .any(|sha| {
                sha.len() != 64
                    || !sha
                        .bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
    {
        return invalid("unsupported venue linear margin scope or policy");
    }
    match &policy.rules {
        RiskVenueLinearRulesV1::Binance(schedule) => {
            tiered::validate(account, schedule)?;
            if !matches!(schedule.basis, RiskMaintenanceBasisV1::SettlementNotional)
                || !(0.0 < profile.margin.initial_rate && profile.margin.initial_rate <= 1.0)
                || schedule
                    .tiers
                    .iter()
                    .any(|tier| tier.rate > profile.margin.initial_rate)
            {
                return invalid("venue Binance linear IM and settlement tier policy invalid");
            }
        }
        RiskVenueLinearRulesV1::Okx {
            spot_shock,
            extreme_shock,
            basis_rate,
            minimum_charge_rate,
            maximum_raw_charge_usd,
            depeg_rate,
        } => {
            if profile.margin.initial_rate != 0.0
                || collateral.tiers.len() != 1
                || *spot_shock == 0.0
                || extreme_shock < spot_shock
                || !nonnegative(*maximum_raw_charge_usd)
                || *maximum_raw_charge_usd == 0.0
                || [
                    spot_shock,
                    extreme_shock,
                    basis_rate,
                    minimum_charge_rate,
                    depeg_rate,
                ]
                .into_iter()
                .any(|value| !nonnegative(*value) || *value > 1.0)
            {
                return invalid("venue OKX declared linear risk component policy invalid");
            }
        }
    }
    Ok(())
}

pub(super) fn assess(
    account: &FinancialAccountV1,
    valuation: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    profile: &RiskProfileV1,
    policy: &RiskVenueLinearPolicyV1,
) -> FinancialResult<Option<RiskVenueLinearAssessmentV1>> {
    let settlement = account.plan.instruments[0].settlement;
    if valuation.exposures.iter().any(|row| {
        row.account == profile.account
            && (row.locked != 0.0
                || row.principal != 0.0
                || row.interest != 0.0
                || row.receivable != 0.0
                || row.payable != 0.0
                || (row.currency != settlement && (row.available != 0.0 || row.reserved != 0.0)))
    }) || valuation.positions.iter().any(|row| {
        split_position_key_v1(row.key).is_ok_and(|(_, _, side)| side != PositionSideV1::Net)
    }) {
        return invalid("unsupported balances or hedge positions for venue linear margin");
    }
    let (Some(net_usd), Some(mark), Some(asset_index)) = (
        valuation.accounts.get(&profile.account).copied().flatten(),
        current_price(frame.instrument_marks[0], frame.as_of),
        current_price(frame.fx_to_reporting[settlement.0 as usize], frame.as_of),
    ) else {
        return Ok(None);
    };
    let units = valuation
        .positions
        .iter()
        .find(|row| row.key.0 == profile.account)
        .map_or(0.0, |row| row.multiplier_units.abs());
    let settlement_notional = finite(units * mark)?;
    let notional_usd = finite(settlement_notional * asset_index)?;
    let (adjusted_equity, im, mm, components) = match &policy.rules {
        RiskVenueLinearRulesV1::Binance(schedule) => {
            let Some((mm, tier)) =
                tiered::maintenance_terms(account, valuation, frame, profile.account, schedule)?
            else {
                return Ok(None);
            };
            let net_collateral =
                tier_value(net_usd.max(0.0), &profile.collateral[0])? + net_usd.min(0.0);
            let mut components = vec![
                ("net_asset_usd", net_usd),
                ("open_loss_usd", 0.0),
                ("notional_settlement", settlement_notional),
                ("initial_rate", profile.margin.initial_rate),
            ];
            if let Some(tier) = tier {
                components.extend([
                    ("notional_tier_cap_settlement", tier.upper_bound),
                    ("maintenance_rate", tier.rate),
                    ("maintenance_deduction_settlement", tier.deduction),
                ]);
            }
            (
                net_collateral,
                finite(notional_usd * profile.margin.initial_rate)?,
                mm,
                components,
            )
        }
        RiskVenueLinearRulesV1::Okx {
            spot_shock,
            extreme_shock,
            basis_rate,
            minimum_charge_rate,
            maximum_raw_charge_usd,
            depeg_rate,
        } => {
            let mr1 = finite(notional_usd * spot_shock)?;
            let mr4 = finite(notional_usd * basis_rate)?;
            let mr6 = finite(notional_usd * extreme_shock / 2.0)?;
            let mr7 = finite(notional_usd * minimum_charge_rate)?;
            let mr9 = finite(notional_usd * depeg_rate)?;
            if mr7 > *maximum_raw_charge_usd {
                return invalid("venue OKX linear raw minimum charge exceeds the qualified band");
            }
            let mm = finite((mr1.max(mr6) + mr4 + mr9).max(mr7))?;
            // This declared profile uses the settlement collateral schedule
            // on cash and carries the marked derivative UPL at its full value.
            let mut issues = Vec::new();
            let equity =
                super::assessment::collateral_value(valuation, frame, profile, None, &mut issues)?;
            let Some(equity) = equity else {
                return Ok(None);
            };
            (
                equity,
                finite(1.3 * mm)?,
                mm,
                vec![
                    ("mr1_usd", mr1),
                    ("mr4_usd", mr4),
                    ("mr6_usd", mr6),
                    ("mr7_usd", mr7),
                    ("mr9_usd", mr9),
                ],
            )
        }
    };
    Ok(Some(RiskVenueLinearAssessmentV1 {
        mark,
        asset_index,
        notional_usd,
        adjusted_equity_usd: finite(adjusted_equity)?,
        initial_margin_usd: im,
        maintenance_margin_usd: mm,
        components,
    }))
}
