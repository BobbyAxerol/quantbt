//! Bounded state over the existing order, clock and financial owners.
mod guards;
mod ingress;
mod runtime;
pub(in crate::account::carry) use ingress::validate_ingress;

#[cfg(test)]
mod tests;

use crate::{
    account::{carry::*, native_currency::*},
    orders::{close_all_v1::*, execution_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::{ids::TimestampNs, quantity_contract::PriceDomain};

fn invalid<T>(reason: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(reason))
}

fn times(at: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(at),
        available: TimestampNs(at),
        received: TimestampNs(at),
    }
}

fn validate_binding(
    spec: &CloseAllSpecV1,
    profile: &OrderExecutionProfileV1,
    bindings: &[OrderInstrumentBindingV1],
    plan: &FinancialPlanV1,
) -> FinancialResult<()> {
    let binding = bindings
        .iter()
        .find(|b| b.symbol == spec.symbol)
        .ok_or(FinancialErrorV1::UnknownInstrument)?;
    let definition = plan
        .instruments
        .get(spec.instrument.0 as usize)
        .ok_or(FinancialErrorV1::UnknownInstrument)?;
    if profile.revision != spec.profile_revision
        || !plan.accounts.contains(&spec.account)
        || binding.definition_revision != spec.mandate.definition_revision
        || binding.kind
            != (OrderInstrumentKindV1::Position {
                instrument: spec.instrument,
            })
        || definition.product != FinancialProductV1::Linear
        || definition.price_domain != PriceDomain::Positive
        || definition.quantity_quantum != binding.quantity_quantum
        || bindings.iter().filter(|b| b.kind == binding.kind).count() != 1
    {
        return invalid("close-all native profile/definition/account/linear-position binding");
    }
    Ok(())
}
