//! Versioned, bounded parent input; no account has been allocated by this reader.
use super::super::{guards::SETUP_ID, limits::Limits, parse::*};
use pyo3::{prelude::*, types::PyAny};
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, packages_v1::*},
};
use std::collections::BTreeMap;

pub(super) fn merge(
    bundle: &Bound<'_, PyAny>,
    specs: &[PackageSpecV1],
    native: &FinancialReplayRequestV1,
    started_at: i64,
    limits: Limits,
    added: &mut Vec<CarryEventV1>,
    package_setup: u64,
) -> PyResult<Vec<PackageParentCommandV1>> {
    if unsigned(bundle, "schema_version")? != u64::from(PACKAGE_PARENT_CONTROL_SCHEMA_V1) {
        return Err(error("parent control schema"));
    }
    let commands = rows(bundle, "commands", MAX_PARENT_COMMANDS_V1)?;
    if commands.is_empty() {
        return Err(error("parent commands must be nonempty"));
    }
    limits.input_size(&[native.operations.len(), added.len(), commands.len(), 1])?;
    let mut logical = BTreeMap::<u64, PackageParentCommandV1>::new();
    let mut events = Vec::with_capacity(commands.len());
    for row in commands.iter() {
        let account = crate::financial_request::physical(signed(&row, "account")?)?;
        let action = match text(&row, "action")?.as_str() {
            "cancel" if row.getattr("target_total_units")?.is_none() => {
                PackageParentActionV1::Cancel
            }
            "replace_total" => PackageParentActionV1::ReplaceTotal {
                target_units: count(&row, "target_total_units", 1)?,
            },
            _ => return Err(error("parent action/total")),
        };
        let command = PackageParentCommandV1 {
            command_id: unsigned(&row, "command_id")?,
            package_id: unsigned(&row, "package_id")?,
            account,
            expected_revision: unsigned(&row, "expected_revision")?,
            new_revision: unsigned(&row, "new_revision")?,
            action,
        };
        command
            .validate()
            .map_err(|e| error(format!("parent command: {e:?}")))?;
        let spec = specs
            .iter()
            .find(|s| s.package_id == command.package_id)
            .ok_or_else(|| error("unknown parent package"))?;
        if spec.account != command.account
            || !matches!(
                spec.policy,
                PackagePolicyV1::SimAccountAtomic
                    | PackagePolicyV1::ModeledNativeSpread
                    | PackagePolicyV1::ModeledRfq
            )
        {
            return Err(error("parent package/account/atomic policy"));
        }
        if let Some(old) = logical.insert(command.command_id, command.clone()) {
            if old != command {
                return Err(error("conflicting logical parent command"));
            }
        }
        let mut event = super::super::external(
            &row,
            OrderActionV1::PackageParentRequest(command),
            started_at,
            limits,
        )?;
        event.revision = small(&row, "event_revision")?;
        let requested = event.available_at.max(event.received_at);
        if event.economic_at < spec.starts_at || requested >= spec.deadline_at {
            return Err(error("parent request outside package horizon"));
        }
        let mut seen = std::collections::BTreeSet::new();
        for cause in rows(&row, "causes", 16)?.iter() {
            let cause = integer(&cause, "parent cause")?;
            if cause < 0
                || cause as u64 >= SETUP_ID
                || cause as u64 == event.event_id
                || !seen.insert(cause as u64)
            {
                return Err(error("parent cause namespace/self/duplicate"));
            }
            event.causes.push(cause as u64);
        }
        event.causes.push(package_setup);
        events.push(event);
    }
    added.extend(events);
    Ok(logical.into_values().collect())
}
