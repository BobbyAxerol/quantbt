//! Cold lowering for the existing financial request, not another runtime bridge.
use crate::financial_request::{
    currency, exact, hedge_side, instrument, int_attr, integer, ints, physical, unsigned,
};
use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::{
    carry::*,
    native_currency::{FinancialFeeV1, FinancialPriceV1, ResourceAmountV1},
};
use quantbt_engine::orders::execution_v1::{
    BinanceAdlCapacityV1, BinanceTakeoverMandateV1, BinanceTakeoverScopeV1, OrderActionV1,
};

fn error(value: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(value.to_string())
}
fn flag(value: i64) -> PyResult<bool> {
    match value {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(error("flag must be0 or1")),
    }
}

fn parse_order_quota_law(law: &str) -> PyResult<RateLawV1> {
    let (digest, quantum) = law
        .strip_prefix("order_quota_per_period:")
        .and_then(|value| value.split_once(':'))
        .filter(|(value, _)| {
            value.len() == 64
                && value
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        })
        .ok_or_else(|| error("unsupported rate law or order quota digest"))?;
    let mut bytes = [0; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&digest[index * 2..index * 2 + 2], 16).map_err(error)?;
    }
    Ok(RateLawV1::OrderQuotaPerPeriod {
        digest: bytes,
        quantum: quantum.parse().map_err(error)?,
    })
}

const BINANCE_NATIVE_IOC_KIND: &str = "order_binance_takeover_native_ioc_v1";

fn parse_binance_ioc_proof(law: &str) -> PyResult<(String, [u8; 32])> {
    let (authority, receipt) = law
        .split_once(':')
        .filter(|(_, receipt)| {
            receipt.len() == 64
                && receipt
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        })
        .ok_or_else(|| error("Binance native IOC proof requires an exact lowercase SHA256"))?;
    let mut bytes = [0; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&receipt[index * 2..index * 2 + 2], 16).map_err(error)?;
    }
    Ok((authority.to_owned(), bytes))
}

pub(crate) fn lower_event(row: &Bound<'_, PyAny>) -> PyResult<CarryEventV1> {
    let payload = ints(&row.getattr("payload")?)?;
    let kind = row.getattr("kind")?.extract::<String>()?;
    let rate = exact(row, "rate")?;
    let reference = exact(row, "reference")?;
    let law = row.getattr("law")?.extract::<String>()?;
    let available_at = int_attr(row, "available_at")?;
    if !matches!(
        kind.as_str(),
        "borrow_terms"
            | "funding_estimate"
            | "funding_payment"
            | "funding_correction"
            | "yield_accrual"
            | "rebase"
            | "share_ratio"
            | "redeem_request"
    ) && rate.to_string() != "0"
    {
        return Err(error("unused carry rate"));
    }
    if !matches!(
        kind.as_str(),
        "funding_entitlement"
            | "funding_entitlement_by_side_v1"
            | "fx"
            | "mark"
            | "order_binance_takeover_v1"
            | BINANCE_NATIVE_IOC_KIND
    ) && reference.to_string() != "0"
    {
        return Err(error("unused carry reference"));
    }
    if !matches!(
        kind.as_str(),
        "borrow_terms"
            | "order_binance_takeover_scope_v1"
            | "order_binance_takeover_v1"
            | BINANCE_NATIVE_IOC_KIND
    ) && law != "per_period"
    {
        return Err(error("unused carry rate law"));
    }
    use CarryActionV1 as A;
    let action = match (kind.as_str(), payload.as_slice()) {
        ("borrow_terms", values) if values.len() == 7 || values.len() == 8 => {
            let [a, c, period, free, capacity, grace, age, ..] = values else {
                unreachable!()
            };
            A::BorrowTerms {
                account: physical(*a)?,
                currency: currency(*c)?,
                terms: BorrowTermsV1 {
                    rate,
                    law: match law.as_str() {
                        "per_period" => RateLawV1::PerPeriod,
                        "nominal_apr" => RateLawV1::NominalApr,
                        "effective_apy" => RateLawV1::EffectiveApy,
                        _ => parse_order_quota_law(&law)?,
                    },
                    period_ns: *period,
                    free_count: *free,
                    capacity: *capacity,
                    grace_until: *grace,
                    available_at,
                    maximum_age_ns: *age,
                    minimum_accrual_count: values.get(7).copied().unwrap_or(0),
                },
            }
        }
        ("order_binance_takeover_scope_v1", [account, fund, settlement, capacity]) => A::Order(
            OrderActionV1::BinanceTakeoverScopeV1(BinanceTakeoverScopeV1 {
                account: physical(*account)?,
                fund: physical(*fund)?,
                settlement: currency(*settlement)?,
                capacity: *capacity,
                authority_sha256: law,
            }),
        ),
        (
            "order_binance_takeover_v1" | BINANCE_NATIVE_IOC_KIND,
            [
                account,
                symbol,
                fund,
                settlement,
                remaining_lots,
                ioc_terminal_at,
                ioc_received_at,
                mark_bits,
                mark_economic_at,
                mark_available_at,
                mark_revision,
                mark_age,
                maximum_fund_lots,
                available_fund_count,
                coverage_per_lot,
                candidates @ ..,
            ],
        ) if candidates.len().is_multiple_of(5) && candidates.len() <= 30 => {
            let (candidates, _) = candidates.as_chunks::<5>();
            let candidates = candidates
                .iter()
                .map(
                    |[account, signed_lots, maximum_lots, pnl_count, equity_count]| {
                        Ok(BinanceAdlCapacityV1 {
                            account: physical(*account)?,
                            signed_lots: *signed_lots,
                            maximum_lots: *maximum_lots,
                            pnl_count: *pnl_count,
                            equity_count: *equity_count,
                        })
                    },
                )
                .collect::<PyResult<Vec<_>>>()?;
            let (authority_sha256, native_ioc_receipt) = if kind == BINANCE_NATIVE_IOC_KIND {
                let (authority, receipt) = parse_binance_ioc_proof(&law)?;
                (authority, Some(receipt))
            } else {
                (law, None)
            };
            let mandate = Box::new(BinanceTakeoverMandateV1 {
                account: physical(*account)?,
                instrument: instrument(*symbol)?,
                fund: physical(*fund)?,
                settlement: currency(*settlement)?,
                remaining_lots: *remaining_lots,
                ioc_terminal_at: *ioc_terminal_at,
                ioc_received_at: *ioc_received_at,
                mark: FinancialPriceV1 {
                    value: f64::from_bits(unsigned(*mark_bits)?),
                    economic_at: *mark_economic_at,
                    available_at: *mark_available_at,
                    revision: unsigned(*mark_revision)?,
                    maximum_age_ns: *mark_age,
                },
                bankruptcy_price: reference,
                maximum_fund_lots: *maximum_fund_lots,
                available_fund_count: *available_fund_count,
                coverage_per_lot: *coverage_per_lot,
                candidates,
                authority_sha256,
            });
            A::Order(match native_ioc_receipt {
                Some(receipt_sha256) => OrderActionV1::BinanceTakeoverNativeIocV1 {
                    mandate,
                    receipt_sha256,
                },
                None => OrderActionV1::BinanceTakeoverV1(mandate),
            })
        }
        ("borrow", [a, c, n]) => A::Borrow {
            account: physical(*a)?,
            currency: currency(*c)?,
            count: *n,
        },
        ("accrue", [a, c, cap]) => A::Accrue {
            account: physical(*a)?,
            currency: currency(*c)?,
            capitalize: flag(*cap)?,
        },
        ("repay", [a, c, n, first, partial]) => A::Repay {
            account: physical(*a)?,
            currency: currency(*c)?,
            budget: *n,
            interest_first: flag(*first)?,
            partial: flag(*partial)?,
        },
        (
            "okx_forced_repay_v1" | "okx_forced_repay_upl_v1",
            [
                a,
                debt,
                output,
                bridge,
                bridge_count,
                collateral,
                collateral_count,
            ],
        ) => {
            let collateral = match (*collateral, *collateral_count) {
                (-1, 0) => None,
                (asset, count) => Some(ResourceAmountV1 {
                    currency: currency(asset)?,
                    count,
                }),
            };
            let account = physical(*a)?;
            let bridge = ResourceAmountV1 {
                currency: currency(*bridge)?,
                count: *bridge_count,
            };
            let debt = ResourceAmountV1 {
                currency: currency(*debt)?,
                count: *output,
            };
            if kind == "okx_forced_repay_upl_v1" {
                A::OkxForcedRepayUplV1 {
                    account,
                    collateral,
                    bridge,
                    debt,
                }
            } else {
                A::OkxForcedRepayV1 {
                    account,
                    collateral,
                    bridge,
                    debt,
                }
            }
        }
        ("recall", [a, c]) => A::Recall {
            account: physical(*a)?,
            currency: currency(*c)?,
        },
        ("funding_estimate", [a, i]) => A::FundingEstimate {
            account: physical(*a)?,
            instrument: instrument(*i)?,
            rate,
        },
        ("funding_entitlement", [a, i, n]) => A::FundingEntitlement {
            account: physical(*a)?,
            instrument: instrument(*i)?,
            requested_lots: *n,
            reference,
        },
        ("funding_entitlement_by_side_v1", [a, i, side, n]) => A::FundingEntitlementBySide {
            account: physical(*a)?,
            instrument: instrument(*i)?,
            position_side: hedge_side(*side)?,
            requested_lots: *n,
            reference,
        },
        ("funding_payment", [id]) => A::FundingPayment {
            entitlement: unsigned(*id)?,
            rate,
        },
        ("funding_correction", [id]) => A::FundingCorrection {
            payment: unsigned(*id)?,
            rate,
        },
        ("yield_accrual", [a, c, to, reward, locked, reserved]) => A::YieldAccrual {
            holder: physical(*a)?,
            asset: currency(*c)?,
            recipient: physical(*to)?,
            reward: currency(*reward)?,
            per_unit: rate,
            include_locked: flag(*locked)?,
            include_reserved: flag(*reserved)?,
        },
        ("claim_payment", [id, n]) => A::ClaimPayment {
            claim: unsigned(*id)?,
            count: *n,
        },
        ("rebase", [a, c, locked]) => A::Rebase {
            account: physical(*a)?,
            asset: currency(*c)?,
            ratio: rate,
            include_locked: flag(*locked)?,
        },
        ("share_ratio", [c, underlying]) => A::ShareRatio {
            asset: currency(*c)?,
            underlying: currency(*underlying)?,
            ratio: rate,
        },
        ("redeem_request", [a, c, out, n, expiry, cap, min]) => A::RedeemRequest {
            account: physical(*a)?,
            asset: currency(*c)?,
            output: currency(*out)?,
            count: *n,
            ratio: rate,
            expires_at: *expiry,
            capacity: *cap,
            minimum: *min,
        },
        ("redeem_accept", [id, n]) => A::RedeemAccept {
            request: unsigned(*id)?,
            input_count: *n,
        },
        ("redeem_payment", [id, n]) => A::RedeemPayment {
            request: unsigned(*id)?,
            output_count: *n,
        },
        ("redeem_cancel", [id]) => A::RedeemCancel {
            request: unsigned(*id)?,
        },
        ("transfer_request", [a, to, c, n]) => A::TransferRequest {
            from: physical(*a)?,
            to: physical(*to)?,
            currency: currency(*c)?,
            count: *n,
        },
        ("transfer_credit", [id, n]) => A::TransferCredit {
            request: unsigned(*id)?,
            count: *n,
        },
        ("transfer_return", [id, n]) => A::TransferReturn {
            request: unsigned(*id)?,
            count: *n,
        },
        ("withdrawal_permission", [a, c, enabled]) => A::WithdrawalPermission {
            account: physical(*a)?,
            currency: currency(*c)?,
            enabled: flag(*enabled)?,
        },
        ("fx", [c, age]) => A::FxObservation {
            asset: currency(*c)?,
            value: reference.to_string().parse::<f64>().map_err(error)?,
            maximum_age_ns: *age,
        },
        ("fx_invalidate", [c, reason]) => {
            // Literal unused fields and exact integer payload are checked by
            // the shared component validator before any account is created.
            if row.getattr("rate")?.extract::<String>()? != "0"
                || row.getattr("reference")?.extract::<String>()? != "0"
                || row.getattr("fees")?.len()? != 0
            {
                return Err(error("FX invalidation unused fields"));
            }
            A::FxInvalidation {
                asset: currency(*c)?,
                reason: FxInvalidationReasonV1::try_from(*reason).map_err(error)?,
            }
        }
        ("mark", [i, age]) => A::MarkObservation {
            instrument: instrument(*i)?,
            value: reference.to_string().parse::<f64>().map_err(error)?,
            maximum_age_ns: *age,
        },
        ("configure_hedge_order_sides_v1", [a, symbol, bindings @ ..]) => {
            use quantbt_engine::orders::execution_v1::{HedgeOrderSidesV1, OrderActionV1};
            let mut position_sides = std::collections::BTreeMap::new();
            let (pairs, remainder) = bindings.as_chunks::<2>();
            for [order_id, side] in pairs {
                if position_sides
                    .insert(unsigned(*order_id)?, hedge_side(*side)?)
                    .is_some()
                {
                    return Err(error("duplicate hedge order ID"));
                }
            }
            if !remainder.is_empty() {
                return Err(error(
                    "hedge bindings require order ID and position side pairs",
                ));
            }
            A::Order(OrderActionV1::ConfigureHedgeOrderSidesV1(
                HedgeOrderSidesV1 {
                    account: physical(*a)?,
                    symbol: u32::try_from(*symbol).map_err(error)?,
                    position_sides,
                },
            ))
        }
        ("order_okx_liquidation_phase_v1", [phase, unit, account, legs @ ..])
        | ("order_okx_liquidation_search_v1", [phase, unit, account, legs @ ..]) => {
            use quantbt_engine::orders::execution_v1::{
                MAX_OKX_LIQUIDATION_CANDIDATES_V1, OkxLiquidationLegV1, OkxLiquidationMandateV1,
                OkxLiquidationPhaseV1, OkxLiquidationSearchV1, OrderActionV1,
                OrderMaintenanceCheckV1,
            };
            let (phase, length) = match phase {
                1 => (OkxLiquidationPhaseV1::Ddh1, 8),
                2 => (OkxLiquidationPhaseV1::Ddh2, 8),
                3 => (OkxLiquidationPhaseV1::Basis, 16),
                _ => return Err(error("unsupported OKX liquidation phase")),
            };
            let (step, legs) = if kind == "order_okx_liquidation_search_v1" {
                let [step, legs @ ..] = legs else {
                    return Err(error("missing OKX liquidation search step"));
                };
                if *step <= 0
                    || legs.len() < length
                    || legs.len() % 8 != 0
                    || legs.len() / 8 > MAX_OKX_LIQUIDATION_CANDIDATES_V1
                {
                    return Err(error("OKX liquidation search candidate or step bound"));
                }
                (Some(*step), legs)
            } else {
                if legs.len() != length {
                    return Err(error(
                        "OKX liquidation requires one DDH leg or two basis legs",
                    ));
                }
                (None, legs)
            };
            let account = physical(*account)?;
            let (legs, _) = legs.as_chunks::<8>();
            let legs = legs
                .iter()
                .map(
                    |[symbol, order, task, command, lots, limit, quote, expiry_at]| {
                        Ok(OkxLiquidationLegV1 {
                            authority: OrderMaintenanceCheckV1 {
                                account,
                                symbol: u32::try_from(*symbol).map_err(error)?,
                                order_id: unsigned(*order)?,
                                task_id: unsigned(*task)?,
                                command_id: unsigned(*command)?,
                                maximum_lots: *lots,
                                limit_ticks: *limit,
                            },
                            quote_event_id: unsigned(*quote)?,
                            expiry_at: *expiry_at,
                        })
                    },
                )
                .collect::<PyResult<_>>()?;
            let mandate = OkxLiquidationMandateV1 {
                phase,
                unit_id: unsigned(*unit)?,
                legs,
            };
            A::Order(match step {
                Some(size_step) => OrderActionV1::OkxLiquidationSearchV1(OkxLiquidationSearchV1 {
                    mandate,
                    size_step,
                }),
                None => OrderActionV1::OkxLiquidationCheckV1(mandate),
            })
        }
        ("order_maintenance_ioc_by_side_v1", values @ [_, _, _, _, _, _, _, _])
        | ("order_maintenance_ioc_v1", values @ [_, _, _, _, _, _, _])
        | ("bar1m_maintenance_detection_v1", values @ [_, _, _, _, _, _, _, _, _]) => {
            use quantbt_engine::orders::execution_v1::{OrderActionV1, OrderMaintenanceCheckV1};
            let [a, symbol, order, task, command, lots, limit, remaining @ ..] = values else {
                unreachable!("recognized maintenance payload shape")
            };
            let check = OrderMaintenanceCheckV1 {
                account: physical(*a)?,
                symbol: u32::try_from(*symbol).map_err(error)?,
                order_id: unsigned(*order)?,
                task_id: unsigned(*task)?,
                command_id: unsigned(*command)?,
                maximum_lots: *lots,
                limit_ticks: *limit,
            };
            A::Order(if let [arrival_id, arrival_at] = remaining {
                OrderActionV1::ModeledBarMaintenanceDetectionV1 {
                    check,
                    arrival_event_id: unsigned(*arrival_id)?,
                    arrival_at: *arrival_at,
                }
            } else if let [side] = remaining {
                OrderActionV1::MaintenanceCheckBySide {
                    authority: check,
                    position_side: hedge_side(*side)?,
                }
            } else {
                OrderActionV1::MaintenanceCheck(check)
            })
        }
        (kind, values) if kind.starts_with("ta_bar_") => {
            if row.getattr("fees")?.len()? != 0 {
                return Err(error("OHLC controller events cannot contain carry fees"));
            }
            A::Order(crate::bar_controller_request::lower(kind, values)?)
        }
        _ => return Err(error("unsupported carry kind/payload shape")),
    };
    let mut fees = Vec::new();
    for fee in row.getattr("fees")?.try_iter()? {
        let fee = ints(&fee?)?;
        let [c, count, source] = fee.as_slice() else {
            return Err(error("fee row needs currency,count,source"));
        };
        fees.push(FinancialFeeV1 {
            currency: currency(*c)?,
            count: *count,
            source_id: unsigned(*source)?,
        });
        if fees.len() > 16 {
            return Err(error("too many event fees"));
        }
    }
    let causes = ints(&row.getattr("causes")?)?
        .into_iter()
        .map(unsigned)
        .collect::<PyResult<Vec<_>>>()?;
    if causes.len() > 16 {
        return Err(error("too many event causes"));
    }
    let received = row.getattr("received_at")?;
    Ok(CarryEventV1 {
        event_id: unsigned(int_attr(row, "event_id")?)?,
        source_id: unsigned(int_attr(row, "source_id")?)?,
        source_sequence: unsigned(int_attr(row, "source_sequence")?)?,
        economic_at: int_attr(row, "economic_at")?,
        available_at,
        received_at: if received.is_none() {
            available_at
        } else {
            integer(&received)?
        },
        microstep: u32::try_from(int_attr(row, "microstep")?).map_err(error)?,
        revision: u32::try_from(int_attr(row, "revision")?).map_err(error)?,
        causes,
        fees,
        action,
    })
}

pub(crate) fn lower(request: &Bound<'_, PyAny>) -> PyResult<Option<CarryBundleV1>> {
    let bundle = request.getattr("carry_bundle")?;
    if bundle.is_none() {
        return Ok(None);
    }
    if int_attr(&bundle, "schema_version")? != 1
        || bundle.getattr("correction_policy")?.extract::<String>()?
            != "retain_observed_entitlement_v1"
    {
        return Err(error("unsupported carry schema/correction policy"));
    }
    let maximum_events = usize::try_from(int_attr(&bundle, "maximum_events")?).map_err(error)?;
    if !(1..=1_000_000).contains(&maximum_events) {
        return Err(error("bounded carry event capacity required"));
    }
    let mut events = Vec::new();
    for row in bundle.getattr("events")?.try_iter()? {
        if events.len() >= maximum_events {
            return Err(error("carry tape exceeds capacity"));
        }
        events.push(lower_event(&row?)?);
    }
    Ok(Some(CarryBundleV1 {
        version: 1,
        events,
        maximum_events,
        max_events_per_timestamp: usize::try_from(int_attr(&bundle, "max_events_per_timestamp")?)
            .map_err(error)?,
        max_microstep: u32::try_from(int_attr(&bundle, "max_microstep")?).map_err(error)?,
    }))
}
