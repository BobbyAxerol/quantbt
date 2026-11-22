//! Bounded detached built-in values; never a live position/account getter.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::orders::{algorithms_v1::TriggerSourceV1, close_all_v1::*};

pub(super) fn states<'py>(
    py: Python<'py>,
    rows: &[CloseAllOutputV1],
) -> PyResult<Bound<'py, PyDict>> {
    let output = PyDict::new(py);
    output.set_item("schema", "quantbt.account-position-close-all-output.v1")?;
    output.set_item("quantity_authority", "COMMITTED_NATIVE_POSITION_AT_TRIGGER")?;
    output.set_item("venue_equivalence", false)?;
    let tasks = PyList::empty(py);
    for row in rows {
        let spec = &row.spec;
        let task = PyDict::new(py);
        for (name, value) in [
            ("policy_id", spec.policy_id),
            ("profile_revision", spec.profile_revision),
            ("task_id", spec.task_id),
            ("order_id", spec.order_id),
            ("command_id_base", spec.command_id_base),
        ] {
            task.set_item(name, value)?;
        }
        task.set_item("account", spec.account.0)?;
        task.set_item("symbol", spec.symbol)?;
        task.set_item("instrument", spec.instrument.0)?;
        task.set_item("side", spec.side)?;
        task.set_item(
            "source",
            match spec.source {
                TriggerSourceV1::Last => "last",
                TriggerSourceV1::Mark => "mark",
                TriggerSourceV1::Index => "index",
            },
        )?;
        task.set_item(
            "trigger_kind",
            match spec.trigger_kind {
                CloseAllTriggerKindV1::StopMarket => "stop_market",
                CloseAllTriggerKindV1::TakeProfitMarket => "take_profit_market",
            },
        )?;
        task.set_item("trigger_ticks", spec.trigger_ticks)?;
        task.set_item("starts_at", spec.starts_at)?;
        task.set_item("submit_at", spec.submit_at)?;
        task.set_item("deadline_at", spec.deadline_at)?;
        task.set_item("arm_at", row.arm_at)?;
        let mandate = PyDict::new(py);
        mandate.set_item("mandate_id", spec.mandate.mandate_id)?;
        mandate.set_item("revision", spec.mandate.revision)?;
        mandate.set_item("account", spec.mandate.account.0)?;
        mandate.set_item("symbol", spec.mandate.symbol)?;
        mandate.set_item("instrument", spec.mandate.instrument.0)?;
        mandate.set_item("profile_revision", spec.mandate.profile_revision)?;
        mandate.set_item("definition_revision", spec.mandate.definition_revision)?;
        mandate.set_item("known_at", spec.mandate.known_at)?;
        mandate.set_item("effective_from", spec.mandate.effective_from)?;
        mandate.set_item("effective_to", spec.mandate.effective_to)?;
        mandate.set_item("profile_fingerprint", &spec.mandate.profile_fingerprint)?;
        mandate.set_item(
            "definition_fingerprint",
            &spec.mandate.definition_fingerprint,
        )?;
        mandate.set_item(
            "whole_position_authorized",
            spec.mandate.whole_position_authorized,
        )?;
        mandate.set_item("scope", "whole_net_position")?;
        mandate.set_item("venue", "binance_usdm")?;
        mandate.set_item("position_mode", "net")?;
        mandate.set_item("margin_mode", "cross")?;
        task.set_item("mandate", mandate)?;
        if let Some(trigger) = &row.trigger {
            let value = PyDict::new(py);
            value.set_item("event_id", trigger.event_id)?;
            value.set_item("source_id", trigger.source_id)?;
            value.set_item("source_sequence", trigger.source_sequence)?;
            value.set_item("revision", trigger.revision)?;
            value.set_item("economic_at", trigger.economic_at)?;
            value.set_item("available_at", trigger.available_at)?;
            value.set_item("received_at", trigger.received_at)?;
            value.set_item("price_ticks", trigger.price_ticks)?;
            task.set_item("trigger", value)?;
        } else {
            task.set_item("trigger", py.None())?;
        }
        task.set_item("position_snapshot_lots", row.position_snapshot_lots)?;
        task.set_item("latched_lots", row.latched_lots)?;
        task.set_item("place_command_id", row.place_command_id)?;
        task.set_item("cancel_command_id", row.cancel_command_id)?;
        task.set_item("child_order_id", row.child_order_id)?;
        task.set_item("filled_lots", row.filled_lots)?;
        task.set_item("working_lots", row.working_lots)?;
        task.set_item("terminal_unfilled_lots", row.terminal_unfilled_lots)?;
        task.set_item("status", format!("{:?}", row.status))?;
        task.set_item("reason", row.reason)?;
        task.set_item("terminal_at", row.terminal_at)?;
        task.set_item("transition_count", row.transition_count)?;
        tasks.append(task)?;
    }
    output.set_item("tasks", tasks)?;
    Ok(output)
}
