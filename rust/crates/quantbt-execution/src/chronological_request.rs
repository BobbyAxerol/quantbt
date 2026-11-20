//! Typed exact-expiry admission over the existing chronological account owner.
//! This Rust request boundary does not certify an FFI or public native route.

use std::sync::Arc;

use quantbt_domain::cancel_creator_scope::{CANCEL_CREATOR_SCOPE_SCHEMA_V1, CancelCreatorScopeV1};
use quantbt_domain::chronological_commands::ChronologicalCommandTapeV1;
use quantbt_engine::public_event_score::{
    PUBLIC_EVENT_SCORE_SCHEMA_V1, PublicEventScoreOutputV1, PublicEventScorePolicyV1,
    PublicEventScorePreparationV1,
};
use quantbt_engine::{
    FullSession, NATIVE_EXECUTION_OUTPUT_VERSION_V1, NativeChronologicalOutputV1,
    NativeScoreOutputV1, OutputRequirementsV1, StaticOutputProfile,
};

use super::chronological::NativeChronologicalTemplateV2;
use super::{
    FingerprintWriter, NATIVE_EXECUTION_PROTOCOL_VERSION_V1, fingerprint_command_tape,
    hex_fingerprint, validate_command_tape,
};

pub const NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2: u16 = 2;
pub const NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2: &str = "native-chronological-request-v2";

/// Immutable commands, exact clocks, retention, and prepared execution identity.
/// Admission is pure: it never constructs or advances a `FullSession`.
#[derive(Clone)]
pub struct NativeChronologicalRequestV2 {
    template: Arc<NativeChronologicalTemplateV2>,
    tape: ChronologicalCommandTapeV1,
    requirements: OutputRequirementsV1,
    fingerprint: [u8; 32],
    public_score_plan: Option<NativePublicEventScorePlanV1>,
}

impl NativeChronologicalRequestV2 {
    pub fn new(
        template: Arc<NativeChronologicalTemplateV2>,
        tape: ChronologicalCommandTapeV1,
        requirements: OutputRequirementsV1,
    ) -> Result<Self, String> {
        requirements.validate()?;
        if tape.bars() != template.bar_count() {
            return Err("chronological request tape does not match prepared bars".to_owned());
        }
        if !tape.commands_at(0).is_empty() {
            return Err(
                "chronological request cannot submit commands at snapshot bar zero".to_owned(),
            );
        }
        validate_command_tape(tape.shape_tape(), template.instruments().len())?;
        let (start, end) = template.market_range();
        let closing = &template.market().timestamps_ns[start..end];
        let opening = template.profile().opening_ns();
        for (index, expiry) in tape.expiry_ns().iter().enumerate() {
            if let Some(expiry) = expiry
                && opening.binary_search(expiry).is_err()
                && closing.binary_search(expiry).is_err()
            {
                return Err(format!(
                    "chronological request command {index} expiry must name an explicit opening or closing boundary"
                ));
            }
        }
        let fingerprint = request_fingerprint(&template, &tape, requirements, None);
        Ok(Self {
            template,
            tape,
            requirements,
            fingerprint,
            public_score_plan: None,
        })
    }

    #[must_use]
    pub fn template(&self) -> &Arc<NativeChronologicalTemplateV2> {
        &self.template
    }

    #[must_use]
    pub const fn tape(&self) -> &ChronologicalCommandTapeV1 {
        &self.tape
    }

    pub fn with_cancel_creator_scopes(
        mut self,
        scopes: CancelCreatorScopeV1,
    ) -> Result<Self, String> {
        self.tape = self
            .tape
            .with_cancel_scopes(scopes)
            .map_err(|error| error.to_string())?;
        self.fingerprint = request_fingerprint(
            &self.template,
            &self.tape,
            self.requirements,
            self.public_score_plan
                .as_ref()
                .map(NativePublicEventScorePlanV1::policy),
        );
        Ok(self)
    }

    #[must_use]
    pub const fn requirements(&self) -> OutputRequirementsV1 {
        self.requirements
    }

    pub fn with_public_event_score_plan(
        mut self,
        plan: NativePublicEventScorePlanV1,
    ) -> Result<Self, String> {
        if plan.template_fingerprint != self.template.fingerprint() {
            return Err("public event score plan belongs to another template".to_owned());
        }
        plan.preparation
            .validate_source(self.template.market(), self.template.market_range())?;
        self.fingerprint = request_fingerprint(
            &self.template,
            &self.tape,
            self.requirements,
            Some(plan.policy()),
        );
        self.public_score_plan = Some(plan);
        Ok(self)
    }

    #[must_use]
    pub fn public_event_score_plan(&self) -> Option<&NativePublicEventScorePlanV1> {
        self.public_score_plan.as_ref()
    }

    #[must_use]
    pub const fn fingerprint(&self) -> [u8; 32] {
        self.fingerprint
    }

    #[must_use]
    pub fn fingerprint_hex(&self) -> String {
        hex_fingerprint(self.fingerprint)
    }

    pub fn new_runner(&self) -> Result<NativeChronologicalRunnerV2, String> {
        NativeChronologicalRunnerV2::new(Arc::clone(&self.template))
    }

    pub fn execute(&self) -> Result<NativeChronologicalResultV2, String> {
        self.new_runner()?.execute(self)
    }
}

fn request_fingerprint(
    template: &NativeChronologicalTemplateV2,
    tape: &ChronologicalCommandTapeV1,
    requirements: OutputRequirementsV1,
    public_score: Option<PublicEventScorePolicyV1>,
) -> [u8; 32] {
    let mut hash = FingerprintWriter::new();
    hash.bytes(NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2.as_bytes());
    hash.u16(NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2);
    hash.u16(NATIVE_EXECUTION_PROTOCOL_VERSION_V1);
    hash.bytes(&template.fingerprint());
    hash.bytes(&template.policy_fingerprint());
    hash.bytes(b"chronological-command-tape-v1");
    fingerprint_command_tape(&mut hash, tape.shape_tape());
    hash.usize(tape.expiry_ns().len());
    for expiry in tape.expiry_ns() {
        hash.bool(expiry.is_some());
        if let Some(expiry) = expiry {
            hash.i64(*expiry);
        }
    }
    hash.bytes(b"output-requirements-v1");
    hash.u16(NATIVE_EXECUTION_OUTPUT_VERSION_V1);
    hash.u8(match requirements.profile {
        StaticOutputProfile::Score => 0,
        StaticOutputProfile::Compact => 1,
        StaticOutputProfile::Audit => 2,
    });
    hash.bool(requirements.retain_paths);
    hash.bool(requirements.retain_detail);
    hash.bool(requirements.detail_row_limit.is_some());
    if let Some(limit) = requirements.detail_row_limit {
        hash.usize(limit);
    }
    if let Some(policy) = public_score {
        fingerprint_public_policy(&mut hash, policy);
    }
    if let Some(scopes) = tape.cancel_scopes() {
        hash.bytes(CANCEL_CREATOR_SCOPE_SCHEMA_V1.as_bytes());
        for values in [
            scopes.command_indices(),
            scopes.offsets(),
            scopes.creator_indices(),
        ] {
            hash.usize(values.len());
            for &value in values {
                hash.i64(value);
            }
        }
    }
    hash.finish()
}

fn fingerprint_public_policy(hash: &mut FingerprintWriter, policy: PublicEventScorePolicyV1) {
    hash.bytes(PUBLIC_EVENT_SCORE_SCHEMA_V1.as_bytes());
    hash.i64(policy.trading_days());
    hash.f64(policy.bar_annualization());
    hash.f64(policy.elapsed_days());
    hash.i64(policy.first_ns());
    hash.i64(policy.last_ns());
    hash.usize(policy.bars());
}

/// Metric identity is separate from the financial template and retention.
#[must_use]
pub fn public_event_score_fingerprint_hex_v1(
    template_fingerprint: [u8; 32],
    policy: PublicEventScorePolicyV1,
) -> String {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-public-event-score-plan-v1");
    hash.bytes(&template_fingerprint);
    fingerprint_public_policy(&mut hash, policy);
    super::hex_fingerprint(hash.finish())
}

/// Prepared once per immutable template/window and reused across candidates.
#[derive(Clone)]
pub struct NativePublicEventScorePlanV1 {
    template_fingerprint: [u8; 32],
    preparation: PublicEventScorePreparationV1,
}

impl NativePublicEventScorePlanV1 {
    pub fn new(
        template: &NativeChronologicalTemplateV2,
        trading_days: i64,
    ) -> Result<Self, String> {
        let (start, end) = template.market_range();
        Ok(Self {
            template_fingerprint: template.fingerprint(),
            preparation: PublicEventScorePreparationV1::new(
                Arc::clone(template.market()),
                start,
                end,
                trading_days,
            )?,
        })
    }

    #[must_use]
    pub const fn template_fingerprint(&self) -> [u8; 32] {
        self.template_fingerprint
    }
    #[must_use]
    pub fn policy(&self) -> PublicEventScorePolicyV1 {
        self.preparation.policy()
    }

    #[must_use]
    pub fn fingerprint_hex(&self) -> String {
        public_event_score_fingerprint_hex_v1(self.template_fingerprint, self.policy())
    }
}

/// One independent mutable account. Only immutable preparation is shared.
pub struct NativeChronologicalRunnerV2 {
    template: Arc<NativeChronologicalTemplateV2>,
    owner: FullSession,
    consumed: bool,
}

impl NativeChronologicalRunnerV2 {
    pub fn new(template: Arc<NativeChronologicalTemplateV2>) -> Result<Self, String> {
        let owner = template.fresh_session()?;
        Ok(Self {
            template,
            owner,
            consumed: false,
        })
    }

    /// Retain market preparation while clearing the authoritative account,
    /// orders, chronology, and execution cursor through the engine's reset.
    pub fn reset_account_and_orders(&mut self) {
        self.owner.reset();
        self.consumed = false;
    }

    pub fn execute(
        &mut self,
        request: &NativeChronologicalRequestV2,
    ) -> Result<NativeChronologicalResultV2, String> {
        if self.template.fingerprint() != request.template.fingerprint()
            || !Arc::ptr_eq(self.template.market(), request.template.market())
            || !Arc::ptr_eq(&self.owner.market, self.template.market())
            || self.owner.market_range() != self.template.market_range()
        {
            return Err("chronological runner/template or market source mismatch".to_owned());
        }
        if self.consumed || self.owner.next_bar() != 0 {
            return Err(
                "chronological runner requires a pristine owner; reset before replay".to_owned(),
            );
        }
        // A failed execution can have committed earlier bars. Never retry it
        // implicitly, even if an error left the visible cursor at zero.
        self.consumed = true;
        let (output, public_event_score) = if let Some(plan) = &request.public_score_plan {
            let (output, score) = self
                .owner
                .run_chronological_output_with_public_event_score_v1(
                    request.tape(),
                    request.requirements(),
                    &plan.preparation,
                )?;
            (output, Some(score))
        } else {
            (
                self.owner.run_chronological_output_with_requirements_v1(
                    request.tape(),
                    request.requirements(),
                )?,
                None,
            )
        };
        Ok(NativeChronologicalResultV2 {
            request_version: NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2,
            protocol_version: NATIVE_EXECUTION_PROTOCOL_VERSION_V1,
            request_fingerprint: request.fingerprint(),
            template_fingerprint: self.template.fingerprint(),
            policy_fingerprint: self.template.policy_fingerprint(),
            requirements: request.requirements(),
            output,
            public_event_score,
        })
    }
}

/// The entire authoritative output, including bounded chronology retention.
/// No legacy result-header certificate is synthesized for this Rust-only path.
#[derive(Clone, Debug, PartialEq)]
pub struct NativeChronologicalResultV2 {
    pub request_version: u16,
    pub protocol_version: u16,
    pub request_fingerprint: [u8; 32],
    pub template_fingerprint: [u8; 32],
    pub policy_fingerprint: [u8; 32],
    pub requirements: OutputRequirementsV1,
    pub output: NativeChronologicalOutputV1,
    pub public_event_score: Option<PublicEventScoreOutputV1>,
}

impl NativeChronologicalResultV2 {
    #[must_use]
    pub fn fingerprint_hex(&self) -> String {
        hex_fingerprint(self.request_fingerprint)
    }

    #[must_use]
    pub fn template_fingerprint_hex(&self) -> String {
        hex_fingerprint(self.template_fingerprint)
    }

    #[must_use]
    pub fn policy_fingerprint_hex(&self) -> String {
        hex_fingerprint(self.policy_fingerprint)
    }

    #[must_use]
    pub const fn score(&self) -> &NativeScoreOutputV1 {
        self.output.accounting.score()
    }
}

#[cfg(test)]
#[path = "chronological_request_tests.rs"]
mod tests;
