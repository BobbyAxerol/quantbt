//! Optional observer configuration on the existing immutable request and owner.

use super::{
    FingerprintWriter, NativeExecutionRequestV1, NativeExecutionRunnerV1, WorkloadPayloadV1,
};
use quantbt_engine::session::order_ambiguity::{
    ORDER_AMBIGUITY_RECORD_LIMIT_V1, OrderAmbiguitySnapshotV1,
};

pub(super) fn validate_workload_capture(
    workload: &WorkloadPayloadV1,
    limit: Option<usize>,
) -> Result<(), String> {
    if let Some(limit) = limit {
        if !(1..=ORDER_AMBIGUITY_RECORD_LIMIT_V1).contains(&limit) {
            return Err("native order ambiguity capture limit must be in 1..=65536".to_owned());
        }
        if !matches!(workload, WorkloadPayloadV1::CommandTape(_)) {
            return Err(
                "native order ambiguity capture is not bridged for this workload kind".to_owned(),
            );
        }
    }
    Ok(())
}

pub(super) fn fingerprint(base: [u8; 32], limit: Option<usize>) -> [u8; 32] {
    let Some(limit) = limit else {
        return base;
    };
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-execution-order-ambiguity-capture-v1");
    hash.bytes(&base);
    hash.usize(limit);
    hash.finish()
}

impl NativeExecutionRequestV1 {
    pub(super) fn require_retained_capture_owner(&self) -> Result<(), String> {
        if self.order_ambiguity_capture_limit.is_some() {
            return Err(
                "native order ambiguity capture requires a retained execution runner".to_owned(),
            );
        }
        Ok(())
    }

    /// Consume a request to produce a separately owned immutable opt-in request.
    pub fn with_order_ambiguity_capture(mut self, limit: usize) -> Result<Self, String> {
        validate_workload_capture(&self.workload, Some(limit))?;
        self.order_ambiguity_capture_limit = Some(limit);
        self.fingerprint = fingerprint(
            super::fingerprint_request(
                &self.template,
                self.output,
                self.audit_detail_row_limit,
                &self.workload,
            ),
            Some(limit),
        );
        Ok(self)
    }

    #[must_use]
    pub const fn order_ambiguity_capture_limit(&self) -> Option<usize> {
        self.order_ambiguity_capture_limit
    }
}

impl NativeExecutionRunnerV1 {
    /// A boundary preflight attempt invalidates only the old observer sidecar.
    pub fn invalidate_order_ambiguity_snapshot(&mut self) {
        self.order_ambiguity_snapshot_available = false;
    }

    /// A detached committed snapshot from this runner's last successful run.
    pub fn order_ambiguity_snapshot(&self) -> Result<Option<OrderAmbiguitySnapshotV1>, String> {
        if !self.order_ambiguity_snapshot_available {
            return Err(
                "native order ambiguity snapshot requires a successful committed execution"
                    .to_owned(),
            );
        }
        self.session.order_ambiguity_snapshot()
    }
}

#[cfg(test)]
#[path = "order_ambiguity_tests.rs"]
mod tests;
