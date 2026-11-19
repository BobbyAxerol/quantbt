//! Versioned entry-capacity policy; no independent financial owner.

use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum IntrabarEntryMarginPolicyV1 {
    LegacyPreFeeV1,
    PostEntryFeeV1,
}

impl TryFrom<u8> for IntrabarEntryMarginPolicyV1 {
    type Error = String;
    fn try_from(code: u8) -> Result<Self, String> {
        match code {
            1 => Ok(Self::LegacyPreFeeV1),
            2 => Ok(Self::PostEntryFeeV1),
            _ => Err(
                "intrabar entry margin policy must be 1 (legacy) or 2 (post entry fee v1)"
                    .to_owned(),
            ),
        }
    }
}

impl IntrabarEntryMarginPolicyV1 {
    pub const fn name(self) -> &'static str {
        match self {
            Self::LegacyPreFeeV1 => "legacy_pre_fee_v1",
            Self::PostEntryFeeV1 => "post_entry_fee_v1",
        }
    }
}

impl IntrabarRequestV1 {
    pub fn with_entry_margin_policy(
        mut self,
        policy: IntrabarEntryMarginPolicyV1,
    ) -> Result<Self, String> {
        if self.multi_tp.is_some() && policy != IntrabarEntryMarginPolicyV1::PostEntryFeeV1 {
            return Err("multi-TP requires post_entry_fee_v1 admission".to_owned());
        }
        if self.risk_order_policy == IntrabarRiskOrderPolicyV1::ChronologicalPathV1
            && policy != IntrabarEntryMarginPolicyV1::PostEntryFeeV1
        {
            return Err("chronological_path_v1 requires post_entry_fee_v1 admission".to_owned());
        }
        self.entry_margin_policy = policy;
        self.refresh_policy_fingerprint();
        Ok(self)
    }

    pub const fn entry_margin_policy(&self) -> IntrabarEntryMarginPolicyV1 {
        self.entry_margin_policy
    }

    pub(super) fn refresh_policy_fingerprint(&mut self) {
        let mut base = intrabar_fingerprint(
            &self.market,
            &self.intent,
            self.account,
            self.contract,
            self.session.as_ref(),
            self.output,
            self.audit_detail_limit,
        );
        if self.entry_margin_policy == IntrabarEntryMarginPolicyV1::PostEntryFeeV1 {
            let mut state = [0_u64; 4];
            for (index, word) in state.iter_mut().enumerate() {
                let mut bytes = [0_u8; 8];
                bytes.copy_from_slice(&base[index * 8..index * 8 + 8]);
                *word = u64::from_le_bytes(bytes);
            }
            fingerprint_push(&mut state, b"quantbt-intrabar-post-entry-fee-v1");
            for (index, word) in state.iter().enumerate() {
                base[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
            }
        }
        self.fingerprint = self
            .multi_tp
            .as_ref()
            .map_or(base, |plan| plan.mix_fingerprint(base));
        if self.risk_order_policy == IntrabarRiskOrderPolicyV1::ChronologicalPathV1 {
            let mut state = [0_u64; 4];
            for (index, word) in state.iter_mut().enumerate() {
                let mut bytes = [0_u8; 8];
                bytes.copy_from_slice(&self.fingerprint[index * 8..index * 8 + 8]);
                *word = u64::from_le_bytes(bytes);
            }
            fingerprint_push(&mut state, b"quantbt-intrabar-risk-order-v1");
            fingerprint_push(&mut state, &[self.risk_order_policy as u8]);
            for (index, word) in state.iter().enumerate() {
                self.fingerprint[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use quantbt_domain::contingent_contract::{LevelSpecV1, QuantitySpecV1};
    use quantbt_domain::quantity_contract::RoundingMode;

    fn request(side: i8, qty: f64, fee: f64) -> IntrabarRequestV1 {
        IntrabarRequestV1::new(
            Arc::new(
                FullMarketData::new(
                    vec![0, 1, 2],
                    vec![100.0; 3],
                    vec![100.0; 3],
                    vec![100.0; 3],
                    vec![100.0; 3],
                    vec![1_000.0; 3],
                    vec![0.0; 3],
                    vec![false; 3],
                    1,
                )
                .unwrap(),
            ),
            IntrabarIntentV1::new(
                vec![side, 0, 0],
                vec![qty; 3],
                vec![if side > 0 { 90.0 } else { 110.0 }; 3],
                vec![f64::NAN; 3],
                vec![f64::NAN; 3],
                vec![false; 3],
                vec![false; 3],
                INTRABAR_LEVEL_ABSOLUTE_PRICE,
            )
            .unwrap(),
            IntrabarAccountConfigV1::new(
                1_000.0,
                1.0,
                0.005,
                0.0,
                1.0,
                fee,
                0.0,
                INTRABAR_SIZING_UNITS,
                0.0,
                1.0,
                0.0,
                1.0,
                0.0,
                0.0,
                1.0,
            )
            .unwrap(),
            IntrabarContractConfigV1::new(
                INTRABAR_BAR_TIMESTAMP_CLOSE,
                INTRABAR_SAME_BAR_OHLC_PATH,
                INTRABAR_TP_LIMIT_CONSERVATIVE,
                false,
            )
            .unwrap(),
            None,
            IntrabarOutputProfileV1::Audit,
            100,
        )
        .unwrap()
    }

    #[test]
    fn fee_inclusive_capacity_rejects_without_mutation_and_preserves_legacy() {
        for side in [-1, 1] {
            for (qty, fee, reject) in [
                (10.0, 0.0004, true),
                (9.0, 0.0004, false),
                (10.0, 0.0, false),
            ] {
                let raw = request(side, qty, fee);
                let legacy = raw.execute();
                let new = raw
                    .clone()
                    .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
                    .unwrap();
                let result = new.execute_checked().unwrap();
                assert_ne!(raw.fingerprint, new.fingerprint);
                assert_eq!(legacy.entry_margin_policy_id, "legacy_pre_fee_v1");
                assert_eq!(result.entry_margin_policy_id, "post_entry_fee_v1");
                if reject {
                    assert_eq!(result.rejected_count, 1);
                    assert_eq!(result.fill_count, 0);
                    assert_eq!(result.final_equity, 1_000.0);
                    assert_eq!(result.final_position, 0.0);
                    assert_eq!(result.total_fee, 0.0);
                    assert_eq!(legacy.final_position, f64::from(side) * qty);
                } else {
                    assert_eq!(result.final_equity, legacy.final_equity);
                    assert_eq!(result.final_position, legacy.final_position);
                    assert_eq!(result.total_fee, legacy.total_fee);
                }
            }
        }
    }

    #[test]
    fn policy_builders_have_canonical_identity_and_multi_tp_cannot_weaken_admission() {
        let raw = request(1, 9.0, 0.0004);
        let plan = IntrabarMultiTpPlanV1::new(vec![
            vec![MultiTpTargetV1 {
                level: LevelSpecV1::AbsoluteTicks(110),
                quantity: QuantitySpecV1::Share {
                    numerator: 1,
                    denominator: 2
                },
                rounding: RoundingMode::Exact,
            }];
            3
        ])
        .unwrap();
        let first = raw.clone().with_multi_tp(plan.clone()).unwrap();
        let second = raw
            .clone()
            .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
            .unwrap()
            .with_multi_tp(plan)
            .unwrap();
        assert_eq!(first.fingerprint, second.fingerprint);
        assert!(
            first
                .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::LegacyPreFeeV1)
                .is_err()
        );
        let restored = raw
            .clone()
            .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
            .unwrap()
            .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::LegacyPreFeeV1)
            .unwrap();
        assert_eq!(restored.fingerprint, raw.fingerprint);
        assert_eq!(
            restored.execute().terminal_fingerprint,
            raw.execute().terminal_fingerprint
        );
        for code in [0, 3, 255] {
            assert!(IntrabarEntryMarginPolicyV1::try_from(code).is_err());
        }
    }

    #[test]
    fn reversal_uses_actual_post_exit_funds_and_retention_never_changes_capacity() {
        for output in [
            IntrabarOutputProfileV1::Score,
            IntrabarOutputProfileV1::Compact,
            IntrabarOutputProfileV1::Audit,
        ] {
            let mut raw = request(1, 9.0, 0.0004);
            raw.intent.entry_side[1] = -1;
            raw.intent.entry_size[1] = 10.0;
            raw.intent.stop_value[1] = 110.0;
            raw.output = output;
            let request = raw
                .with_entry_margin_policy(IntrabarEntryMarginPolicyV1::PostEntryFeeV1)
                .unwrap();
            let result = request.execute_checked().unwrap();
            assert_eq!(result.fill_count, 2);
            assert_eq!(result.rejected_count, 1);
            assert_eq!(result.final_position, 0.0);
            assert!((result.final_equity - 999.28).abs() < 1e-10);
            assert!((result.total_fee - 0.72).abs() < 1e-10);
            let again = request.execute_checked().unwrap();
            assert_eq!(result.terminal_fingerprint, again.terminal_fingerprint);
        }
    }
}
