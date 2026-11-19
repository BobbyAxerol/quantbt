//! Typed exact-expiry admission over the existing chronological account owner.
//! This Rust request boundary does not certify an FFI or public native route.

use std::sync::Arc;

use quantbt_domain::chronological_commands::ChronologicalCommandTapeV1;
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
        let fingerprint = request_fingerprint(&template, &tape, requirements);
        Ok(Self {
            template,
            tape,
            requirements,
            fingerprint,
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

    #[must_use]
    pub const fn requirements(&self) -> OutputRequirementsV1 {
        self.requirements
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
    hash.finish()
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
        let output = self.owner.run_chronological_output_with_requirements_v1(
            request.tape(),
            request.requirements(),
        )?;
        Ok(NativeChronologicalResultV2 {
            request_version: NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2,
            protocol_version: NATIVE_EXECUTION_PROTOCOL_VERSION_V1,
            request_fingerprint: request.fingerprint(),
            template_fingerprint: self.template.fingerprint(),
            policy_fingerprint: self.template.policy_fingerprint(),
            requirements: request.requirements(),
            output,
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
