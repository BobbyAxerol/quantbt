use super::invalid;
use super::policy::strict_close;
use crate::account::{native_currency::*, risk::*};
use quantbt_domain::ids::{AccountId, InstrumentId};

pub(super) struct ReduceOnlyCompletion {
    pub bit: usize,
    pub account: AccountId,
    pub instrument: InstrumentId,
}

pub(super) fn check_reduce_only_completions(
    report: &RiskReportV1,
    reductions: &[ReduceOnlyCompletion],
) -> FinancialResult<()> {
    for mask in 1..report.completion_paths.len() {
        for reduction in reductions
            .iter()
            .filter(|reduction| mask & reduction.bit != 0)
        {
            let before = completion(report, mask ^ reduction.bit)?;
            let after = completion(report, mask)?;
            let lots = |snapshot: &RiskSnapshotV1| -> FinancialResult<i64> {
                let unit = snapshot
                    .units
                    .iter()
                    .find(|unit| unit.account == reduction.account)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "missing reduce-only risk unit",
                    ))?;
                Ok(unit
                    .position_lots
                    .iter()
                    .find(|&&(instrument, _)| instrument == reduction.instrument)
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
