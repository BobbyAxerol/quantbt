#[path = "q121_order_session/mod.rs"]
mod fixtures;
use fixtures::*;
use quantbt_engine::{
    account::native_currency::FinancialRetentionV1,
    orders::{
        budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1},
        execution_v1::{effective_rules::*, *},
    },
};

#[test]
fn actual_order_fee_volume_and_received_projection_survive_native_checkpoint_exactly() {
    let fee = |rate: &str| {
        vec![OrderFeeRuleV1 {
            currency: 0,
            basis: OrderFeeBasisV1::QuoteNotional,
            rate: rate.parse().unwrap(),
            minimum_count: 0,
        }]
    };
    let rules = OrderActionV1::ConfigureFees {
        scope: FeeVolumeScopeV1 {
            account: A,
            currency: QUOTE,
        },
        opening_volume_count: 0,
        schedules: vec![EffectiveFeeScheduleV1 {
            stamp: EffectiveRuleStampV1 {
                revision: 1,
                effective_at: 0,
                available_at: 0,
            },
            tiers: vec![
                VolumeFeeTierV1 {
                    minimum_committed_count: 0,
                    maker_override: Some(fee("0.01")),
                    taker_override: Some(fee("0.01")),
                },
                VolumeFeeTierV1 {
                    minimum_committed_count: 2000,
                    maker_override: Some(fee("0.005")),
                    taker_override: Some(fee("0.005")),
                },
            ],
        }],
    };
    let mut original = session(
        vec![
            event(2, 0, rules),
            event(
                3,
                1,
                OrderActionV1::Submit(place(10, 3, OrderTimeInForceV1::Gtc)),
            ),
            opportunity(4, 10, 2),
            opportunity(5, 20, 1),
        ],
        FinancialRetentionV1::Audit,
    );
    original.advance_through(12).unwrap();
    assert_eq!(
        original
            .finish_report_checked()
            .unwrap()
            .order_execution
            .unwrap()
            .fee_volumes,
        vec![(A, QUOTE, 2000)]
    );
    let mut restored = original.checkpoint().unwrap();
    original.advance_through(30).unwrap();
    restored.advance_through(30).unwrap();
    assert_eq!(original.account().state(), restored.account().state());
    let a = original
        .finish_report_checked()
        .unwrap()
        .order_execution
        .unwrap();
    let b = restored
        .finish_report_checked()
        .unwrap()
        .order_execution
        .unwrap();
    assert_eq!(a, b);
    assert_eq!(a.fee_volumes, vec![(A, QUOTE, 3000)]);
    assert_eq!(
        original.account().state().balances[&(A, QUOTE)].available,
        96975
    );
    assert_eq!(
        original.account().state().balances[&(A, BASE)].available,
        300
    );
}
