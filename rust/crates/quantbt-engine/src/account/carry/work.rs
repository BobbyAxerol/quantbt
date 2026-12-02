//! Compact work observations, never a financial admission or mutation authority.
use super::CarrySessionV1;
use crate::account::native_currency::FinancialAccountV1;

pub const FINANCIAL_WORK_SCHEMA_V1: u32 = 1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CommandWorkOriginV1 {
    StaticExternal,
    Callback,
    Algorithm,
    Package,
    BarController,
    AtomicPackage,
    AlreadyCountedClient,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct SubmittedCommandWorkV1 {
    pub static_external: Option<u64>,
    pub callback: Option<u64>,
    pub algorithm: Option<u64>,
    pub package: Option<u64>,
    pub bar_controller: Option<u64>,
    pub atomic_package: Option<u64>,
}

impl Default for SubmittedCommandWorkV1 {
    fn default() -> Self {
        Self {
            static_external: Some(0),
            callback: Some(0),
            algorithm: Some(0),
            package: Some(0),
            bar_controller: Some(0),
            atomic_package: Some(0),
        }
    }
}

impl SubmittedCommandWorkV1 {
    pub fn observe(&mut self, origin: CommandWorkOriginV1, elements: usize) {
        let target = match origin {
            CommandWorkOriginV1::StaticExternal => &mut self.static_external,
            CommandWorkOriginV1::Callback => &mut self.callback,
            CommandWorkOriginV1::Algorithm => &mut self.algorithm,
            CommandWorkOriginV1::Package => &mut self.package,
            CommandWorkOriginV1::BarController => &mut self.bar_controller,
            CommandWorkOriginV1::AtomicPackage => &mut self.atomic_package,
            CommandWorkOriginV1::AlreadyCountedClient => return,
        };
        *target = target.and_then(|old| {
            u64::try_from(elements)
                .ok()
                .and_then(|n| old.checked_add(n))
        });
    }

    pub fn total(&self) -> Option<u64> {
        [
            self.static_external,
            self.callback,
            self.algorithm,
            self.package,
            self.bar_controller,
            self.atomic_package,
        ]
        .into_iter()
        .try_fold(0u64, |total, value| total.checked_add(value?))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FinancialWorkSnapshotV1 {
    pub schema_version: u32,
    pub account_owner: u64,
    pub account_generation: u64,
    pub original_nonzero_fills: Option<u64>,
    pub order_contract: bool,
    pub bar_controller_contract: bool,
    pub commands: SubmittedCommandWorkV1,
}

impl FinancialWorkSnapshotV1 {
    pub fn account_only(account: &FinancialAccountV1) -> Self {
        Self {
            schema_version: FINANCIAL_WORK_SCHEMA_V1,
            account_owner: account.owner,
            account_generation: account.generation,
            original_nonzero_fills: account.original_nonzero_fill_count(),
            order_contract: false,
            bar_controller_contract: false,
            commands: SubmittedCommandWorkV1::default(),
        }
    }
}

impl CarrySessionV1 {
    /// Non-advancing and available even when valuation/reporting is incomplete.
    pub fn actual_work_snapshot(&self) -> FinancialWorkSnapshotV1 {
        FinancialWorkSnapshotV1 {
            order_contract: self.work_order_contract,
            bar_controller_contract: self.work_bar_controller_contract,
            commands: self.submitted_command_work,
            ..FinancialWorkSnapshotV1::account_only(&self.account)
        }
    }

    pub(super) fn observe_submitted_commands(&mut self, origin: CommandWorkOriginV1, count: usize) {
        self.work_order_contract = true;
        self.submitted_command_work.observe(origin, count);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn disjoint_attempts_are_not_unique_or_accepted_commands() {
        let mut work = SubmittedCommandWorkV1::default();
        work.observe(CommandWorkOriginV1::StaticExternal, 2);
        work.observe(CommandWorkOriginV1::Callback, 3);
        work.observe(CommandWorkOriginV1::AlreadyCountedClient, 5);
        for origin in [
            CommandWorkOriginV1::Algorithm,
            CommandWorkOriginV1::Package,
            CommandWorkOriginV1::BarController,
            CommandWorkOriginV1::AtomicPackage,
        ] {
            work.observe(origin, 1);
        }
        assert_eq!(work.total(), Some(9));
        assert_eq!(work.callback, Some(3));
        let before = work;
        work.observe(CommandWorkOriginV1::Algorithm, 0);
        assert_eq!(before, work);
    }

    #[test]
    fn overflow_is_unavailable_and_cannot_reject_finance_or_become_zero() {
        let mut work = SubmittedCommandWorkV1 {
            callback: Some(u64::MAX),
            ..SubmittedCommandWorkV1::default()
        };
        work.observe(CommandWorkOriginV1::Callback, 1);
        assert_eq!(work.callback, None);
        assert_eq!(work.total(), None);
        work.observe(CommandWorkOriginV1::Callback, 0);
        assert_eq!(work.callback, None);
        work = SubmittedCommandWorkV1 {
            algorithm: Some(u64::MAX),
            package: Some(1),
            ..SubmittedCommandWorkV1::default()
        };
        assert_eq!(work.total(), None);
    }
}
