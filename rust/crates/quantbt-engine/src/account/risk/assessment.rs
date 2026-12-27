use super::{envelope, exact_margin, liquidity, planner, pools, types::*, validation::*};
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use quantbt_domain::ids::AccountId;

pub fn assess_risk_v1(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    carry_ladder: &[LiquidityPointV1],
) -> FinancialResult<RiskReportV1> {
    assess_risk_with_working_quota(account, request, carry_ladder, None, None)
}

pub(crate) fn assess_risk_with_working_quota(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    carry_ladder: &[LiquidityPointV1],
    working_quota: Option<(BalanceKeyV1, i64)>,
    native_order_start: Option<usize>,
) -> FinancialResult<RiskReportV1> {
    assess_risk_at_ledger_frontier(
        account,
        request,
        carry_ladder,
        working_quota,
        native_order_start,
        request.frame.as_of,
    )
}

pub(crate) fn assess_risk_at_ledger_frontier(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    carry_ladder: &[LiquidityPointV1],
    working_quota: Option<(BalanceKeyV1, i64)>,
    native_order_start: Option<usize>,
    ledger_through: i64,
) -> FinancialResult<RiskReportV1> {
    if account.poisoned {
        return Err(FinancialErrorV1::Poisoned);
    }
    validate_risk_request_through(account, request, ledger_through, native_order_start)?;
    liquidity::validate_ladder(account, carry_ladder)?;
    let actual = snapshot(
        account,
        request,
        carry_ladder,
        0,
        working_quota,
        ledger_through,
    )?;
    let mut completion_paths = envelope::completion_paths(
        account,
        request,
        carry_ladder,
        &actual,
        working_quota,
        ledger_through,
    )?;
    super::okx_account::select_completion_branch(&mut completion_paths)?;
    let actual = completion_paths
        .first()
        .and_then(|path| path.snapshot.clone())
        .unwrap_or(actual);
    let projected = completion_paths
        .last()
        .cloned()
        .ok_or(FinancialErrorV1::InvalidInput(
            "empty risk completion envelope",
        ))?;
    let adverse = envelope::adverse(&actual, &completion_paths);
    let planner = planner::plan(account, request, carry_ladder, &actual, &adverse)?;
    Ok(RiskReportV1 {
        version: RISK_SCHEMA_V1,
        as_of: request.frame.as_of,
        risk_currency: request.frame.reporting_currency,
        actual,
        projected,
        adverse,
        completion_paths,
        planner,
        execution_integration_pending: true,
    })
}

pub(crate) fn assess_risk_on_modeled_bar(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    seal_at: i64,
) -> FinancialResult<RiskSnapshotV1> {
    if account.poisoned {
        return Err(FinancialErrorV1::Poisoned);
    }
    let accounts = &account.plan.accounts;
    if !(2..=4).contains(&accounts.len())
        || !matches!(request.profiles.first().map(|profile| &profile.method),
            Some(RiskMethodV1::CrossGross(pool)) if request.profiles.len() == accounts.len()
                && request.profiles.iter().zip(accounts).all(|(profile, account)|
                    profile.account == *account && profile.method == RiskMethodV1::CrossGross(*pool)))
        || !request.obligations.is_empty()
        || !request.horizons.is_empty()
        || !request.commitments.is_empty()
    {
        return Err(FinancialErrorV1::InvalidInput(
            "modeled cursor requires the fixed shared gross risk roster",
        ));
    }
    validate_risk_request_through(account, request, seal_at, None)?;
    liquidity::validate_ladder(account, ladder)?;
    snapshot(account, request, ladder, 0, None, seal_at)
}

pub(super) fn snapshot(
    account: &FinancialAccountV1,
    request: &RiskRequestV1,
    ladder: &[LiquidityPointV1],
    completed: u16,
    working_quota: Option<(BalanceKeyV1, i64)>,
    ledger_through: i64,
) -> FinancialResult<RiskSnapshotV1> {
    let base = account.value_on_modeled_bar(&request.frame, ledger_through)?;
    let scenarios = request
        .scenarios
        .iter()
        .map(|s| account.value_on_modeled_bar(&s.frame, ledger_through))
        .collect::<FinancialResult<Vec<_>>>()?;
    let mut units = Vec::with_capacity(account.plan.accounts.len());
    for &physical in &account.plan.accounts {
        let mut issues = valuation_issues(account, &base, physical);
        let profile = request.profiles.iter().find(|p| p.account == physical);
        let usable = match profile {
            None => {
                issues.push(RiskIssueV1::MissingProfile(physical));
                None
            }
            Some(p)
                if p.effective_at > request.frame.as_of || p.available_at > request.frame.as_of =>
            {
                issues.push(RiskIssueV1::FutureProfile(physical));
                None
            }
            Some(p)
                if i128::from(request.frame.as_of) - i128::from(p.effective_at)
                    > i128::from(p.maximum_age_ns) =>
            {
                issues.push(RiskIssueV1::StaleProfile(physical));
                None
            }
            Some(p) if p.method == RiskMethodV1::VenueExact => {
                issues.push(RiskIssueV1::UnsupportedVenueExact(physical));
                None
            }
            Some(p) => Some(p),
        };
        let nav = base.accounts.get(&physical).copied().flatten();
        let venue_profile = usable.filter(|p| p.method.is_venue_linear());
        let venue = match venue_profile {
            Some(profile) => {
                let RiskMethodV1::VenueLinear(policy) = &profile.method else {
                    unreachable!()
                };
                super::venue_linear::assess(account, &base, &request.frame, profile, policy)?
            }
            None => None,
        };
        let binance_profile = usable.filter(|p| p.method.is_binance_account());
        let binance = if let Some(profile) = binance_profile
            && let RiskMethodV1::BinanceAccount(policy) = &profile.method
        {
            super::binance_account::assess(account, &base, request, profile, policy, completed)?
        } else {
            None
        };
        let collateral = if binance_profile.is_some() {
            binance
                .as_ref()
                .map(|row| finite(row.equity_before_open_loss - row.open_loss))
                .transpose()?
        } else if venue_profile.is_some() {
            venue.as_ref().map(|row| row.adjusted_equity_usd)
        } else {
            usable
                .map(|p| collateral_value(&base, &request.frame, p, None, &mut issues))
                .transpose()?
                .flatten()
        };
        let gross = gross_exposure(account, &base, &request.frame, physical)?;
        let mut scenario_results = Vec::with_capacity(scenarios.len());
        for (scenario, valuation) in request.scenarios.iter().zip(&scenarios) {
            let scenario_nav = valuation.accounts.get(&physical).copied().flatten();
            let scenario_collateral = usable
                .map(|p| {
                    collateral_value(
                        valuation,
                        &scenario.frame,
                        p,
                        Some(&scenario.collateral_factors),
                        &mut issues,
                    )
                })
                .transpose()?
                .flatten();
            let nav_loss = nav
                .zip(scenario_nav)
                .map(|(a, b)| finite((a - b).max(0.0)))
                .transpose()?;
            let collateral_loss = collateral
                .zip(scenario_collateral)
                .map(|(a, b)| finite((a - b).max(0.0)))
                .transpose()?;
            let loss = nav_loss.zip(collateral_loss).map(|(a, b)| a.max(b));
            if usable.is_some_and(|p| p.method.is_scenario()) {
                issues.extend(valuation_issues(account, valuation, physical));
            }
            scenario_results.push(RiskScenarioResultV1 {
                scenario_id: scenario.scenario_id,
                nav: scenario_nav,
                eligible_collateral: scenario_collateral,
                nav_loss,
                collateral_loss,
                loss,
            });
        }
        let basis = match usable.map(|p| &p.method) {
            Some(
                RiskMethodV1::Gross | RiskMethodV1::CrossGross(_) | RiskMethodV1::TieredGross(_),
            ) => gross,
            Some(method) if method.is_scenario() && scenario_results.is_empty() => {
                issues.push(RiskIssueV1::MissingScenarios(physical));
                None
            }
            Some(method) if method.is_scenario() => scenario_results
                .iter()
                .try_fold(0.0_f64, |worst, row| row.loss.map(|v| worst.max(v))),
            _ => None,
        };
        let (mut im_charge, mut mm_charge) = (0.0, 0.0);
        for (index, commitment) in request.commitments.iter().enumerate() {
            if commitment.account == physical && completed & (1 << index) == 0 {
                im_charge = finite(im_charge + commitment.initial_charge)?;
                mm_charge = finite(mm_charge + commitment.maintenance_charge)?;
            }
        }
        let margin = usable
            .zip(basis)
            .map(|(profile, basis)| {
                let p = &profile.margin;
                let im = finite(
                    (finite(p.initial_rate * basis + p.initial_addon)?).max(p.initial_floor)
                        + im_charge,
                )?;
                let mm = match &profile.method {
                    RiskMethodV1::TieredGross(schedule) => super::tiered::maintenance(
                        account,
                        &base,
                        &request.frame,
                        physical,
                        schedule,
                    )?,
                    _ => Some(finite(p.maintenance_rate * basis + p.maintenance_addon)?),
                };
                mm.map(|amount| {
                    finite(amount.max(p.maintenance_floor) + mm_charge).map(|mm| (im, mm))
                })
                .transpose()
            })
            .transpose()?
            .flatten();
        let (okx_options, okx_spot_alternative) = match usable.map(|p| &p.method) {
            Some(method) if method.is_okx_account() => {
                let report = super::okx_account::assess(
                    account,
                    &base,
                    request,
                    physical,
                    method,
                    completed,
                    working_quota,
                )?;
                report.map_or((None, None), |row| (Some(row.derivatives), row.with_spot))
            }
            Some(RiskMethodV1::OkxOptions(policy)) => (
                super::okx_options::assess(account, &base, request, &scenarios, policy)?,
                None,
            ),
            _ => (None, None),
        };
        let margin = if usable.is_some_and(|p| p.method.is_okx_options()) {
            okx_options
                .as_ref()
                .map(|row| (row.initial_margin, row.maintenance_margin))
        } else if binance_profile.is_some() {
            binance
                .as_ref()
                .map(|row| -> FinancialResult<_> {
                    Ok((
                        finite(row.futures_initial_margin + row.loan_initial_margin)?,
                        finite(row.futures_maintenance_margin + row.loan_maintenance_margin)?,
                    ))
                })
                .transpose()?
        } else if venue_profile.is_some() {
            venue
                .as_ref()
                .map(|row| (row.initial_margin_usd, row.maintenance_margin_usd))
        } else {
            margin
        };
        let initial_margin = margin.map(|m| m.0);
        let maintenance_margin = margin.map(|m| m.1);
        let initial_shortfall = initial_margin
            .zip(collateral)
            .map(|(m, c)| finite((m - c).max(0.0)))
            .transpose()?;
        let maintenance_shortfall = maintenance_margin
            .zip(collateral)
            .map(|(m, c)| finite((m - c).max(0.0)))
            .transpose()?;
        let exact_margin = match (usable, collateral, margin) {
            (Some(profile), Some(collateral), Some(margin))
                if exact_margin::is_needed(
                    account, &base, request, profile, collateral, margin,
                )? =>
            {
                let charges = exact_margin::charges(request, completed, |id| id == physical);
                exact_margin::assess(account, request, &base, profile, charges)?
            }
            _ => None,
        };
        let (initial_shortfall, maintenance_shortfall) = match &exact_margin {
            Some(exact) => (
                Some(exact.initial_gap().max(0.0)),
                Some(exact.maintenance_gap().max(0.0)),
            ),
            None => (initial_shortfall, maintenance_shortfall),
        };
        let rows = liquidity::currency_liquidity(account, request, ladder, physical)?;
        for row in &rows {
            if row.shortfall_risk_value.is_none() {
                issues.push(RiskIssueV1::MissingLiquidityFx(physical, row.currency));
            }
        }
        let currency_shortfall_risk_value = liquidity::total_shortfall(&rows)?;
        let flags = RiskFlagsV1 {
            unavailable: nav.is_none()
                || collateral.is_none()
                || margin.is_none()
                || currency_shortfall_risk_value.is_none(),
            negative_nav: nav.is_some_and(|v| v < 0.0),
            margin_breach: initial_shortfall.is_some_and(|v| v > 0.0)
                || maintenance_shortfall.is_some_and(|v| v > 0.0),
            currency_shortfall: rows.iter().any(|r| r.shortfall_count > 0),
            borrow_recall_pending: rows.iter().any(|r| {
                r.recalled
                    || request.obligations.iter().any(|o| {
                        o.account == physical
                            && o.currency == r.currency
                            && o.kind == RiskObligationKindV1::BorrowRecall
                            && o.count > 0
                            && account
                                .state
                                .balances
                                .get(&(physical, r.currency))
                                .is_some_and(|b| b.principal > 0 || b.interest > 0)
                    })
            }),
            settlement_pending: rows.iter().any(|r| r.settlement_pending),
        };
        let bands: Vec<_> = request
            .factor_bands
            .iter()
            .filter(|b| b.account == physical)
            .collect();
        let factors = if bands.is_empty() {
            Vec::new()
        } else {
            let factor_request = crate::account::products::risk::ProductRiskRequestV1 {
                factors: bands.iter().map(|b| b.factor.clone()).collect(),
                scenarios: Vec::new(),
            };
            let factor_output = crate::account::products::risk::evaluate_account_product_risk_v1(
                account,
                &request.frame,
                &factor_request,
                physical,
            )?;
            bands
                .iter()
                .zip(factor_output.factors)
                .map(|(band, value)| {
                    let above_band = value
                        .delta
                        .map(|delta| {
                            finite(delta - band.target)
                                .map(|difference| difference.abs() > band.tolerance)
                        })
                        .transpose()?;
                    Ok(RiskResidualV1 {
                        factor_id: value.factor_id,
                        unit: value.unit,
                        delta: value.delta,
                        gamma: value.gamma,
                        target: band.target,
                        tolerance: band.tolerance,
                        above_band,
                        status: value.status,
                    })
                })
                .collect::<FinancialResult<Vec<_>>>()?
        };
        units.push(RiskUnitReportV1 {
            account: physical,
            position_lots: account
                .state
                .positions
                .iter()
                .filter(|((a, _), _)| *a == physical)
                .map(|((_, instrument), p)| (*instrument, p.lots))
                .collect(),
            currency_exposures: base
                .exposures
                .iter()
                .filter(|e| e.account == physical)
                .map(|e| (e.currency, e.net_actual))
                .collect(),
            factors,
            profile_id: profile.map(|p| p.profile_id),
            profile_revision: profile.map(|p| p.revision),
            method: profile.map(|p| p.method.clone()),
            venue_linear: venue,
            binance_account: binance,
            okx_options,
            okx_spot_alternative,
            nav,
            eligible_collateral: collateral,
            gross_exposure: gross,
            initial_margin,
            maintenance_margin,
            initial_shortfall,
            maintenance_shortfall,
            currency_shortfall_risk_value,
            exact_margin,
            status: status(&flags),
            flags,
            liquidity: rows,
            scenarios: scenario_results,
            issues,
        });
    }
    let margin_pools = pools::margin_pools(&units, request, completed)?;
    let mut flags = RiskFlagsV1::default();
    for unit in &mut units {
        if let Some(id) = unit.method.as_ref().and_then(RiskMethodV1::pool_id) {
            let pool = margin_pools
                .iter()
                .find(|pool| pool.pool_id == id)
                .expect("every declared member was collected above");
            unit.flags.unavailable |= pool.nav.is_none()
                || pool.initial_shortfall.is_none()
                || pool.maintenance_shortfall.is_none();
            unit.flags.negative_nav = pool.nav.is_some_and(|v| v < 0.0);
            unit.flags.margin_breach = pool.initial_shortfall.is_some_and(|v| v > 0.0)
                || pool.maintenance_shortfall.is_some_and(|v| v > 0.0);
            unit.status = status(&unit.flags);
        }
    }
    for unit in &units {
        merge_flags(&mut flags, &unit.flags);
    }
    Ok(RiskSnapshotV1 {
        units,
        pools: margin_pools,
        status: status(&flags),
        flags,
    })
}

pub(super) fn status(flags: &RiskFlagsV1) -> RiskStatusV1 {
    if flags.unavailable {
        RiskStatusV1::Unavailable
    } else if flags.negative_nav {
        RiskStatusV1::BankruptOrUnresolvedDeficit
    } else if flags.margin_breach {
        RiskStatusV1::MarginBreach
    } else if flags.currency_shortfall {
        RiskStatusV1::SolventButCurrencyShortfall
    } else if flags.borrow_recall_pending {
        RiskStatusV1::BorrowRecallPending
    } else if flags.settlement_pending {
        RiskStatusV1::SettlementPending
    } else {
        RiskStatusV1::SolventAndLiquid
    }
}

pub(super) fn merge_flags(target: &mut RiskFlagsV1, source: &RiskFlagsV1) {
    target.unavailable |= source.unavailable;
    target.negative_nav |= source.negative_nav;
    target.margin_breach |= source.margin_breach;
    target.currency_shortfall |= source.currency_shortfall;
    target.borrow_recall_pending |= source.borrow_recall_pending;
    target.settlement_pending |= source.settlement_pending;
}

pub(super) fn collateral_value(
    value: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    profile: &RiskProfileV1,
    shock: Option<&[f64]>,
    issues: &mut Vec<RiskIssueV1>,
) -> FinancialResult<Option<f64>> {
    if value
        .accounts
        .get(&profile.account)
        .copied()
        .flatten()
        .is_none()
    {
        return Ok(None);
    }
    let mut total = crate::account::finite_sum::FiniteSum::default();
    for exposure in value
        .exposures
        .iter()
        .filter(|e| e.account == profile.account)
    {
        let index = exposure.currency.0 as usize;
        let schedule = profile
            .collateral
            .iter()
            .find(|s| s.currency == exposure.currency);
        if schedule.is_none()
            && (exposure.available > 0.0 || exposure.reserved > 0.0 || exposure.locked > 0.0)
        {
            issues.push(RiskIssueV1::MissingCollateralSchedule(
                profile.account,
                exposure.currency,
            ));
            return Ok(None);
        }
        let positive = exposure.available.max(0.0)
            + exposure.reserved.max(0.0)
            + if schedule.is_some_and(|s| s.locked_eligible) {
                exposure.locked.max(0.0)
            } else {
                0.0
            };
        let eligible_positive = schedule
            .map(|s| tier_value(positive, s))
            .transpose()?
            .unwrap_or(0.0)
            * shock.map(|s| s[index]).unwrap_or(1.0);
        // Never haircut negative assets or liabilities, including alongside
        // positive custody in the same currency. Receivables are not collateral.
        let native = eligible_positive
            + exposure.available.min(0.0)
            + exposure.reserved.min(0.0)
            + exposure.locked.min(0.0)
            - exposure.principal
            - exposure.interest
            - exposure.payable;
        if native == 0.0 {
            continue;
        }
        let Some(fx) = current_price(frame.fx_to_reporting[index], frame.as_of) else {
            return Ok(None);
        };
        total.add(native * fx)?;
    }
    for position in value
        .positions
        .iter()
        .filter(|p| p.key.0 == profile.account)
    {
        let Some(native) = position.economic_value_native else {
            return Ok(None);
        };
        let Some(fx) = current_price(
            frame.fx_to_reporting[position.settlement.0 as usize],
            frame.as_of,
        ) else {
            return Ok(None);
        };
        total.add(native * fx)?;
    }
    Ok(Some(total.value()?))
}

pub(super) fn tier_value(amount: f64, schedule: &RiskCollateralScheduleV1) -> FinancialResult<f64> {
    let mut lower = 0.0;
    let mut result = 0.0;
    for tier in &schedule.tiers {
        let upper = tier.upper_bound.unwrap_or(f64::INFINITY);
        if schedule.mode == RiskTierModeV1::WholeBalance {
            if amount <= upper {
                return finite(amount * tier.factor);
            }
        } else {
            result = finite(result + finite((amount.min(upper) - lower).max(0.0) * tier.factor)?)?;
            if amount <= upper {
                break;
            }
        }
        lower = upper;
    }
    finite(result)
}

fn gross_exposure(
    account: &FinancialAccountV1,
    value: &FinancialValuationV1,
    frame: &FinancialValuationFrameV1,
    physical: AccountId,
) -> FinancialResult<Option<f64>> {
    let mut gross = 0.0;
    for position in value.positions.iter().filter(|p| p.key.0 == physical) {
        let (_, instrument, _) = split_position_key_v1(position.key)?;
        let index = instrument.0 as usize;
        let Some(mark) = current_price(frame.instrument_marks[index], frame.as_of) else {
            return Ok(None);
        };
        let Some(fx) = current_price(
            frame.fx_to_reporting[position.settlement.0 as usize],
            frame.as_of,
        ) else {
            return Ok(None);
        };
        let exposure = match account.plan.instruments[index].product {
            FinancialProductV1::Inverse => position.multiplier_units / mark * fx,
            _ => position.multiplier_units * mark * fx,
        };
        gross = finite(gross + finite(exposure.abs())?)?;
    }
    Ok(Some(gross))
}

fn valuation_issues(
    account: &FinancialAccountV1,
    value: &FinancialValuationV1,
    physical: AccountId,
) -> Vec<RiskIssueV1> {
    value
        .issues
        .iter()
        .filter(|issue| match issue {
            FinancialValuationIssueV1::MissingFx(currency)
            | FinancialValuationIssueV1::StaleFx(currency)
            | FinancialValuationIssueV1::UnavailableFx(currency) => {
                account
                    .state
                    .balances
                    .get(&(physical, *currency))
                    .is_some_and(|b| b.fields().iter().any(|&v| v != 0))
                    || value.positions.iter().any(|position| {
                        position.key.0 == physical && position.settlement == *currency
                    })
            }
            FinancialValuationIssueV1::MissingMark(instrument)
            | FinancialValuationIssueV1::StaleMark(instrument)
            | FinancialValuationIssueV1::UnavailableMark(instrument) => {
                value.positions.iter().any(|position| {
                    split_position_key_v1(position.key)
                        .is_ok_and(|(a, i, _)| a == physical && i == *instrument)
                })
            }
        })
        .cloned()
        .map(RiskIssueV1::Valuation)
        .collect()
}
