//! Cold typed request lowering. Python supplies facts, never account mutations.
use pyo3::{exceptions::PyValueError, prelude::*, types::PyBool};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1},
};
use quantbt_engine::account::native_currency::*;
use std::collections::BTreeMap;
use std::sync::Arc;

fn error(message: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(message.to_string())
}
pub(crate) fn integer(value: &Bound<'_, PyAny>) -> PyResult<i64> {
    if value.is_instance_of::<PyBool>() {
        return Err(error("boolean is not an exact financial count/ID"));
    }
    value.extract()
}
pub(crate) fn int_attr(value: &Bound<'_, PyAny>, name: &str) -> PyResult<i64> {
    integer(&value.getattr(name)?)
}
pub(crate) fn unsigned(value: i64) -> PyResult<u64> {
    u64::try_from(value).map_err(error)
}
pub(crate) fn physical(value: i64) -> PyResult<AccountId> {
    Ok(AccountId(u32::try_from(value).map_err(error)?))
}
pub(crate) fn currency(value: i64) -> PyResult<CurrencyId> {
    Ok(CurrencyId(u16::try_from(value).map_err(error)?))
}
pub(crate) fn instrument(value: i64) -> PyResult<InstrumentId> {
    Ok(InstrumentId(u32::try_from(value).map_err(error)?))
}
pub(crate) fn hedge_side(value: i64) -> PyResult<PositionSideV1> {
    match value {
        1 => Ok(PositionSideV1::Long),
        2 => Ok(PositionSideV1::Short),
        _ => Err(error("hedge position side must be Long or Short")),
    }
}
pub(crate) fn exact(value: &Bound<'_, PyAny>, name: &str) -> PyResult<ExactDecimalV1> {
    value
        .getattr(name)?
        .extract::<String>()?
        .parse()
        .map_err(error)
}
pub(crate) fn ints(value: &Bound<'_, PyAny>) -> PyResult<Vec<i64>> {
    value.try_iter()?.map(|v| integer(&v?)).collect()
}
fn optional_id(value: &Bound<'_, PyAny>, name: &str) -> PyResult<Option<u64>> {
    let id = value.getattr(name)?;
    if id.is_none() {
        Ok(None)
    } else {
        Ok(Some(unsigned(integer(&id)?)?))
    }
}
fn resources(value: &Bound<'_, PyAny>) -> PyResult<Vec<ResourceAmountV1>> {
    value
        .try_iter()?
        .map(|row| {
            let row = ints(&row?)?;
            if row.len() != 2 {
                return Err(error("resource row requires currency/count"));
            }
            Ok(ResourceAmountV1 {
                currency: currency(row[0])?,
                count: row[1],
            })
        })
        .collect()
}

pub(crate) fn operation(value: &Bound<'_, PyAny>, depth: u32) -> PyResult<FinancialOperationV1> {
    if depth > 1 {
        return Err(error("nested correction is unsupported"));
    }
    let kind = value.getattr("kind")?.extract::<String>()?;
    let payload = ints(&value.getattr("payload")?)?;
    let resources = resources(&value.getattr("resources")?)?;
    let reservation_id = optional_id(value, "reservation_id")?;
    let replacement = value.getattr("replacement")?;
    let price = exact(value, "price")?;
    use FinancialOperationKindV1 as K;
    let kind = match (kind.as_str(), payload.as_slice()) {
        (name, [account, asset, count])
            if matches!(
                name,
                "borrow"
                    | "repay"
                    | "accrue_interest"
                    | "capitalize_interest"
                    | "pay_interest"
                    | "accrue_receivable"
                    | "settle_receivable"
                    | "accrue_payable"
                    | "settle_payable"
                    | "lock"
                    | "unlock"
            ) =>
        {
            let account = physical(*account)?;
            let amount = ResourceAmountV1 {
                currency: currency(*asset)?,
                count: *count,
            };
            match name {
                "borrow" => K::Borrow { account, amount },
                "repay" => K::Repay { account, amount },
                "accrue_interest" => K::AccrueInterest { account, amount },
                "capitalize_interest" => K::CapitalizeInterest { account, amount },
                "pay_interest" => K::PayInterest { account, amount },
                "accrue_receivable" => K::AccrueReceivable { account, amount },
                "settle_receivable" => K::SettleReceivable { account, amount },
                "accrue_payable" => K::AccruePayable { account, amount },
                "settle_payable" => K::SettlePayable { account, amount },
                "lock" => K::Lock { account, amount },
                _ => K::Unlock { account, amount },
            }
        }
        ("capital", [from, to, asset, count]) => K::Capital {
            from: if *from == -1 {
                None
            } else {
                Some(physical(*from)?)
            },
            to: if *to == -1 {
                None
            } else {
                Some(physical(*to)?)
            },
            amount: ResourceAmountV1 {
                currency: currency(*asset)?,
                count: *count,
            },
        },
        ("transfer_pending", [id, from, to, asset, count]) => {
            K::TransferPending(FinancialTransferClaimV1 {
                claim_id: unsigned(*id)?,
                from: physical(*from)?,
                to: physical(*to)?,
                amount: ResourceAmountV1 {
                    currency: currency(*asset)?,
                    count: *count,
                },
            })
        }
        ("settle_transfer", [id, count]) => K::SettleTransfer {
            claim_id: unsigned(*id)?,
            count: *count,
        },
        ("return_transfer", [id, count]) => K::ReturnTransfer {
            claim_id: unsigned(*id)?,
            count: *count,
        },
        ("spot_fill", [account, base, quote, base_count]) => K::SpotFill {
            account: physical(*account)?,
            base: currency(*base)?,
            quote: currency(*quote)?,
            base_count: *base_count,
            price,
        },
        ("position_fill", [account, symbol, lots]) => K::PositionFill {
            account: physical(*account)?,
            instrument: instrument(*symbol)?,
            lots: *lots,
            price,
        },
        ("position_fill_by_side_v1", [account, symbol, side, lots]) => K::PositionFillBySide {
            account: physical(*account)?,
            instrument: instrument(*symbol)?,
            position_side: hedge_side(*side)?,
            lots: *lots,
            price,
        },
        ("fee", [account]) => K::Fee {
            account: physical(*account)?,
        },
        (name, [account, asset, count])
            if matches!(name, "funding_cashflow" | "income_cashflow") =>
        {
            K::SettledCashflow {
                account: physical(*account)?,
                amount: ResourceAmountV1 {
                    currency: currency(*asset)?,
                    count: *count,
                },
                channel: if name == "funding_cashflow" {
                    SettledCashflowChannelV1::Funding
                } else {
                    SettledCashflowChannelV1::Income
                },
            }
        }
        ("reserve", [account, id, parent, package]) => K::Reserve(FinancialReservationV1 {
            id: unsigned(*id)?,
            account: physical(*account)?,
            parent_id: unsigned(*parent)?,
            package_id: unsigned(*package)?,
            remaining: resources.clone(),
        }),
        ("release", [id]) => K::Release { id: unsigned(*id)? },
        ("correction", [target]) if !replacement.is_none() => K::Correction {
            target: unsigned(*target)?,
            replacement: Box::new(operation(&replacement, depth + 1)?),
        },
        _ => return Err(error("unsupported financial operation or payload shape")),
    };
    if !matches!(
        kind,
        K::SpotFill { .. } | K::PositionFill { .. } | K::PositionFillBySide { .. }
    ) && price.coefficient() != 0
    {
        return Err(error("price is not consumed by this operation"));
    }
    if !matches!(kind, K::Correction { .. }) && !replacement.is_none() {
        return Err(error("unexpected replacement"));
    }
    if !matches!(kind, K::Reserve(_)) && reservation_id.is_none() && !resources.is_empty() {
        return Err(error("unbound remainder resources"));
    }
    let fees = value
        .getattr("fees")?
        .try_iter()?
        .map(|row| {
            let row = ints(&row?)?;
            if row.len() != 3 {
                return Err(error("fee requires currency/count/source"));
            }
            Ok(FinancialFeeV1 {
                currency: currency(row[0])?,
                count: row[1],
                source_id: unsigned(row[2])?,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;
    Ok(FinancialOperationV1 {
        operation_id: unsigned(int_attr(value, "operation_id")?)?,
        source_event_id: unsigned(int_attr(value, "source_event_id")?)?,
        causation_id: optional_id(value, "causation_id")?,
        correlation_id: unsigned(int_attr(value, "correlation_id")?)?,
        economic_at: int_attr(value, "economic_at")?,
        available_at: int_attr(value, "available_at")?,
        definition_revision: unsigned(int_attr(value, "definition_revision")?)?,
        revision: u32::try_from(int_attr(value, "revision")?).map_err(error)?,
        kind,
        fees,
        reservation: reservation_id.map(|id| ReservationUseV1 {
            id,
            required_remainder: resources,
        }),
    })
}

pub(crate) fn price(value: &Bound<'_, PyAny>) -> PyResult<Option<FinancialPriceV1>> {
    if value.is_none() {
        return Ok(None);
    }
    Ok(Some(FinancialPriceV1 {
        value: value.getattr("value")?.extract()?,
        economic_at: int_attr(value, "economic_at")?,
        available_at: int_attr(value, "available_at")?,
        revision: unsigned(int_attr(value, "revision")?)?,
        maximum_age_ns: int_attr(value, "maximum_age_ns")?,
    }))
}

pub(crate) fn lower(value: &Bound<'_, PyAny>) -> PyResult<FinancialReplayRequestV1> {
    let schema = int_attr(value, "schema_version")?;
    if schema != 1 && !(schema == 2 && crate::financial_audit_request::validate_component(value)?) {
        return Err(error("unsupported financial request schema"));
    }
    let maximum_operations =
        usize::try_from(int_attr(value, "maximum_operations")?).map_err(error)?;
    if maximum_operations == 0 || maximum_operations > 1_000_000 {
        return Err(error(
            "financial retention capacity outside bounded contract",
        ));
    }
    let accounts = ints(&value.getattr("accounts")?)?
        .into_iter()
        .map(physical)
        .collect::<PyResult<Vec<_>>>()?;
    let currencies = value
        .getattr("currencies")?
        .try_iter()?
        .map(|row| {
            let row = row?;
            Ok(NativeCurrencySpecV1 {
                quantum: DecimalQuantumV1::new(exact(&row, "quantum")?).map_err(error)?,
                rounding: row
                    .getattr("rounding")?
                    .extract::<String>()?
                    .parse()
                    .map_err(error)?,
                principal_limit: int_attr(&row, "principal_limit")?,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;
    let instruments = value
        .getattr("instruments")?
        .try_iter()?
        .map(|row| {
            let row = row?;
            let product = match row.getattr("product")?.extract::<String>()?.as_str() {
                "linear" => FinancialProductV1::Linear,
                "premium" => FinancialProductV1::Premium,
                "inverse" => FinancialProductV1::Inverse,
                _ => return Err(error("unsupported financial product")),
            };
            Ok(FinancialInstrumentV1 {
                settlement: currency(int_attr(&row, "settlement")?)?,
                quantity_quantum: DecimalQuantumV1::new(exact(&row, "quantity_quantum")?)
                    .map_err(error)?,
                multiplier: exact(&row, "multiplier")?,
                product,
                price_domain: row
                    .getattr("price_domain")?
                    .extract::<String>()?
                    .parse()
                    .map_err(error)?,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;
    let mut opening = FinancialStateV1 {
        balances: BTreeMap::new(),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    };
    for row in value.getattr("opening_balances")?.try_iter()? {
        let row = row?;
        let account = physical(integer(&row.get_item(0)?)?)?;
        let asset = currency(integer(&row.get_item(1)?)?)?;
        if row.len()? != 3 {
            return Err(error("opening balance shape"));
        }
        let counts = ints(&row.get_item(2)?)?;
        let [
            available,
            reserved,
            locked,
            principal,
            interest,
            receivable,
            payable,
        ] = counts.as_slice()
        else {
            return Err(error("opening seven buckets required"));
        };
        if opening
            .balances
            .insert(
                (account, asset),
                NativeBalanceV1 {
                    available: *available,
                    reserved: *reserved,
                    locked: *locked,
                    principal: *principal,
                    interest: *interest,
                    receivable: *receivable,
                    payable: *payable,
                },
            )
            .is_some()
        {
            return Err(error("duplicate opening balance"));
        }
    }
    for row in value.getattr("opening_positions")?.try_iter()? {
        let row = row?;
        if row.len()? != 5 {
            return Err(error("opening position shape"));
        }
        let key = (
            physical(integer(&row.get_item(0)?)?)?,
            instrument(integer(&row.get_item(1)?)?)?,
        );
        let position = FinancialPositionV1 {
            lots: integer(&row.get_item(2)?)?,
            average_entry: row.get_item(3)?.extract()?,
            realized_native_count: integer(&row.get_item(4)?)?,
        };
        if opening.positions.insert(key, position).is_some() {
            return Err(error("duplicate opening position"));
        }
    }
    for row in value.getattr("opening_reservations")?.try_iter()? {
        let row = row?;
        let reservation = FinancialReservationV1 {
            id: unsigned(int_attr(&row, "reservation_id")?)?,
            account: physical(int_attr(&row, "account")?)?,
            parent_id: unsigned(int_attr(&row, "parent_id")?)?,
            package_id: unsigned(int_attr(&row, "package_id")?)?,
            remaining: resources(&row.getattr("resources")?)?,
        };
        if opening
            .reservations
            .insert(reservation.id, reservation)
            .is_some()
        {
            return Err(error("duplicate opening reservation"));
        }
    }
    let mut operations = Vec::new();
    for row in value.getattr("opening_transfer_claims")?.try_iter()? {
        let row = row?;
        let claim = FinancialTransferClaimV1 {
            claim_id: unsigned(int_attr(&row, "claim_id")?)?,
            from: physical(int_attr(&row, "source_account")?)?,
            to: physical(int_attr(&row, "destination_account")?)?,
            amount: ResourceAmountV1 {
                currency: currency(int_attr(&row, "currency")?)?,
                count: int_attr(&row, "count")?,
            },
        };
        if opening
            .transfer_claims
            .insert(claim.claim_id, claim)
            .is_some()
        {
            return Err(error("duplicate opening transfer claim"));
        }
    }
    for row in value.getattr("operations")?.try_iter()? {
        if operations.len() >= maximum_operations {
            return Err(error("operation tape exceeds capacity"));
        }
        operations.push(operation(&row?, 0)?);
    }
    let fx = value
        .getattr("fx")?
        .try_iter()?
        .map(|v| price(&v?))
        .collect::<PyResult<Vec<_>>>()?;
    let marks = value
        .getattr("marks")?
        .try_iter()?
        .map(|v| price(&v?))
        .collect::<PyResult<Vec<_>>>()?;
    let mut haircuts = value.getattr("haircuts")?.extract::<Vec<f64>>()?;
    if haircuts.is_empty() {
        haircuts = vec![1.0; currencies.len()];
    }
    let mut locked = value.getattr("locked_collateral")?.extract::<Vec<bool>>()?;
    if locked.is_empty() {
        locked = vec![false; currencies.len()];
    }
    let admission = match value.getattr("admission")?.extract::<String>()?.as_str() {
        "recorded_fact" => FinancialAdmissionV1::RecordedFact,
        "model_proposal" => FinancialAdmissionV1::ModelProposal,
        _ => return Err(error("unsupported admission")),
    };
    let retention = match value.getattr("retention")?.extract::<String>()?.as_str() {
        "score" => FinancialRetentionV1::Score,
        "compact" => FinancialRetentionV1::Compact,
        "audit" => FinancialRetentionV1::Audit,
        _ => return Err(error("unsupported retention")),
    };
    Ok(FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts,
            currencies,
            instruments,
            maximum_operations,
        }),
        opening,
        operations,
        admission,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: int_attr(value, "as_of")?,
            reporting_currency: currency(int_attr(value, "reporting_currency")?)?,
            fx_to_reporting: fx,
            instrument_marks: marks,
            collateral_haircuts: haircuts,
            locked_collateral_eligible: locked,
            profile_revision: unsigned(int_attr(value, "profile_revision")?)?,
        },
    })
}
