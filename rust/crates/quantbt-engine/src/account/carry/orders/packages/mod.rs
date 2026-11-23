//! Package orchestration emits commands into the existing financial session.
mod adverse;
mod atomic;
#[cfg(test)]
mod atomic_tests;
mod financial;
mod hedge;
mod lifecycle;
mod parent;
mod parent_atomic;
#[cfg(test)]
mod parent_tests;
mod runtime;
mod sync;
mod trade;
mod validation;
mod views;

use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::AlgorithmLocusV1, execution_v1::*, packages_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::ids::{AccountId, CurrencyId, TimestampNs};
use std::collections::{BTreeMap, BTreeSet};

fn times(at: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(at),
        available: TimestampNs(at),
        received: TimestampNs(at),
    }
}
fn actor(locus: AlgorithmLocusV1) -> ActorV1 {
    match locus {
        AlgorithmLocusV1::Client => ActorV1::Client,
        AlgorithmLocusV1::Native => ActorV1::Native,
    }
}
fn atomic(policy: PackagePolicyV1) -> bool {
    matches!(
        policy,
        PackagePolicyV1::SimAccountAtomic
            | PackagePolicyV1::ModeledNativeSpread
            | PackagePolicyV1::ModeledRfq
    )
}
fn invalid<T>(reason: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(reason))
}
