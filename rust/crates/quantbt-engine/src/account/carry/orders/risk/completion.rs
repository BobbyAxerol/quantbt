use super::invalid;
use super::policy::strict_close;
use crate::account::{native_currency::*, risk::*};

pub(super) struct ReduceOnlyCompletion {
    pub bit: usize,
    pub position: PositionKeyV1,
}

pub(super) fn check_reduce_only_completions(
    report: &RiskReportV1,
    reductions: &[ReduceOnlyCompletion],
    unavailable_baseline: impl Fn(usize) -> bool,
) -> FinancialResult<()> {
    for mask in 1..report.completion_paths.len() {
        if unavailable_baseline(mask) {
            continue;
        }
        for reduction in reductions.iter().filter(|reduction| {
            mask & reduction.bit != 0 && !unavailable_baseline(mask ^ reduction.bit)
        }) {
            let before = completion(report, mask ^ reduction.bit)?;
            let after = match completion(report, mask) {
                // The side-aware ledger rejects overshoot instead of creating
                // a reversed provisional position for this bound to inspect.
                Err(FinancialErrorV1::InvalidInput("hedge fill crosses zero")) => {
                    return invalid(
                        "pending reduce-only completion requires path-dependent sizing",
                    );
                }
                other => other?,
            };
            let lots = |snapshot: &RiskSnapshotV1| -> FinancialResult<i64> {
                let unit = snapshot
                    .units
                    .iter()
                    .find(|unit| unit.account == reduction.position.0)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "missing reduce-only risk unit",
                    ))?;
                Ok(unit
                    .position_lots
                    .iter()
                    .find(|&&(instrument, _)| instrument == reduction.position.1)
                    .map_or(0, |&(_, lots)| lots))
            };
            if !strict_close(lots(before)?, i128::from(lots(after)?)) {
                return invalid("pending reduce-only completion requires path-dependent sizing");
            }
        }
    }
    Ok(())
}

pub(super) fn completion(report: &RiskReportV1, mask: usize) -> FinancialResult<&RiskSnapshotV1> {
    let path = report
        .completion_paths
        .get(mask)
        .ok_or(FinancialErrorV1::InvalidInput(
            "incomplete order risk envelope",
        ))?;
    if usize::from(path.completed_mask) != mask {
        return invalid("unexpected order risk envelope mask");
    }
    if let Some(error) = &path.rejection {
        return Err(error.clone());
    }
    path.snapshot.as_ref().ok_or(FinancialErrorV1::InvalidInput(
        "unavailable order risk completion",
    ))
}
