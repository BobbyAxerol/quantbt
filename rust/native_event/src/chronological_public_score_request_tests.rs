use super::*;
use quantbt_engine::{FullMarketData, ModeledPathV1};
use quantbt_execution::{AccountModelV1, InstrumentTableV1};

const HOUR: i64 = 3_600_000_000_000;

fn template(days: Option<i64>) -> NativeChronologicalTemplateCoreV2 {
    let data = Arc::new(
        FullMarketData::new(
            vec![HOUR, 2 * HOUR, 3 * HOUR],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![1.0; 3],
            vec![0.0; 3],
            vec![false; 3],
            1,
        )
        .unwrap(),
    );
    let inner = Arc::new(
        NativeChronologicalTemplateV2::new(
            data,
            InstrumentTableV1::sequential(vec![1.0], vec![2.0], vec![0.0004]).unwrap(),
            AccountModelV1::new(1000.0, 0.005, 0.0, false).unwrap(),
            ChronologicalOHLCV1::new(vec![0, HOUR, 2 * HOUR], ModeledPathV1::OHLC),
            vec![0.0],
        )
        .unwrap(),
    );
    let public_score_plan =
        days.map(|days| NativePublicEventScorePlanV1::new(&inner, days).unwrap());
    NativeChronologicalTemplateCoreV2 {
        inner,
        public_score_plan,
    }
}

#[test]
fn optional_days_reject_bool_float_nonpositive_and_overflow_before_preparation() {
    Python::initialize();
    Python::attach(|py| {
        assert_eq!(public_score_days(py, None).unwrap(), None);
        for expression in ["True", "False", "0", "-1", "1.5", "2**80"] {
            let source = std::ffi::CString::new(expression).unwrap();
            let value = py.eval(&source, None, None).unwrap().unbind();
            assert!(public_score_days(py, Some(value)).is_err(), "{expression}");
        }
        for (expression, expected) in [("None", None), ("252", Some(252)), ("365", Some(365))] {
            let source = std::ffi::CString::new(expression).unwrap();
            assert_eq!(
                public_score_days(py, Some(py.eval(&source, None, None).unwrap().unbind()))
                    .unwrap(),
                expected
            );
        }
    });
}

#[test]
fn metric_option_keeps_financial_identity_and_windows_prepare_local_calendar() {
    let disabled = template(None);
    let enabled = template(Some(252));
    let other = template(Some(365));
    assert_eq!(disabled.fingerprint(), enabled.fingerprint());
    assert_eq!(disabled.policy_fingerprint(), enabled.policy_fingerprint());
    assert!(disabled.public_score_fingerprint().is_none());
    assert_ne!(
        enabled.public_score_fingerprint(),
        other.public_score_fingerprint()
    );
    let local = enabled.window(1, 3).unwrap();
    let policy = local.public_score_plan.as_ref().unwrap().policy();
    assert_eq!(
        (policy.first_ns(), policy.last_ns(), policy.bars()),
        (2 * HOUR, 3 * HOUR, 2)
    );
    assert_eq!(policy.trading_days(), 252);
    assert_ne!(
        local.public_score_fingerprint(),
        enabled.public_score_fingerprint()
    );
    assert!(
        disabled
            .window(1, 3)
            .unwrap()
            .public_score_fingerprint()
            .is_none()
    );
}

#[test]
fn policy_getter_is_detached_and_does_not_change_native_template_or_request() {
    Python::initialize();
    Python::attach(|py| {
        let template = template(Some(365));
        let before = template.public_score_fingerprint();
        let first = template.public_score_policy(py).unwrap().unwrap();
        first.bind(py).set_item("trading_days", 1).unwrap();
        let second = template.public_score_policy(py).unwrap().unwrap();
        assert_eq!(second.bind(py).len(), 8);
        assert_eq!(
            second
                .bind(py)
                .get_item("trading_days")
                .unwrap()
                .unwrap()
                .extract::<i64>()
                .unwrap(),
            365
        );
        assert_eq!(template.public_score_fingerprint(), before);
        let tape = ChronologicalCommandTapeV1::new(vec![0; 4], Vec::new(), Vec::new()).unwrap();
        let request = NativeChronologicalRequestV2::new(
            Arc::clone(&template.inner),
            tape,
            OutputRequirementsV1::resolve(StaticOutputProfile::Score),
        )
        .unwrap()
        .with_public_event_score_plan(template.public_score_plan.unwrap())
        .unwrap();
        let core = NativeChronologicalRequestCoreV2 {
            inner: Arc::new(request),
        };
        assert_eq!(core.public_score_fingerprint(), before);
        assert_eq!(
            core.public_score_policy(py)
                .unwrap()
                .unwrap()
                .bind(py)
                .len(),
            8
        );
    });
}
