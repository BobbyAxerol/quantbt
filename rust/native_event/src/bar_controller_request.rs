//! Versioned research OHLC events lower into the existing order owner only.
use crate::financial_request::{instrument, physical, unsigned};
use pyo3::{PyResult, exceptions::PyValueError};
use quantbt_engine::orders::{
    bar_controller_v1::{
        BAR_AUDIT_MAXIMUM_V2, BarControllerAuditBudgetV2, BarControllerConfigV1, BarOpenV1,
        BarRangeV1,
    },
    execution_v1::OrderActionV1,
};

pub(crate) fn lower(kind: &str, values: &[i64]) -> PyResult<OrderActionV1> {
    let error = || PyValueError::new_err("unsupported OHLC controller kind/payload");
    Ok(match (kind, values) {
        ("ta_bar_configure_v1", [id, account, symbol, product, budget, base]) => {
            OrderActionV1::ConfigureBarController(BarControllerConfigV1 {
                policy_id: unsigned(*id)?,
                account: physical(*account)?,
                symbol: u32::try_from(*symbol).map_err(|_| error())?,
                instrument: instrument(*product)?,
                budget_count: *budget,
                command_id_base: unsigned(*base)?,
            })
        }
        ("ta_bar_configure_v2", [id, account, symbol, product, budget, base, rows]) => {
            let maximum_rows = usize::try_from(*rows)
                .ok()
                .filter(|count| (1..=BAR_AUDIT_MAXIMUM_V2).contains(count))
                .ok_or_else(error)?;
            OrderActionV1::ConfigureBarControllerV2 {
                config: BarControllerConfigV1 {
                    policy_id: unsigned(*id)?,
                    account: physical(*account)?,
                    symbol: u32::try_from(*symbol).map_err(|_| error())?,
                    instrument: instrument(*product)?,
                    budget_count: *budget,
                    command_id_base: unsigned(*base)?,
                },
                audit_budget: BarControllerAuditBudgetV2 { maximum_rows },
            }
        }
        ("ta_bar_open_v1", [id, bar, price, side, numerator, denominator, capacity]) => {
            OrderActionV1::BarControllerOpen(BarOpenV1 {
                policy_id: unsigned(*id)?,
                bar_id: unsigned(*bar)?,
                open_ticks: *price,
                side: i8::try_from(*side).map_err(|_| error())?,
                distance_numerator: *numerator,
                distance_denominator: *denominator,
                capacity_lots: *capacity,
            })
        }
        ("ta_bar_range_v1", [id, bar, open, high, low, close, capacity]) => {
            OrderActionV1::BarControllerRange(BarRangeV1 {
                policy_id: unsigned(*id)?,
                bar_id: unsigned(*bar)?,
                open_ticks: *open,
                high_ticks: *high,
                low_ticks: *low,
                close_ticks: *close,
                capacity_lots: *capacity,
            })
        }
        _ => return Err(error()),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn v1_payload_and_v2_audit_storage_remain_separate_typed_actions() {
        assert!(matches!(
            lower("ta_bar_configure_v1", &[1, 0, 2, 1, 100, 2_000_000]).unwrap(),
            OrderActionV1::ConfigureBarController(_)
        ));
        let action = lower(
            "ta_bar_configure_v2",
            &[1, 0, 2, 1, 100, 2_000_000, 131_072],
        )
        .unwrap();
        let OrderActionV1::ConfigureBarControllerV2 {
            config,
            audit_budget,
        } = action
        else {
            panic!("v2 action required")
        };
        assert_eq!(config.command_id_base, 2_000_000);
        assert_eq!(audit_budget.maximum_rows, 131_072);
    }

    #[test]
    fn malformed_or_excess_audit_payloads_fail_before_any_session() {
        for rows in [-1, 0, 200_001] {
            assert!(lower("ta_bar_configure_v2", &[1, 0, 2, 1, 100, 2_000_000, rows]).is_err());
        }
        assert!(
            lower(
                "ta_bar_configure_v1",
                &[1, 0, 2, 1, 100, 2_000_000, 131_072]
            )
            .is_err()
        );
        assert!(lower("ta_bar_configure_v2", &[1, 0, 2, 1, 100, 2_000_000]).is_err());
    }
}
