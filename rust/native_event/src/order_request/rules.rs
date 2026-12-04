use super::{model, parse::*};
use pyo3::prelude::*;
use quantbt_domain::ids::{AccountId, CurrencyId};
use quantbt_engine::{
    account::native_currency::FinancialPlanV1,
    orders::execution_v1::{effective_rules::*, *},
};

pub(super) fn fees(row: &Bound<'_, PyAny>) -> PyResult<OrderActionV1> {
    let scope = FeeVolumeScopeV1 {
        account: AccountId(small(row, "account")?),
        currency: CurrencyId(u16::try_from(unsigned(row, "currency")?).map_err(error)?),
    };
    let schedules = rows(row, "schedules", 64)?
        .iter()
        .map(|schedule| {
            let tiers = rows(&schedule, "tiers", 64)?
                .iter()
                .map(|tier| {
                    let inherited = |name| -> PyResult<_> {
                        if tier.getattr(name)?.is_none() {
                            Ok(None)
                        } else {
                            Ok(Some(model::fees(&tier, name)?))
                        }
                    };
                    Ok(VolumeFeeTierV1 {
                        minimum_committed_count: count(&tier, "minimum_committed_count", 0)?,
                        maker_override: inherited("maker_fees")?,
                        taker_override: inherited("taker_fees")?,
                    })
                })
                .collect::<PyResult<Vec<_>>>()?;
            Ok(EffectiveFeeScheduleV1 {
                stamp: EffectiveRuleStampV1 {
                    revision: unsigned(&schedule, "revision")?,
                    effective_at: signed(&schedule, "effective_at")?,
                    available_at: signed(&schedule, "available_at")?,
                },
                tiers,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;
    Ok(OrderActionV1::ConfigureFees {
        scope,
        opening_volume_count: count(row, "opening_volume_count", 0)?,
        schedules,
    })
}

pub(super) fn definition(
    row: &Bound<'_, PyAny>,
    plan: &FinancialPlanV1,
) -> PyResult<OrderActionV1> {
    if text(row, "policy")? != "cancel_all" {
        return Err(error("unsupported definition policy"));
    }
    let binding = model::instrument_binding(&row.getattr("binding")?, plan)?;
    Ok(OrderActionV1::Definition {
        definition: EffectiveOrderDefinitionV1 {
            stamp: EffectiveRuleStampV1 {
                revision: binding.definition_revision,
                effective_at: signed(row, "economic_at")?,
                available_at: signed(row, "available_at")?,
            },
            binding,
            display_alias: text(row, "display_alias")?,
        },
        price_tick_multiple: count(row, "price_tick_multiple", 1)?,
    })
}
