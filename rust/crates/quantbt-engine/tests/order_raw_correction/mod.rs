//! Baseline for raw financial facts bypassing an existing actual order owner.
use super::*;
#[test]
fn raw_correction_of_order_owned_fill_refuses_before_financial_mutation() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut replacement = fact(1000, 10, 1, 900);
        replacement.available_at = 20;
        replacement.revision = 1;
        let correction = FinancialOperationV1 {
            operation_id: 1001,
            source_event_id: 1000,
            causation_id: None,
            correlation_id: 10,
            economic_at: 20,
            available_at: 20,
            definition_revision: 1,
            revision: 1,
            kind: FinancialOperationKindV1::Correction {
                target: 1000,
                replacement: Box::new(replacement),
            },
            fees: vec![],
            reservation: None,
        };
        let mut request = request(100000, retention);
        request.operations.push(correction);
        let mut s = CarrySessionV1::new(
            request,
            CarryBundleV1 {
                version: 1,
                events: vec![
                    event(
                        1,
                        0,
                        OrderActionV1::Configure {
                            profile: profile(),
                            instruments: vec![binding()],
                            risk: None,
                        },
                    ),
                    event(
                        2,
                        1,
                        OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
                    ),
                    observation(
                        3,
                        report(100, 10, 12, false, 2),
                        Some(fact(1000, 10, 2, 1000)),
                        ReportAdmissionV1::Original,
                    ),
                    opportunity(4, 30, 1),
                ],
                maximum_events: 1000,
                max_events_per_timestamp: 200,
                max_microstep: 32,
            },
        )
        .unwrap();
        s.advance_through(19).unwrap();
        let before = s.account().state().clone();
        let old_orders = s
            .order_execution()
            .unwrap()
            .output(s.account(), retention, 19)
            .unwrap()
            .orders;
        assert_eq!(before.balances[&(A, BASE)].available, 200);
        assert_eq!(
            (
                old_orders[0].actual_fill_lots,
                old_orders[0].quantities.working
            ),
            (2, 1)
        );
        eprintln!(
            "RAW_ORDER_PREFIX {retention:?} cash/units {:?}; orders {:?}",
            before.balances, old_orders
        );
        let result = s.advance_through(20);
        let new_orders = s
            .order_execution()
            .unwrap()
            .output(s.account(), retention, 20)
            .unwrap()
            .orders;
        eprintln!(
            "RAW_ORDER_AFTER {retention:?} result {result:?}; cash/units {:?}; orders {:?}",
            s.account().state().balances,
            new_orders
        );
        assert_eq!(result, Err(FinancialErrorV1::UnsupportedCorrection));
        assert_eq!(s.account().state(), &before);
        assert_eq!(new_orders, old_orders);
    }
}
