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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::order_output::execution::OrderExecutionOutputCore;
    use quantbt_domain::ids::{AccountId, InstrumentId};
    use quantbt_engine::orders::{execution_v1::*, lifecycle_v1::ReportModeV1};

    fn output() -> CloseAllOutputV1 {
        CloseAllOutputV1 {
            spec: CloseAllSpecV1 {
                policy_id: u64::MAX,
                profile_revision: 1,
                task_id: 70,
                order_id: 700,
                command_id_base: 7000,
                account: AccountId(7),
                symbol: 0,
                instrument: InstrumentId(0),
                side: -1,
                source: TriggerSourceV1::Last,
                trigger_kind: CloseAllTriggerKindV1::StopMarket,
                trigger_ticks: 100,
                starts_at: 1,
                submit_at: 10,
                deadline_at: 30,
                mandate: CloseAllMandateV1 {
                    mandate_id: u64::MAX,
                    revision: 1,
                    account: AccountId(7),
                    symbol: 0,
                    instrument: InstrumentId(0),
                    profile_revision: 1,
                    definition_revision: 1,
                    known_at: i64::MIN,
                    effective_from: 0,
                    effective_to: 30,
                    profile_fingerprint: "a".repeat(64),
                    definition_fingerprint: "b".repeat(64),
                    whole_position_authorized: true,
                },
            },
            arm_at: 10,
            trigger: Some(CloseAllTriggerObservationV1 {
                event_id: u64::MAX,
                source_id: u64::MAX - 1,
                source_sequence: u64::MAX - 2,
                revision: u32::MAX,
                economic_at: 9,
                available_at: 10,
                received_at: 60,
                source: TriggerSourceV1::Last,
                price_ticks: 99,
            }),
            position_snapshot_lots: Some(5),
            latched_lots: Some(5),
            place_command_id: Some(7000),
            cancel_command_id: Some(7001),
            child_order_id: Some(700),
            filled_lots: 2,
            working_lots: 0,
            terminal_unfilled_lots: 3,
            status: CloseAllStatusV1::Expired,
            reason: Some("DEADLINE"),
            terminal_at: Some(30),
            transition_count: 6,
        }
    }

    fn owner<'py>(py: Python<'py>, rows: Vec<CloseAllOutputV1>) -> Bound<'py, PyAny> {
        let native = OrderExecutionOutputV1 {
            business_responses: None,
            report_frontiers: None,
            schema_version: 1,
            profile: OrderExecutionProfileV1 {
                revision: 1,
                report_mode: ReportModeV1::Incremental,
                maximum_orders: 1,
                maximum_reports_per_order: 1,
                maximum_commands_per_callback: 1,
                submit_latency_ns: 0,
                cancel_latency_ns: 0,
                amend_latency_ns: 0,
                feedback_latency_ns: 0,
            },
            instruments: vec![],
            definition_history: vec![],
            report_definitions: None,
            fee_volumes: vec![],
            commands: vec![],
            orders: vec![],
            report_count: 0,
            original_fill_count: 0,
            correction_count: 0,
            rejected_count: 0,
            reports: None,
            account_report_count: 0,
            delivered_account_report_count: 0,
            account_reports: None,
            callback_failed: false,
            liquidity: None,
            algorithms: vec![],
            close_all: rows,
            packages: vec![],
        };
        Py::new(py, OrderExecutionOutputCore::adapt(&native).unwrap())
            .unwrap()
            .into_bound(py)
            .into_any()
    }

    #[test]
    fn getter_serializes_exact_ids_clocks_mandate_and_terminal_quantities() {
        Python::initialize();
        Python::attach(|py| {
            let owner = owner(py, vec![output()]);
            let result = owner.call_method0("close_all_states").unwrap();
            let expected = py.eval(c"{'schema': 'quantbt.account-position-close-all-output.v1', 'quantity_authority': 'COMMITTED_NATIVE_POSITION_AT_TRIGGER', 'venue_equivalence': False, 'tasks': [{'policy_id': 2**64-1, 'profile_revision': 1, 'task_id': 70, 'order_id': 700, 'command_id_base': 7000, 'account': 7, 'symbol': 0, 'instrument': 0, 'side': -1, 'source': 'last', 'trigger_kind': 'stop_market', 'trigger_ticks': 100, 'starts_at': 1, 'submit_at': 10, 'deadline_at': 30, 'arm_at': 10, 'mandate': {'mandate_id': 2**64-1, 'revision': 1, 'account': 7, 'symbol': 0, 'instrument': 0, 'profile_revision': 1, 'definition_revision': 1, 'known_at': -2**63, 'effective_from': 0, 'effective_to': 30, 'profile_fingerprint': 'a'*64, 'definition_fingerprint': 'b'*64, 'whole_position_authorized': True, 'scope': 'whole_net_position', 'venue': 'binance_usdm', 'position_mode': 'net', 'margin_mode': 'cross'}, 'trigger': {'event_id': 2**64-1, 'source_id': 2**64-2, 'source_sequence': 2**64-3, 'revision': 2**32-1, 'economic_at': 9, 'available_at': 10, 'received_at': 60, 'price_ticks': 99}, 'position_snapshot_lots': 5, 'latched_lots': 5, 'place_command_id': 7000, 'cancel_command_id': 7001, 'child_order_id': 700, 'filled_lots': 2, 'working_lots': 0, 'terminal_unfilled_lots': 3, 'status': 'Expired', 'reason': 'DEADLINE', 'terminal_at': 30, 'transition_count': 6}]}", None, None).unwrap();
            assert!(result.is_exact_instance_of::<PyDict>());
            assert!(result.eq(&expected).unwrap());
            let tasks = result.get_item("tasks").unwrap();
            assert!(tasks.is_exact_instance_of::<PyList>());
            let task = tasks.get_item(0).unwrap();
            assert!(task.is_exact_instance_of::<PyDict>());
            for field in ["mandate", "trigger"] {
                assert!(
                    task.get_item(field)
                        .unwrap()
                        .is_exact_instance_of::<PyDict>()
                );
            }
        });
    }

    #[test]
    fn getter_preserves_absent_snapshots_as_none_and_legacy_tasks_as_empty() {
        Python::initialize();
        Python::attach(|py| {
            let empty = owner(py, vec![]).call_method0("close_all_states").unwrap();
            assert_eq!(empty.get_item("tasks").unwrap().len().unwrap(), 0);
            let mut value = output();
            value.trigger = None;
            value.position_snapshot_lots = None;
            value.latched_lots = None;
            value.place_command_id = None;
            value.cancel_command_id = None;
            value.child_order_id = None;
            value.filled_lots = 0;
            value.terminal_unfilled_lots = 0;
            value.status = CloseAllStatusV1::Scheduled;
            value.reason = None;
            value.terminal_at = None;
            value.transition_count = 0;
            let result = owner(py, vec![value])
                .call_method0("close_all_states")
                .unwrap();
            let task = result.get_item("tasks").unwrap().get_item(0).unwrap();
            for field in [
                "trigger",
                "position_snapshot_lots",
                "latched_lots",
                "place_command_id",
                "cancel_command_id",
                "child_order_id",
                "reason",
                "terminal_at",
            ] {
                assert!(task.get_item(field).unwrap().is_none(), "{field}");
            }
            for field in [
                "filled_lots",
                "working_lots",
                "terminal_unfilled_lots",
                "transition_count",
            ] {
                assert_eq!(
                    task.get_item(field).unwrap().extract::<i64>().unwrap(),
                    0,
                    "{field}"
                );
            }
            assert_eq!(
                task.get_item("status")
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                "Scheduled"
            );
        });
    }

    #[test]
    fn getter_detaches_nested_mutations_each_read_and_survives_owner_drop() {
        Python::initialize();
        Python::attach(|py| {
            let owner = owner(py, vec![output()]);
            let pristine = owner.call_method0("close_all_states").unwrap();
            let first = owner.call_method0("close_all_states").unwrap();
            let tasks = first.get_item("tasks").unwrap();
            let task = tasks.get_item(0).unwrap();
            task.get_item("mandate")
                .unwrap()
                .set_item("profile_fingerprint", "changed")
                .unwrap();
            task.get_item("trigger")
                .unwrap()
                .set_item("price_ticks", 0)
                .unwrap();
            task.set_item("latched_lots", 999).unwrap();
            first.set_item("quantity_authority", "changed").unwrap();
            tasks.call_method0("clear").unwrap();
            let again = owner.call_method0("close_all_states").unwrap();
            assert!(!first.is(&again));
            assert!(again.eq(&pristine).unwrap());
            drop(owner);
            assert!(again.eq(&pristine).unwrap());
            let task = again.get_item("tasks").unwrap().get_item(0).unwrap();
            assert_eq!(
                task.get_item("latched_lots")
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                5
            );
        });
    }
}
