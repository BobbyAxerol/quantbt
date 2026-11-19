//! Detached scalar export; it never reduces metrics or mutates the account.

use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_engine::public_event_score::{
    PUBLIC_EVENT_SCORE_SCHEMA_V1, PublicEventScoreOutputV1, PublicEventScorePolicyV1,
};
use quantbt_execution::chronological_request::public_event_score_fingerprint_hex_v1;

pub(crate) fn encode_policy<'py>(
    py: Python<'py>,
    policy: PublicEventScorePolicyV1,
    fingerprint: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let value = PyDict::new(py);
    value.set_item("schema", PUBLIC_EVENT_SCORE_SCHEMA_V1)?;
    value.set_item("policy_fingerprint", fingerprint)?;
    value.set_item("trading_days", policy.trading_days())?;
    value.set_item("bar_annualization", policy.bar_annualization())?;
    value.set_item("elapsed_days", policy.elapsed_days())?;
    value.set_item("first_ns", policy.first_ns())?;
    value.set_item("last_ns", policy.last_ns())?;
    value.set_item("bars", policy.bars())?;
    Ok(value)
}

pub(crate) fn encode_output(
    py: Python<'_>,
    template_fingerprint: [u8; 32],
    output: PublicEventScoreOutputV1,
) -> PyResult<Bound<'_, PyDict>> {
    let fingerprint = public_event_score_fingerprint_hex_v1(template_fingerprint, output.policy);
    let value = encode_policy(py, output.policy, &fingerprint)?;
    let score = output.metrics;
    macro_rules! scores {
        ($($field:ident),+ $(,)?) => { $(value.set_item(concat!("score_", stringify!($field)), score.$field)?;)+ };
    }
    scores!(
        initial_capital,
        final_equity,
        total_return_pct,
        cagr_pct,
        sharpe,
        sortino,
        calmar,
        omega,
        max_drawdown_pct,
        avg_drawdown_pct,
        max_dd_duration_days,
        avg_dd_duration_days,
        profit_factor,
        long_hitrate_pct,
        short_hitrate_pct,
        avg_win_pct,
        avg_loss_pct,
        expectancy_pct,
        num_trades,
        max_initial_margin,
        max_maintenance_margin
    );
    let work = output.work;
    macro_rules! work_fields {
        ($($field:ident),+ $(,)?) => { $(value.set_item(concat!("reducer_", stringify!($field)), work.$field)?;)+ };
    }
    work_fields!(
        entered_marks,
        completed_marks,
        bar_samples,
        daily_samples,
        finalization_attempts,
        finalized,
        selected_population,
        selected_samples,
        invalid_reason
    );
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn output() -> PublicEventScoreOutputV1 {
        let policy =
            PublicEventScorePolicyV1::from_timestamps(&[0, 3_600_000_000_000], 252).unwrap();
        let mut reducer = policy.fresh_reducer(100.0, 1).unwrap();
        reducer.observe(0, 100.0, &[0.0], 0.0, 0.0).unwrap();
        reducer
            .observe(3_600_000_000_000, 110.0, &[1.0], 5.0, 1.0)
            .unwrap();
        policy.finish(&mut reducer).unwrap()
    }

    #[test]
    fn policy_is_complete_separate_and_uses_actual_template_identity() {
        Python::initialize();
        Python::attach(|py| {
            let a = output();
            let first = encode_output(py, [1; 32], a).unwrap();
            let second = encode_output(py, [2; 32], a).unwrap();
            assert_eq!(first.len(), 38);
            assert_ne!(
                first
                    .get_item("policy_fingerprint")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                second
                    .get_item("policy_fingerprint")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap()
            );
            assert_eq!(
                first
                    .get_item("trading_days")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                252
            );
            assert_eq!(
                first
                    .get_item("score_final_equity")
                    .unwrap()
                    .unwrap()
                    .extract::<f64>()
                    .unwrap(),
                110.0
            );
            assert_eq!(
                first
                    .get_item("reducer_completed_marks")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                2
            );
            assert!(
                first
                    .get_item("reducer_invalid_reason")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            assert_eq!(
                first
                    .get_item("score_omega")
                    .unwrap()
                    .unwrap()
                    .extract::<f64>()
                    .unwrap(),
                f64::INFINITY
            );
        });
    }

    #[test]
    fn cold_dictionary_mutation_cannot_rewrite_the_saved_scalar_result() {
        Python::initialize();
        Python::attach(|py| {
            let saved = output();
            let first = encode_output(py, [1; 32], saved).unwrap();
            first.set_item("score_final_equity", -1.0).unwrap();
            first.del_item("reducer_completed_marks").unwrap();
            let second = encode_output(py, [1; 32], saved).unwrap();
            assert_eq!(saved.metrics.final_equity, 110.0);
            assert_eq!(
                second
                    .get_item("score_final_equity")
                    .unwrap()
                    .unwrap()
                    .extract::<f64>()
                    .unwrap(),
                110.0
            );
            assert_eq!(
                second
                    .get_item("reducer_completed_marks")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                2
            );
        });
    }
}
