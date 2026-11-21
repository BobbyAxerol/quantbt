//! Cold V2 eligibility only. Existing ObservedReport owns every financial fact.
use super::parse::*;
use pyo3::{
    prelude::*,
    types::{PyDict, PyTuple},
};
use quantbt_engine::orders::execution_v1::{
    OrderCommandKindV1, OrderCommandV1, OrderDemandV1, OrderTimeInForceV1,
};
use std::collections::BTreeSet;

fn exact(row: &Bound<'_, PyAny>, module: &str, name: &str) -> PyResult<()> {
    let class = row.py().import(module)?.getattr(name)?;
    if !row.get_type().is(&class) {
        return Err(error(format!("recorded algorithms require exact {name}")));
    }
    Ok(())
}

fn original_fill(kind: &str) -> bool {
    matches!(kind, "spot_fill" | "position_fill")
}

fn supported_entry(tif: &str, post_only: bool) -> bool {
    matches!(tif, "gtc" | "gtd") && !post_only
}

pub(super) fn is_variant(bundle: &Bound<'_, PyAny>) -> PyResult<bool> {
    let modules = bundle.py().import("sys")?.getattr("modules")?;
    let Some(module) = modules
        .cast::<PyDict>()?
        .get_item("quantbt.core.order_recorded_algorithms")?
    else {
        return Ok(false);
    };
    bundle.is_instance(&module.getattr("RecordedAlgorithmOrderBundleV2")?)
}

pub(super) fn callback_commands_permitted(commands: &[OrderCommandV1]) -> bool {
    commands.iter().all(|command| match &command.kind {
        OrderCommandKindV1::Place(intent) => {
            matches!(
                intent.tif,
                OrderTimeInForceV1::Gtc | OrderTimeInForceV1::Gtd { .. }
            ) && !intent.post_only
                && matches!(intent.demand, OrderDemandV1::Lots(_))
        }
        OrderCommandKindV1::Amend { total, .. } => matches!(total, OrderDemandV1::Lots(_)),
        OrderCommandKindV1::Cancel { .. } => true,
    })
}

fn command(row: &Bound<'_, PyAny>) -> PyResult<()> {
    if text(row, "action")? == "place"
        && (!supported_entry(&text(row, "tif")?, flag(row, "post_only")?)
            || text(row, "demand_unit")? != "lots")
    {
        return Err(error(
            "recorded algorithm v2 requires GTC/GTD lots without post-only",
        ));
    }
    Ok(())
}

pub(super) fn validate(bundle: &Bound<'_, PyAny>, request: &Bound<'_, PyAny>) -> PyResult<()> {
    if unsigned(bundle, "schema_version")? != 2 {
        return Err(error("recorded algorithm variant cannot downgrade schema2"));
    }
    exact(
        bundle,
        "quantbt.core.order_recorded_algorithms",
        "RecordedAlgorithmOrderBundleV2",
    )?;
    exact(
        request,
        "quantbt.core.financial_replay",
        "FinancialReplayRequest",
    )?;
    if text(bundle, "execution_source")? != "execution_facts_v1" {
        return Err(error("recorded algorithm v2 requires execution_facts_v1"));
    }
    if optional_attr(request, "product_bundle")?.is_some_and(|v| !v.is_none()) {
        return Err(error(
            "recorded algorithm v2 does not support product-managed position lifecycle",
        ));
    }
    for operation in rows(request, "operations", 1_000_000)?.iter() {
        if original_fill(&text(&operation, "kind")?)
            || text(&operation, "kind")? == "correction"
            || optional_attr(&operation, "replacement")?.is_some_and(|v| !v.is_none())
        {
            return Err(error(
                "recorded algorithm v2 requires recorded_reports as sole fill authority",
            ));
        }
    }
    let algorithms = bundle.getattr("algorithm_bundle")?;
    exact(
        &algorithms,
        "quantbt.core.order_algorithms",
        "ExecutionAlgorithmBundle",
    )?;
    let tasks = rows(&algorithms, "tasks", 64)?;
    let reports = rows(bundle, "recorded_reports", 1_000_000)?;
    if tasks.is_empty() || reports.is_empty() {
        return Err(error(
            "recorded algorithm v2 requires reports and nonempty tasks",
        ));
    }
    for task in tasks.iter() {
        exact(
            &task.getattr("policy")?,
            "quantbt.core.order_contingent",
            "ActualFillBracket",
        )?;
        command(&task.getattr("template")?)?;
    }
    for row in rows(bundle, "scheduled_commands", 1_000_000)?.iter() {
        command(&row.getattr("command")?)?;
    }
    let mut bases = BTreeSet::new();
    for item in rows(bundle, "instruments", 256)?.iter() {
        if text(&item, "kind")? == "spot" {
            bases.insert(item.getattr("base")?.extract::<u16>()?);
        }
    }
    for row in reports.iter() {
        if unsigned(&row, "report_revision")? != 0
            || optional_attr(&row, "previous_report_id")?.is_some_and(|v| !v.is_none())
        {
            return Err(error(
                "recorded algorithm v2 does not support report corrections",
            ));
        }
        let Some(operation) = optional_attr(&row, "operation")?.filter(|v| !v.is_none()) else {
            continue;
        };
        if !original_fill(&text(&operation, "kind")?)
            || optional_attr(&operation, "replacement")?.is_some_and(|v| !v.is_none())
        {
            return Err(error(
                "recorded algorithm v2 requires original fill operations",
            ));
        }
        for fee in rows(&operation, "fees", 16)?.iter() {
            let fee = fee.cast::<PyTuple>()?;
            if fee.len() != 3 {
                return Err(error(
                    "recorded algorithm fee requires currency/count/source",
                ));
            }
            if bases.contains(&fee.get_item(0)?.extract::<u16>()?)
                && fee.get_item(1)?.extract::<i64>()? != 0
            {
                return Err(error(
                    "recorded algorithm v2 does not support nonzero spot base fees",
                ));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn immediate_or_post_only_templates_are_not_silently_reinterpreted() {
        assert!(supported_entry("gtc", false));
        assert!(supported_entry("gtd", false));
        for tif in ["ioc", "fok", "unknown"] {
            assert!(!supported_entry(tif, false));
        }
        assert!(!supported_entry("gtc", true));
    }

    #[test]
    fn only_original_fill_kinds_are_execution_facts() {
        assert!(original_fill("spot_fill"));
        assert!(original_fill("position_fill"));
        assert!(!original_fill("correction"));
        assert!(!original_fill("deposit"));
    }

    #[test]
    fn callback_places_obey_the_same_immediate_tif_and_post_only_exclusions() {
        use quantbt_domain::ids::AccountId;
        use quantbt_engine::orders::execution_v1::{OrderPlaceV1, OrderStyleV1};
        let mut place = OrderPlaceV1 {
            order_id: 1,
            task_id: 1,
            revision_id: 1,
            account: AccountId(0),
            symbol: 0,
            side: 1,
            style: OrderStyleV1::Limit { price_ticks: 100 },
            tif: OrderTimeInForceV1::Gtc,
            demand: OrderDemandV1::Lots(10),
            reduce_only: false,
            post_only: false,
        };
        for tif in [
            OrderTimeInForceV1::Gtc,
            OrderTimeInForceV1::Gtd { expires_at: 10 },
            OrderTimeInForceV1::Ioc,
            OrderTimeInForceV1::Fok,
        ] {
            place.tif = tif;
            let allowed = matches!(
                tif,
                OrderTimeInForceV1::Gtc | OrderTimeInForceV1::Gtd { .. }
            );
            assert_eq!(
                callback_commands_permitted(&[OrderCommandV1 {
                    command_id: 1,
                    kind: OrderCommandKindV1::Place(place.clone())
                }]),
                allowed
            );
        }
        place.tif = OrderTimeInForceV1::Gtc;
        place.post_only = true;
        assert!(!callback_commands_permitted(&[OrderCommandV1 {
            command_id: 1,
            kind: OrderCommandKindV1::Place(place)
        }]));
        assert!(callback_commands_permitted(&[OrderCommandV1 {
            command_id: 2,
            kind: OrderCommandKindV1::Cancel { order_id: 1 }
        }]));
    }
}
