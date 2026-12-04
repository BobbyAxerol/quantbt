//! Detached exact actor-known basis; no price, quantity or account reduction.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::orders::algorithms_v1::{
    FillBracketAnchorV1, FillBracketFirstFillV1, FillBracketOutputV1, OcoCancelV1,
    ProtectionActivationV1, TriggerSourceV1,
};

fn first<'py>(
    py: Python<'py>,
    value: Option<FillBracketFirstFillV1>,
) -> PyResult<Option<Bound<'py, PyDict>>> {
    value
        .map(|value| {
            let out = PyDict::new(py);
            out.set_item("report_id", value.report_id)?;
            out.set_item("order_id", value.order_id)?;
            out.set_item("price_ticks", value.price_ticks)?;
            out.set_item("lots", value.lots)?;
            out.set_item("economic_at", value.economic_at)?;
            out.set_item("available_at", value.available_at)?;
            out.set_item("received_at", value.received_at)?;
            Ok(out)
        })
        .transpose()
}

pub(super) fn states<'py>(
    py: Python<'py>,
    rows: &[(u64, FillBracketOutputV1)],
) -> PyResult<Bound<'py, PyDict>> {
    let out = PyDict::new(py);
    let tasks = PyList::empty(py);
    out.set_item("schema", "quantbt.order.contingent_bracket_state.v1")?;
    out.set_item("knowledge", "ACTOR_ELIGIBLE_CANONICAL_EXECUTION_PREFIX")?;
    for (policy_id, value) in rows {
        let row = PyDict::new(py);
        row.set_item("policy_id", *policy_id)?;
        row.set_item(
            "activation",
            match value.spec.activation {
                ProtectionActivationV1::PartialFill => "first_fill",
                ProtectionActivationV1::FullFill => "full_fill",
                ProtectionActivationV1::ParentTerminalWithFill => "parent_terminal_with_fill",
            },
        )?;
        row.set_item(
            "anchor",
            match value.spec.anchor {
                FillBracketAnchorV1::FirstFill => "first_fill",
                FillBracketAnchorV1::ActivationVwap => "activation_vwap",
            },
        )?;
        row.set_item(
            "oco",
            match value.spec.oco {
                OcoCancelV1::Fill => "fill",
                OcoCancelV1::Trigger => "trigger",
            },
        )?;
        row.set_item(
            "source",
            match value.spec.source {
                TriggerSourceV1::Last => "last",
                TriggerSourceV1::Mark => "mark",
                TriggerSourceV1::Index => "index",
            },
        )?;
        row.set_item("side", value.side)?;
        row.set_item("requested_lots", value.requested_lots)?;
        row.set_item("known_entry_lots", value.known_entry_lots)?;
        row.set_item("detail_lots", value.detail_lots)?;
        row.set_item("activation_lots", value.activation_lots)?;
        row.set_item("quota_basis_lots", value.quota_basis_lots)?;
        row.set_item("runner_lots", value.runner_lots)?;
        row.set_item("grid_multiple", value.grid_multiple)?;
        row.set_item("activated_at", value.activated_at)?;
        row.set_item("revision", value.revision)?;
        row.set_item("anchor_numerator", value.anchor_numerator)?;
        row.set_item("anchor_denominator", value.anchor_denominator)?;
        row.set_item("price_lots_sum", value.price_lots_sum)?;
        row.set_item("activation_price_lots_sum", value.activation_price_lots_sum)?;
        row.set_item("first_fill", first(py, value.first_fill)?)?;
        row.set_item(
            "activation_first_fill",
            first(py, value.activation_first_fill)?,
        )?;
        row.set_item("detail_count", value.detail_count)?;
        row.set_item("waiting_for_details", value.waiting_for_details)?;
        row.set_item("waiting_for_grid", value.waiting_for_grid)?;
        row.set_item("price_unit", "ENCODING_COUNTS_WITH_EXPLICIT_GRID_MULTIPLE")?;
        row.set_item(
            "quota_rule",
            "CUMULATIVE_ACTUAL_ENTRY_SHARED_FLOORS_FROZEN_ACTIVATION_PRICE_V1",
        )?;
        row.set_item(
            "completion_scope",
            "PRICE_AND_QUOTA_RESOLUTION_NOT_ACCOUNT_OR_ACTION_CLOSURE",
        )?;
        if let Some(resolved) = &value.resolved {
            let levels = PyDict::new(py);
            let targets = PyList::empty(py);
            levels.set_item("stop_ticks", resolved.stop_ticks)?;
            levels.set_item("stop_limit_ticks", resolved.stop_limit_ticks)?;
            for target in &resolved.take_profits {
                let record = PyDict::new(py);
                record.set_item("trigger_ticks", target.trigger_ticks)?;
                record.set_item("limit_ticks", target.limit_ticks)?;
                record.set_item("lots", target.lots)?;
                targets.append(record)?;
            }
            levels.set_item("take_profits", targets)?;
            row.set_item("resolved", levels)?;
        } else {
            row.set_item("resolved", py.None())?;
        }
        tasks.append(row)?;
    }
    out.set_item("tasks", tasks)?;
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use quantbt_domain::{
        contingent_contract::{LevelSpecV1, QuantitySpecV1},
        quantity_contract::RoundingMode,
    };
    use quantbt_engine::orders::algorithms_v1::{FillBracketSpecV1, FillProfitTargetV1};

    fn output() -> FillBracketOutputV1 {
        let spec = FillBracketSpecV1 {
            activation: ProtectionActivationV1::PartialFill,
            anchor: FillBracketAnchorV1::ActivationVwap,
            oco: OcoCancelV1::Fill,
            source: TriggerSourceV1::Mark,
            stop: LevelSpecV1::DistanceTicks(10),
            stop_limit: None,
            stop_rounding: RoundingMode::Floor,
            stop_expires_at: None,
            take_profits: vec![FillProfitTargetV1 {
                trigger: LevelSpecV1::DistanceTicks(10),
                limit: LevelSpecV1::DistanceTicks(10),
                quantity: QuantitySpecV1::Share {
                    numerator: 1,
                    denominator: 2,
                },
                rounding: RoundingMode::Floor,
            }],
        };
        FillBracketOutputV1 {
            spec,
            side: 1,
            requested_lots: 10,
            known_entry_lots: 0,
            detail_lots: 0,
            activation_lots: 0,
            quota_basis_lots: 0,
            runner_lots: None,
            grid_multiple: None,
            activated_at: None,
            revision: 0,
            anchor_numerator: None,
            anchor_denominator: None,
            price_lots_sum: 0,
            activation_price_lots_sum: None,
            first_fill: None,
            activation_first_fill: None,
            detail_count: 0,
            waiting_for_details: false,
            waiting_for_grid: false,
            resolved: None,
        }
    }

    #[test]
    fn contingent_state_preserves_exact_u64_i128_and_detaches_each_read() {
        Python::initialize();
        Python::attach(|py| {
            let mut value = output();
            value.anchor_numerator = Some(i128::MAX);
            value.anchor_denominator = Some(i128::from(i64::MAX));
            value.price_lots_sum = i128::MAX;
            value.activation_price_lots_sum = Some(i128::MAX);
            let rows = vec![(u64::MAX, value)];
            let first = states(py, &rows).unwrap();
            let tasks = first.get_item("tasks").unwrap().unwrap();
            let row = tasks.get_item(0).unwrap();
            assert_eq!(
                row.get_item("policy_id").unwrap().extract::<u64>().unwrap(),
                u64::MAX
            );
            assert_eq!(
                row.get_item("anchor_numerator")
                    .unwrap()
                    .extract::<i128>()
                    .unwrap(),
                i128::MAX
            );
            row.set_item("anchor_numerator", 0).unwrap();
            let again = states(py, &rows).unwrap();
            let row = again
                .get_item("tasks")
                .unwrap()
                .unwrap()
                .get_item(0)
                .unwrap();
            assert_eq!(
                row.get_item("anchor_numerator")
                    .unwrap()
                    .extract::<i128>()
                    .unwrap(),
                i128::MAX
            );
            assert_eq!(rows[0].1.price_lots_sum, i128::MAX);
        });
    }

    #[test]
    fn unresolved_state_exports_none_not_a_requested_price_or_zero_anchor() {
        Python::initialize();
        Python::attach(|py| {
            let result = states(py, &[(1, output())]).unwrap();
            let row = result
                .get_item("tasks")
                .unwrap()
                .unwrap()
                .get_item(0)
                .unwrap();
            for field in [
                "anchor_numerator",
                "anchor_denominator",
                "activated_at",
                "resolved",
                "runner_lots",
                "grid_multiple",
            ] {
                assert!(row.get_item(field).unwrap().is_none(), "{field}");
            }
            assert_eq!(
                row.get_item("activation_lots")
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                0
            );
        });
    }
}
