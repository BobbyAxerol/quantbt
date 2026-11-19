use super::*;
use quantbt_engine::{MetricContractV2, ZeroBaseReturnPolicyV1};

fn old_default_hash(contract: MetricContractV2) -> [u8; 32] {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"metric-contract-v2");
    hash.u8(contract.return_frequency as u8);
    hash.f64(contract.annualization_factor);
    hash.f64(contract.risk_free_rate);
    hash.u8(contract.variance_ddof);
    hash.u8(contract.zero_variance_policy as u8);
    hash.u8(contract.short_run_policy as u8);
    hash.u8(contract.trade_count_definition as u8);
    hash.finish()
}

#[test]
fn default_metric_fingerprint_keeps_exact_old_encoding() {
    let policy = MetricContractV2::default();
    let mut hash = FingerprintWriter::new();
    fingerprint_metric_contract_v2(&mut hash, policy);
    assert_eq!(hash.finish(), old_default_hash(policy));
}

#[test]
fn selected_zero_base_policy_has_a_distinct_explicit_identity() {
    let policy = MetricContractV2::default();
    let mut hash = FingerprintWriter::new();
    fingerprint_metric_contract_v2(
        &mut hash,
        policy.with_zero_base_return_policy(ZeroBaseReturnPolicyV1::LegacyZero),
    );
    assert_ne!(hash.finish(), old_default_hash(policy));
}
