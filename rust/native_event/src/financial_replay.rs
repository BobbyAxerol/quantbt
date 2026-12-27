use crate::{carry_request, financial_output::FinancialReplayOutputCore, financial_request};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::carry::{
    CarryActionV1, CarryBundleV1, run_budgeted_financial_carry_v1,
    run_financial_carry_with_final_observer_v1,
};
use quantbt_engine::account::native_currency::{
    FinancialObservationPlan, FinancialOperationKindV1, FinancialProductV1,
    run_budgeted_financial_replay_v1,
};
use quantbt_engine::account::risk::{
    RiskMethodV1, declared_binance_inverse_hedge, declared_hedge_pool,
};
use quantbt_engine::orders::execution_v1::{OrderActionV1, WorkingOrderHandoffV1};

pub(crate) struct LoweredFinancialRequestV1 {
    pub financial: quantbt_engine::account::native_currency::FinancialReplayRequestV1,
    pub carry: Option<quantbt_engine::account::carry::CarryBundleV1>,
    pub risk: Option<quantbt_engine::account::risk::RiskRequestV1>,
    pub committed_stream_risk: bool,
    pub recorded_order_risk: bool,
    pub joint_order_risk: bool,
    pub has_orders: bool,
    pub observations: Option<FinancialObservationPlan>,
    pub audit: Option<crate::financial_audit_request::FinancialAuditPlanV1>,
}

pub(crate) fn lower_request(
    request: &Bound<'_, PyAny>,
    working: Option<&WorkingOrderHandoffV1>,
    streaming: bool,
) -> PyResult<LoweredFinancialRequestV1> {
    let (component, committed_stream_risk, modeled_receipts, modeled_handoff, modeled_working) =
        crate::financial_transport::component(request)?;
    let request = &component;
    let mut audit = crate::financial_audit_request::lower(request)?;
    let mut carry = carry_request::lower(request)?;
    let native = financial_request::lower(request)?;
    crate::product_request::merge(request, &native.valuation, &mut carry)?;
    let mut risk = crate::risk_request::lower(request, &native.valuation, &native.plan)?;
    let initial = crate::order_request::initial_risk(request, &native)?;
    let binance_account = [&initial, &risk]
        .into_iter()
        .flatten()
        .any(|r| r.profiles.iter().any(|p| p.method.is_binance_account()));
    let coin_hedge = initial
        .as_ref()
        .is_some_and(|request| declared_binance_inverse_hedge(request, &native.plan))
        && carry.iter().flat_map(|bundle| &bundle.events).any(|row| {
            matches!(
                row.action,
                CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_))
            )
        });
    let binance_takeover = carry.iter().flat_map(|bundle| &bundle.events).any(|event| {
        matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::BinanceTakeoverScopeV1(_))
        )
    });
    if (binance_takeover && !binance_account)
        || (binance_account && !binance_takeover && native.plan.accounts.len() != 1)
    {
        return Err(PyValueError::new_err(
            "Binance passive closeout accounts require their own auditable takeover scope",
        ));
    }
    let okx_account = [&initial, &risk]
        .into_iter()
        .flatten()
        .any(|r| r.profiles.iter().any(|p| p.method.is_okx_account()));
    let loan_authority = binance_account || okx_account;
    let okx_options = [&initial, &risk]
        .into_iter()
        .flatten()
        .any(|r| r.profiles.iter().any(|p| p.method.is_okx_options()));
    let venue = [&initial, &risk]
        .into_iter()
        .flatten()
        .any(|r| r.profiles.iter().any(|p| p.method.is_venue_admission()));
    if venue {
        let matching = initial.as_ref().zip(risk.as_ref()).is_some_and(|(a, b)| {
            a.profiles.len() == 1
                && a.profiles == b.profiles
                && b.frame.as_of == native.valuation.as_of
                && a.profiles[0].method.is_venue_admission()
                && a.scenarios.len() == b.scenarios.len()
                && a.scenarios.iter().zip(&b.scenarios).all(|(a, b)| {
                    let mut a = a.clone();
                    a.frame.as_of = b.frame.as_of;
                    a == *b
                })
        });
        if !matching
            || !committed_stream_risk
            || audit.is_none()
            || !native.operations.is_empty()
            || working.is_some()
            || carry
                .iter()
                .flat_map(|bundle| &bundle.events)
                .any(|event| match &event.action {
                    CarryActionV1::MarkObservation { .. } | CarryActionV1::FxObservation { .. } => {
                        false
                    }
                    CarryActionV1::BorrowTerms { terms, .. } => {
                        !loan_authority || (terms.law.order_quota().is_some() && !okx_account)
                    }
                    CarryActionV1::OkxForcedRepayV1 { .. }
                    | CarryActionV1::OkxForcedRepayUplV1 { .. } => !okx_account,
                    CarryActionV1::Borrow { .. }
                    | CarryActionV1::Repay { .. }
                    | CarryActionV1::Accrue { .. } => !loan_authority,
                    CarryActionV1::FundingEntitlement { instrument, .. } => {
                        !binance_account
                            || binance_takeover
                            || native
                                .plan
                                .instruments
                                .get(instrument.0 as usize)
                                .is_none_or(|definition| {
                                    definition.product != FinancialProductV1::Inverse
                                })
                    }
                    CarryActionV1::FundingEntitlementBySide { .. }
                    | CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(_)) => {
                        !coin_hedge
                    }
                    CarryActionV1::FundingPayment { .. }
                    | CarryActionV1::FundingCorrection { .. } => {
                        !binance_account || binance_takeover
                    }
                    CarryActionV1::Recall { account, currency } => {
                        !initial.as_ref().is_some_and(|request| {
                            request.profiles.iter().any(|owner| {
                                owner.account == *account
                                    && owner.method.uses_okx_working_credit()
                                    && owner.method.okx_account_policy().is_some_and(|policy| {
                                        policy.loans.iter().any(|loan| loan.currency == *currency)
                                    })
                            })
                        })
                    }
                    CarryActionV1::Order(OrderActionV1::MaintenanceCheck(_)) => {
                        !binance_account && !okx_options
                    }
                    CarryActionV1::Order(
                        OrderActionV1::BinanceTakeoverScopeV1(_)
                        | OrderActionV1::BinanceTakeoverV1(_)
                        | OrderActionV1::BinanceTakeoverNativeIocV1 { .. },
                    ) => !binance_takeover,
                    CarryActionV1::Order(
                        OrderActionV1::OkxLiquidationCheckV1(_)
                        | OrderActionV1::OkxLiquidationSearchV1(_),
                    ) => !okx_options,
                    CarryActionV1::Product(action) => {
                        !okx_options
                            || !action.supports_modeled_okx_expiry()
                            || (!matches!(
                                action,
                                quantbt_engine::account::products::ProductActionV1::Payment { .. }
                            ) && !event.fees.is_empty())
                    }
                    _ => true,
                })
        {
            return Err(PyValueError::new_err(
                "venue margin requires one immutable audited V2 policy with qualified actions and prices",
            ));
        }
    }
    let hedge_scope: Vec<_> = carry
        .iter()
        .flat_map(|bundle| &bundle.events)
        .filter_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(binding)) => {
                Some(binding)
            }
            _ => None,
        })
        .collect();
    if !hedge_scope.is_empty() {
        let (_, protection, maintenance, cross_market) =
            crate::financial_transport::modeled_bar_features(request)?;
        let modeled = protection && maintenance;
        let single_market = native.plan.instruments.len() == 1
            && native.plan.currencies.len() == if modeled || coin_hedge { 2 } else { 1 };
        let invalid_scope = if modeled && cross_market {
            !(2..=3).contains(&native.plan.instruments.len())
                || native.plan.accounts.len() < 2
                || hedge_scope.len() > native.plan.accounts.len() * native.plan.instruments.len()
        } else if modeled {
            !single_market || hedge_scope.len() > native.plan.accounts.len()
        } else {
            (!single_market || hedge_scope.len() > 1)
                && (maintenance || native.plan.accounts.len() < 2)
        };
        if invalid_scope
            || hedge_scope
                .iter()
                .any(|binding| !native.plan.accounts.contains(&binding.account))
        {
            return Err(PyValueError::new_err(
                "UNSUPPORTED_FINANCIAL_HEDGE: reporting FX requires a qualified active BAR1M plan",
            ));
        }
        if native.operations.iter().any(|row| {
            matches!(row.kind,
            FinancialOperationKindV1::PositionFillBySide { account, instrument, .. }
            if !hedge_scope.iter().any(|binding| (binding.account, binding.symbol) == (account, instrument.0)))
        }) {
            return Err(PyValueError::new_err(
                "UNSUPPORTED_FINANCIAL_HEDGE: fill is outside the trader scope",
            ));
        }
        let accounts = &native.plan.accounts;
        if accounts.len() > 1 {
            let owner_risk = if request.getattr("order_bundle")?.is_none() {
                risk.as_ref()
            } else {
                initial.as_ref()
            };
            let pool = owner_risk.and_then(|request| declared_hedge_pool(request, accounts));
            if [initial.as_ref(), risk.as_ref()]
                .into_iter()
                .flatten()
                .any(|r| r.uses_joint_portfolio_margin())
            {
                let matches = initial.as_ref().zip(risk.as_ref()).is_some_and(|(a, b)| {
                    a.profiles == b.profiles
                        && !a.scenarios.is_empty()
                        && a.scenarios.len() == b.scenarios.len()
                        && a.scenarios.iter().zip(&b.scenarios).all(|(x, y)| {
                            let mut x = x.clone();
                            if x.frame.as_of != a.frame.as_of
                                || (modeled
                                    && (x.frame.fx_to_reporting != a.frame.fx_to_reporting
                                        || y.frame.fx_to_reporting != b.frame.fx_to_reporting
                                        || x.collateral_factors.iter().any(|value| *value != 1.0)))
                            {
                                return false;
                            }
                            x.frame.as_of = y.frame.as_of;
                            x == *y && y.frame.as_of == b.frame.as_of
                        })
                });
                if (modeled && (cross_market || accounts.len() != 2))
                    || !committed_stream_risk
                    || !matches
                    || audit.is_none()
                {
                    return Err(PyValueError::new_err(
                        "UNSUPPORTED_FINANCIAL_HEDGE: joint hedge requires identical scenario pools and committed risk",
                    ));
                }
            }
            if pool.is_none()
                || risk
                    .as_ref()
                    .is_some_and(|request| declared_hedge_pool(request, accounts) != pool)
            {
                return Err(PyValueError::new_err(
                    "UNSUPPORTED_FINANCIAL_HEDGE: cross-pool hedge requires matching shared gross profiles",
                ));
            }
        } else if [risk.as_ref(), initial.as_ref()]
            .into_iter()
            .flatten()
            .any(|request| {
                let [profile] = request.profiles.as_slice() else {
                    return true;
                };
                native.plan.accounts.as_slice() != [profile.account]
                    || if coin_hedge {
                        !declared_binance_inverse_hedge(request, &native.plan)
                    } else {
                        profile.method != RiskMethodV1::Gross
                    }
                    || !request.scenarios.is_empty()
            })
        {
            return Err(PyValueError::new_err(
                "UNSUPPORTED_FINANCIAL_HEDGE: hedge risk requires the single-account gross profile",
            ));
        }
    }
    let has_orders = crate::order_request::merge(
        request,
        &native,
        initial.as_ref(),
        &mut carry,
        working,
        streaming,
    )?;
    let recorded_order_risk = crate::order_request::has_recorded_risk(carry.as_ref());
    let joint_order_risk = initial
        .as_ref()
        .is_some_and(|risk| risk.uses_joint_portfolio_margin());
    if modeled_receipts {
        let Some(plan) = audit
            .as_mut()
            .filter(|_| has_orders && !recorded_order_risk)
        else {
            return Err(PyValueError::new_err(
                "modeled action receipts require an audited modeled order owner",
            ));
        };
        plan.modeled_action_receipts = true;
        plan.modeled_terminal_handoff = modeled_handoff;
        plan.modeled_working_handoff = modeled_working;
    }
    if recorded_order_risk {
        if risk.is_some() || committed_stream_risk {
            return Err(PyValueError::new_err(
                "recorded risk reports use the same initial_risk policy at the actual frontier",
            ));
        }
        risk = initial.map(|mut initial| {
            initial.frame.as_of = native.valuation.as_of;
            initial
        });
    }
    let observations = crate::financial_observations::lower(request, native.valuation.as_of)?;
    Ok(LoweredFinancialRequestV1 {
        financial: native,
        carry,
        risk,
        committed_stream_risk,
        recorded_order_risk,
        joint_order_risk,
        has_orders,
        observations,
        audit,
    })
}

pub(crate) fn has_modeled_bar_lifecycle(carry: Option<&CarryBundleV1>) -> bool {
    carry.is_some_and(|bundle| {
        bundle.events.iter().any(|event| {
            matches!(&event.action, CarryActionV1::Order(OrderActionV1::ConfigureLiquidity(spec))
                if spec.fidelity.has_modeled_order_lifecycle())
        })
    })
}

#[pyfunction]
pub(crate) fn run_financial_account_v1(
    py: Python<'_>,
    request: &Bound<'_, PyAny>,
) -> PyResult<FinancialReplayOutputCore> {
    let LoweredFinancialRequestV1 {
        financial: request,
        carry,
        risk: risk_request,
        committed_stream_risk,
        recorded_order_risk,
        joint_order_risk,
        observations,
        audit,
        ..
    } = lower_request(request, None, false)?;
    if committed_stream_risk {
        return Err(PyValueError::new_err(
            "committed risk reporting requires a native financial input stream",
        ));
    }
    if has_modeled_bar_lifecycle(carry.as_ref()) {
        return Err(PyValueError::new_err(
            "modeled BAR path lifecycle requires explicit causal feedback delivery",
        ));
    }
    let live_risk_report = recorded_order_risk || joint_order_risk;
    let (output, captured) = py.detach(|| {
        let (executed, captured, observed_risk) = if let Some(bundle) = carry {
            let (executed, observed) = if audit.is_some() || live_risk_report {
                run_financial_carry_with_final_observer_v1(
                    request,
                    bundle,
                    observations,
                    |session| {
                        let captured = audit.map(|plan| plan.observe_session(session, false));
                        let risk = if live_risk_report {
                            risk_request
                                .as_ref()
                                .map(|risk| session.assess_committed_order_risk_v2(risk))
                        } else {
                            None
                        };
                        (captured, risk)
                    },
                )
            } else {
                (
                    run_budgeted_financial_carry_v1(request, bundle, observations),
                    None,
                )
            };
            let (captured, risk) = observed.unwrap_or_default();
            (
                executed
                    .map(|(output, report, ladder)| (output, Some((report, ladder))))
                    .map_err(|failure| (failure.financial, Some((failure.report, failure.ladder)))),
                captured,
                risk,
            )
        } else {
            let executed = run_budgeted_financial_replay_v1(request, observations);
            let captured = audit.and_then(|plan| match &executed {
                Ok(output) => Some(plan.observe_account(&output.account)),
                Err(failure) => failure
                    .account
                    .as_ref()
                    .map(|account| plan.observe_account(account)),
            });
            (
                executed
                    .map(|output| (output, None))
                    .map_err(|failure| (failure, None)),
                captured,
                None,
            )
        };
        (
            executed.map(|(output, carry)| {
                let ladder = carry
                    .as_ref()
                    .map_or(&[][..], |(_, ladder)| ladder.as_slice());
                let risk = if live_risk_report {
                    observed_risk
                } else {
                    risk_request.as_ref().map(|request| {
                        quantbt_engine::account::risk::assess_risk_v1(
                            &output.account,
                            request,
                            ladder,
                        )
                    })
                };
                (output, carry, risk)
            }),
            captured,
        )
    });
    match output {
        Ok((output, carry, risk)) => {
            let mut result = FinancialReplayOutputCore::adapt(
                &output.account,
                Some(&output.valuation),
                output.accepted_operations,
                Some(output.duplicate_operations),
                if output.valuation.nav.is_some() {
                    "COMPLETE"
                } else {
                    "UNPRICEABLE"
                },
            );
            result.observations = output.observations;
            if let Some((report, ladder)) = carry {
                result.attach_carry(report, ladder);
            }
            let audit_error = match (audit, captured) {
                (Some(plan), Some(observed)) => result.attach_audit(plan, observed).err(),
                (Some(_), None) => {
                    Some("requested audit has no final native owner observation".into())
                }
                _ => None,
            };
            match risk {
                Some(Ok(risk)) => {
                    result.financial_risk = Some(risk);
                    result.financial_risk_uses_committed_prices = live_risk_report;
                }
                Some(Err(error)) => {
                    let error = PyValueError::new_err(format!(
                        "risk assessment failed after financial replay: {error}"
                    ));
                    if let Some(reason) = audit_error {
                        let _ = error
                            .value(py)
                            .setattr("quantbt_financial_audit_error", reason);
                    }
                    let _ = error
                        .value(py)
                        .setattr("quantbt_financial_partial", Py::new(py, result)?);
                    return Err(error);
                }
                None => (),
            }
            if let Some(reason) = audit_error {
                let error = PyValueError::new_err(format!(
                    "financial audit required output failed after committed execution: {reason}"
                ));
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_audit_error", reason);
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", Py::new(py, result)?);
                return Err(error);
            }
            Ok(result)
        }
        Err((failure, carry)) => {
            let error = PyValueError::new_err(failure.to_string());
            if let Some(account) = failure.account {
                let mut partial = FinancialReplayOutputCore::adapt(
                    &account,
                    None,
                    account.operation_count(),
                    None,
                    "INCOMPLETE",
                );
                partial.observations = failure.observations;
                if let Some((report, ladder)) = carry {
                    partial.attach_carry(report, ladder);
                    partial.lifecycle_status = "CARRY_INCOMPLETE";
                }
                if let (Some(plan), Some(observed)) = (audit, captured)
                    && let Err(reason) = partial.attach_audit(plan, observed)
                {
                    let _ = error
                        .value(py)
                        .setattr("quantbt_financial_audit_error", reason);
                }
                let partial = Py::new(py, partial)?;
                let _ = error
                    .value(py)
                    .setattr("quantbt_financial_partial", partial);
                let _ = error
                    .value(py)
                    .setattr("uncertain_operation", failure.uncertain_operation);
                let _ = error
                    .value(py)
                    .setattr("failed_operation", failure.failed_operation);
            }
            Err(error)
        }
    }
}
