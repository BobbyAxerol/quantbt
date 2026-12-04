//! Source witnesses only until the separately admitted Cargo/native lane.
use super::*;

fn enabled() -> CarrySessionV1 {
    let mut s = session(FinancialRetentionV1::Audit);
    s.fx_invalidation_enabled = true;
    s
}
fn invalid(id: u64, reason: FxInvalidationReasonV1) -> CarryEventV1 {
    let mut e = event(
        id,
        CarryActionV1::FxInvalidation {
            asset: BASE,
            reason,
        },
    );
    e.economic_at = id as i64;
    e.available_at = id as i64;
    e.received_at = id as i64 + 1;
    e
}
fn valid(id: u64, economic_at: i64) -> CarryEventV1 {
    let mut e = event(
        id,
        CarryActionV1::FxObservation {
            asset: BASE,
            value: 101.0,
            maximum_age_ns: 250,
        },
    );
    e.economic_at = economic_at;
    e.available_at = id as i64;
    e.received_at = id as i64 + 1;
    e
}

#[test]
fn invalidation_clears_derived_fx_not_raw_account_or_lifecycle() {
    for reason in [
        FxInvalidationReasonV1::Unavailable,
        FxInvalidationReasonV1::Stale,
        FxInvalidationReasonV1::SourceGap,
        FxInvalidationReasonV1::Conflict,
        FxInvalidationReasonV1::Revoked,
    ] {
        let mut s = enabled();
        let account = s.account.state().clone();
        let lifecycle = s.state.clone();
        let earlier = s.frame.clone();
        s.process(&invalid(20, reason)).unwrap();
        assert_eq!(s.frame.fx_to_reporting[1], None);
        assert_eq!(s.frame.fx_to_reporting[2], None);
        assert_eq!(s.account.state(), &account);
        assert_eq!(s.state, lifecycle);
        assert_eq!(s.account.posting_count(), 0);
        assert!(earlier.fx_to_reporting[1].is_some());
        assert_eq!(s.fx_validity[&BASE].invalid_reason, Some(reason));
        assert_eq!(s.finish_report().fx_validity.len(), 1);
    }
}

#[test]
fn older_quote_cannot_resurrect_with_only_new_publication() {
    let mut s = enabled();
    s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
        .unwrap();
    let frame = s.frame.clone();
    let report = s.report.clone();
    for at in [0, 19, 20] {
        assert!(s.process(&valid(21, at)).is_err());
        assert_eq!(s.frame, frame);
        assert_eq!(s.report, report);
    }
    s.process(&valid(22, 21)).unwrap();
    assert_eq!(s.frame.fx_to_reporting[1].unwrap().value, 101.0);
    assert_eq!(s.frame.fx_to_reporting[2].unwrap().value, 126.25);
    assert_eq!(s.fx_validity[&BASE].invalid_reason, None);
}

#[test]
fn invalidation_retry_and_identity_conflict_are_not_resurrection() {
    let mut s = enabled();
    let e = invalid(20, FxInvalidationReasonV1::SourceGap);
    s.economic.insert(e.event_id, e.clone());
    s.process(&e).unwrap();
    let report = s.report.clone();
    s.process(&e).unwrap();
    assert_eq!(s.report, report);
    let mut conflict = e.clone();
    conflict.action = CarryActionV1::FxInvalidation {
        asset: BASE,
        reason: FxInvalidationReasonV1::Conflict,
    };
    assert!(s.process(&conflict).is_err());
    assert_eq!(s.report, report);
}

#[test]
fn invalid_source_revision_and_currency_leave_observation_atomic() {
    let mut s = enabled();
    s.process(&invalid(20, FxInvalidationReasonV1::Stale))
        .unwrap();
    let mut variants = vec![];
    let mut e = valid(21, 21);
    e.source_id = 2;
    variants.push(e);
    let mut e = valid(21, 21);
    e.source_sequence = 19;
    variants.push(e);
    let mut e = valid(21, 21);
    e.revision = 0;
    variants.push(e);
    let mut e = valid(21, 21);
    e.received_at = 0;
    variants.push(e);
    let mut e = valid(21, 21);
    e.fees.push(FinancialFeeV1 {
        currency: CASH,
        count: 1,
        source_id: 1,
    });
    variants.push(e);
    for asset in [CASH, CurrencyId(99)] {
        let mut e = invalid(21, FxInvalidationReasonV1::Revoked);
        e.action = CarryActionV1::FxInvalidation {
            asset,
            reason: FxInvalidationReasonV1::Revoked,
        };
        variants.push(e);
    }
    let frame = s.frame.clone();
    let validity = s.fx_validity.clone();
    let report = s.report.clone();
    for e in variants {
        assert!(s.process(&e).is_err());
        assert_eq!(s.frame, frame);
        assert_eq!(s.fx_validity, validity);
        assert_eq!(s.report, report);
        assert_eq!(s.account.posting_count(), 0);
    }
}

#[test]
fn derived_share_failure_rolls_back_fx_tombstone_and_trace() {
    let mut s = enabled();
    s.state
        .share_ratios
        .insert(BASE, (SHARE, "1".parse().unwrap(), 0, 0));
    let frame = s.frame.clone();
    let report = s.report.clone();
    assert!(
        s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
            .is_err()
    );
    assert_eq!(s.frame, frame);
    assert!(s.fx_validity.is_empty());
    assert_eq!(s.report, report);
}

#[test]
fn checkpoint_owns_validity_and_restoration_without_changing_parent() {
    let mut s = enabled();
    s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
        .unwrap();
    let mut fork = s.checkpoint().unwrap();
    fork.process(&valid(22, 21)).unwrap();
    assert!(s.frame.fx_to_reporting[1].is_none());
    assert!(s.fx_validity[&BASE].invalid_reason.is_some());
    assert!(fork.fx_validity[&BASE].invalid_reason.is_none());
    assert_eq!(fork.account.state(), s.account.state());
}

#[test]
fn all_retentions_preserve_validity_and_no_ledger_side_effects() {
    for retention in RETENTIONS {
        let mut s = session(retention);
        s.fx_invalidation_enabled = true;
        s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
            .unwrap();
        assert_eq!(s.finish_report().fx_validity.len(), 1);
        assert_eq!(
            s.report.trace.is_empty(),
            retention == FinancialRetentionV1::Score
        );
        assert_eq!(s.account.operation_count(), 0);
    }
}

#[test]
fn invalidation_reason_registry_rejects_unknown_codes() {
    for code in [i64::MIN, -1, 0, 6, 256, i64::MAX] {
        assert!(FxInvalidationReasonV1::try_from(code).is_err());
    }
    for code in 1..=5 {
        assert!(FxInvalidationReasonV1::try_from(code).is_ok());
    }
}

#[test]
fn available_frontier_does_not_rewrite_earlier_valuation() {
    let mut s = enabled();
    let mut e = invalid(20, FxInvalidationReasonV1::Revoked);
    e.available_at = 40;
    e.received_at = 45;
    s.clock
        .admit_batch(&[ClockEventV1 {
            id: EventIdV1(e.event_id),
            source: SourceIdV1(e.source_id),
            source_sequence: e.source_sequence,
            actor: ActorV1::Exchange,
            times: EventTimesV1 {
                economic: TimestampNs(20),
                available: TimestampNs(40),
                received: TimestampNs(45),
            },
            at: ClockInstantV1 {
                ts: TimestampNs(40),
                microstep: 0,
            },
            phase: ClockPhaseV1::Observation,
            causes: vec![],
        }])
        .unwrap();
    s.economic.insert(e.event_id, e);
    s.advance_through(39).unwrap();
    let earlier = s.frame.clone();
    assert!(earlier.fx_to_reporting[1].is_some());
    s.advance_through(40).unwrap();
    assert!(s.frame.fx_to_reporting[1].is_none());
    assert!(earlier.fx_to_reporting[1].is_some());
    assert_eq!(s.fx_validity[&BASE].received_at, 45);
}

#[test]
fn age_equality_remains_valid_and_revoke_is_immediate() {
    let mut s = enabled();
    s.process(&valid(20, 20)).unwrap();
    s.frame.as_of = 270;
    assert!(s.account.full_valuation(&s.frame).unwrap().nav.is_some());
    s.frame.as_of = 271;
    assert!(
        s.account
            .full_valuation(&s.frame)
            .unwrap()
            .issues
            .contains(&FinancialValuationIssueV1::StaleFx(BASE))
    );
    s.frame.as_of = 21;
    let e = invalid(21, FxInvalidationReasonV1::Revoked);
    s.process(&e).unwrap();
    assert!(s.frame.fx_to_reporting[1].is_none());
    assert!(
        s.account
            .full_valuation(&s.frame)
            .unwrap()
            .issues
            .contains(&FinancialValuationIssueV1::MissingFx(BASE))
    );
}

#[test]
fn invalidation_cannot_reuse_cached_valid_nav() {
    let mut s = enabled();
    let mut cache = FinancialValuationCacheV1::default();
    assert!(s.account.value(&s.frame, &mut cache).unwrap().nav.is_some());
    s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
        .unwrap();
    assert_eq!(s.account.value(&s.frame, &mut cache).unwrap().nav, None);
}

#[test]
fn cash_only_zero_buckets_differ_from_offsetting_debt() {
    for debt in [false, true] {
        let mut s = enabled();
        let mut opening = s.account.state().clone();
        opening.positions.clear();
        opening.balances.insert(
            (A, BASE),
            NativeBalanceV1 {
                available: if debt { 10 } else { 0 },
                principal: if debt { 10 } else { 0 },
                ..Default::default()
            },
        );
        opening
            .balances
            .insert((A, SHARE), NativeBalanceV1::default());
        s.account =
            FinancialAccountV1::new(s.account.plan.clone(), opening, FinancialRetentionV1::Audit)
                .unwrap();
        s.process(&invalid(20, FxInvalidationReasonV1::Unavailable))
            .unwrap();
        assert_eq!(
            s.account.full_valuation(&s.frame).unwrap().nav.is_none(),
            debt
        );
    }
}

#[test]
fn direct_share_revocation_survives_underlying_and_periodic_refresh() {
    let mut s = enabled();
    let mut revoke = invalid(20, FxInvalidationReasonV1::Revoked);
    revoke.action = CarryActionV1::FxInvalidation {
        asset: SHARE,
        reason: FxInvalidationReasonV1::Revoked,
    };
    s.process(&revoke).unwrap();
    assert!(s.frame.fx_to_reporting[2].is_none());
    s.refresh_share_values().unwrap();
    assert!(s.frame.fx_to_reporting[2].is_none());
    s.process(&valid(22, 21)).unwrap();
    assert!(s.frame.fx_to_reporting[1].is_some());
    assert!(s.frame.fx_to_reporting[2].is_none());
    assert_eq!(
        s.fx_validity[&SHARE].invalid_reason,
        Some(FxInvalidationReasonV1::Revoked)
    );
}

#[test]
fn delayed_positive_or_missing_feedback_cannot_replace_a_newer_vintage() {
    use super::super::super::fx::retain_received_fx;
    let mut versions = BTreeMap::new();
    let mut revoke = vec![(1, None)];
    retain_received_fx(&mut revoke, &mut versions, 2);
    assert_eq!(revoke, vec![(1, None)]);
    let mut delayed = vec![(1, Some(price(110.0)))];
    retain_received_fx(&mut delayed, &mut versions, 1);
    assert!(delayed.is_empty());
    let mut fresh = vec![(1, Some(price(120.0)))];
    retain_received_fx(&mut fresh, &mut versions, 3);
    assert_eq!(fresh.len(), 1);
    retain_received_fx(&mut revoke, &mut versions, 2);
    assert!(revoke.is_empty());
    assert_eq!(versions[&1], 3);
}

#[test]
fn missing_risk_numeraire_invalidates_all_cross_rates_in_full_packets() {
    use super::super::super::fx::apply_authoritative_fx;
    let mut s = enabled();
    let mut risk = s.frame.clone();
    risk.reporting_currency = BASE;
    let marks = risk.instrument_marks.clone();
    s.process(&invalid(20, FxInvalidationReasonV1::Revoked))
        .unwrap();
    apply_authoritative_fx(&s.frame, &mut risk, 30).unwrap();
    assert_eq!(risk.fx_to_reporting[0], None);
    assert_eq!(risk.fx_to_reporting[1].unwrap().value, 1.0);
    assert_eq!(risk.fx_to_reporting[2], None);
    assert_eq!(risk.instrument_marks, marks);
    s.process(&valid(22, 21)).unwrap();
    apply_authoritative_fx(&s.frame, &mut risk, 31).unwrap();
    assert_eq!(risk.fx_to_reporting[0].unwrap().value, 1.0 / 101.0);
    assert_eq!(risk.fx_to_reporting[2].unwrap().value, 1.25);
}

#[test]
fn unchanged_observation_still_emits_direct_and_derived_fx_authority() {
    use super::super::super::fx::append_fx_authority_rows;
    let s = enabled();
    let mut delta =
        crate::orders::packages_v1::PackageFrameDeltaV1::between(&s.frame, &s.frame).unwrap();
    assert!(delta.fx.is_empty());
    append_fx_authority_rows(&s.state, BASE, &s.frame, &mut delta);
    assert_eq!(
        delta.fx,
        vec![
            (1, s.frame.fx_to_reporting[1]),
            (2, s.frame.fx_to_reporting[2])
        ]
    );
    append_fx_authority_rows(&s.state, BASE, &s.frame, &mut delta);
    assert_eq!(delta.fx.len(), 2);
}
