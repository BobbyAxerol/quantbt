//! Bounded opt-in parent quantity state, separate from quote/profile revisions.
use super::PackagePolicyV1;
use crate::account::native_currency::{FinancialErrorV1, FinancialResult};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeMap;

pub const PACKAGE_PARENT_CONTROL_SCHEMA_V1: u32 = 1;
pub const MAX_PARENT_COMMANDS_V1: usize = 4096;

#[derive(Clone, Debug, PartialEq, Eq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum PackageParentActionV1 {
    Cancel,
    ReplaceTotal { target_units: i64 },
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct PackageParentCommandV1 {
    pub command_id: u64,
    pub package_id: u64,
    pub account: AccountId,
    pub expected_revision: u64,
    pub new_revision: u64,
    pub action: PackageParentActionV1,
}

impl PackageParentCommandV1 {
    pub fn validate(&self) -> FinancialResult<()> {
        if self.expected_revision.checked_add(1) != Some(self.new_revision)
            || matches!(self.action, PackageParentActionV1::ReplaceTotal { target_units } if target_units <= 0)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "parent command revision/total",
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct PackageParentReceiptV1 {
    pub command: PackageParentCommandV1,
    pub request_event_id: Option<u64>,
    pub requested_at: Option<i64>,
    pub effective_at: Option<i64>,
    pub received_at: Option<i64>,
    pub delivered: bool,
    pub accepted: Option<bool>,
    pub accepted_target_units: Option<i64>,
    #[serde(with="crate::checkpoint_codec::labels::optional") ]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct PackageAtomicAttemptV1 {
    pub revision: u64,
    pub units: i64,
    pub quote_id: Option<u64>,
    pub committed: Option<bool>,
    pub cause_event_id: Option<u64>,
    pub delivered: bool,
}

#[derive(Clone, Debug, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct PackageParentStateV1 {
    pub original_target_units: i64,
    pub accepted_target_units: i64,
    pub known_target_units: i64,
    pub revision: u64,
    pub known_revision: u64,
    pub canceled: bool,
    pub known_canceled: bool,
    pub active_attempt: Option<u64>,
    pub attempts: BTreeMap<u64, PackageAtomicAttemptV1>,
    pub commands: BTreeMap<u64, PackageParentReceiptV1>,
}

impl PackageParentStateV1 {
    pub fn new(target: i64, policy: PackagePolicyV1) -> FinancialResult<Self> {
        if target <= 0
            || !matches!(
                policy,
                PackagePolicyV1::SimAccountAtomic
                    | PackagePolicyV1::ModeledNativeSpread
                    | PackagePolicyV1::ModeledRfq
            )
        {
            return Err(FinancialErrorV1::InvalidInput(
                "parent controls require atomic policy",
            ));
        }
        Ok(Self {
            original_target_units: target,
            accepted_target_units: target,
            known_target_units: target,
            revision: 0,
            known_revision: 0,
            canceled: false,
            known_canceled: false,
            active_attempt: None,
            attempts: BTreeMap::new(),
            commands: BTreeMap::new(),
        })
    }

    pub fn register(&mut self, command: &PackageParentCommandV1) -> FinancialResult<()> {
        command.validate()?;
        if let Some(old) = self.commands.get(&command.command_id) {
            return if old.command == *command {
                Ok(())
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        if self.commands.len() >= MAX_PARENT_COMMANDS_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        self.commands.insert(
            command.command_id,
            PackageParentReceiptV1 {
                command: command.clone(),
                request_event_id: None,
                requested_at: None,
                effective_at: None,
                received_at: None,
                delivered: false,
                accepted: None,
                accepted_target_units: None,
                reason: None,
            },
        );
        Ok(())
    }

    pub fn client_waiting(&self) -> bool {
        self.commands
            .values()
            .any(|c| c.requested_at.is_some() && !c.delivered)
            || self
                .attempts
                .values()
                .any(|a| a.committed.is_some() && !a.delivered)
    }

    pub fn begin_attempt(
        &mut self,
        token: u64,
        units: i64,
        quote_id: Option<u64>,
    ) -> FinancialResult<()> {
        if units <= 0
            || self.canceled
            || self.active_attempt.is_some()
            || self.attempts.contains_key(&token)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "parent attempt identity/state",
            ));
        }
        // Existing per-node maximum_attempts is at most32; never grow a second
        // unbounded history or discard an undelivered receipt to make room.
        if self.attempts.len() >= 32 {
            return Err(FinancialErrorV1::Capacity);
        }
        self.attempts.insert(
            token,
            PackageAtomicAttemptV1 {
                revision: self.revision,
                units,
                quote_id,
                committed: None,
                cause_event_id: None,
                delivered: false,
            },
        );
        self.active_attempt = Some(token);
        Ok(())
    }

    pub fn eligible_attempt(&self, token: u64) -> bool {
        !self.canceled
            && self.active_attempt == Some(token)
            && self
                .attempts
                .get(&token)
                .is_some_and(|a| a.revision == self.revision && a.committed.is_none())
    }

    pub fn apply(
        &mut self,
        command_id: u64,
        matched: i64,
        terminal: bool,
    ) -> FinancialResult<bool> {
        if matched < 0 || matched > self.accepted_target_units {
            return Err(FinancialErrorV1::InvalidInput(
                "parent matched quantity invariant",
            ));
        }
        let command = self
            .commands
            .get(&command_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "unknown registered parent command",
            ))?
            .command
            .clone();
        let reason = if self.canceled || terminal || matched == self.accepted_target_units {
            Some("PARENT_TERMINAL")
        } else if command.expected_revision != self.revision {
            Some("PARENT_STALE_REVISION")
        } else if matches!(command.action, PackageParentActionV1::ReplaceTotal { target_units } if target_units < matched)
        {
            Some("PARENT_TOTAL_BELOW_MATCHED")
        } else {
            None
        };
        let receipt = self
            .commands
            .get_mut(&command_id)
            .expect("registered command");
        if receipt.accepted.is_some() {
            return Err(FinancialErrorV1::InvalidInput(
                "parent command applied twice",
            ));
        }
        receipt.accepted = Some(reason.is_none());
        receipt.reason = reason;
        if reason.is_none() {
            match command.action {
                PackageParentActionV1::Cancel => self.canceled = true,
                PackageParentActionV1::ReplaceTotal { target_units } => {
                    self.accepted_target_units = target_units
                }
            }
            self.revision = command.new_revision;
            // Queued old work is superseded. Its attempt and any committed
            // feedback remain independently retained and deliverable.
            self.active_attempt = None;
        }
        receipt.accepted_target_units = Some(self.accepted_target_units);
        Ok(reason.is_none())
    }

    pub fn quantities(&self, matched: i64, terminal: bool) -> FinancialResult<(i64, i64)> {
        if matched < 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "negative parent matched quantity",
            ));
        }
        let remaining = self
            .accepted_target_units
            .checked_sub(matched)
            .filter(|v| *v >= 0)
            .ok_or(FinancialErrorV1::Overflow)?;
        Ok(if self.canceled || terminal {
            (0, remaining)
        } else {
            (remaining, 0)
        })
    }
}
