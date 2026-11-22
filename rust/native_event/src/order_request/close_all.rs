//! Quantity-free cold lowering; current position is read only by native trigger.
use super::{commands, parse::*};
use crate::financial_request::{instrument, physical as account};
use pyo3::{prelude::*, types::PyTuple};
use quantbt_domain::quantity_contract::PriceDomain;
use quantbt_engine::{
    account::native_currency::{FinancialProductV1, FinancialReplayRequestV1},
    orders::{algorithms_v1::TriggerSourceV1, close_all_v1::*, execution_v1::*},
};

fn mandate(row: &Bound<'_, PyAny>) -> PyResult<CloseAllMandateV1> {
    for (name, expected) in [
        ("scope", "whole_net_position"),
        ("venue", "binance_usdm"),
        ("position_mode", "net"),
        ("margin_mode", "cross"),
    ] {
        if text(row, name)? != expected {
            return Err(error(format!("unsupported close-all mandate {name}")));
        }
    }
    Ok(CloseAllMandateV1 {
        mandate_id: unsigned(row, "mandate_id")?,
        revision: unsigned(row, "revision")?,
        account: account(signed(row, "account")?)?,
        symbol: bounded(row, "symbol", 0, 255)? as u32,
        instrument: instrument(signed(row, "instrument")?)?,
        profile_revision: unsigned(row, "profile_revision")?,
        definition_revision: unsigned(row, "definition_revision")?,
        known_at: signed(row, "known_at")?,
        effective_from: signed(row, "effective_from")?,
        effective_to: signed(row, "effective_to")?,
        profile_fingerprint: text(row, "profile_fingerprint")?,
        definition_fingerprint: text(row, "definition_fingerprint")?,
        whole_position_authorized: flag(row, "whole_position_authorized")?,
    })
}

pub(super) fn specs(
    bundle: &Bound<'_, PyAny>,
    scheduled: &Bound<'_, PyTuple>,
    bindings: &[OrderInstrumentBindingV1],
    profile: &OrderExecutionProfileV1,
    native: &FinancialReplayRequestV1,
    started_at: i64,
) -> PyResult<Vec<CloseAllSpecV1>> {
    if unsigned(bundle, "schema_version")? != 2 || !rows(bundle, "tasks", 64)?.is_empty() {
        return Err(error(
            "close-all requires algorithm schema2 without legacy tasks",
        ));
    }
    let mut out: Vec<CloseAllSpecV1> = Vec::new();
    for row in rows(bundle, "close_all_tasks", 64)?.iter() {
        if text(&row, "kind")? != "account_position_close_all_v1" {
            return Err(error("unsupported close-all task kind"));
        }
        // No external quantity/flag/template can be accepted then ignored.
        for name in [
            "quantity",
            "lots",
            "demand_count",
            "template",
            "reduce_only",
            "post_only",
        ] {
            if row.hasattr(name)? {
                return Err(error(format!("close-all task forbids {name}")));
            }
        }
        let spec = CloseAllSpecV1 {
            policy_id: unsigned(&row, "policy_id")?,
            profile_revision: unsigned(&row, "profile_revision")?,
            task_id: unsigned(&row, "task_id")?,
            order_id: bounded(&row, "order_id", 0, i64::MAX as u64)?,
            command_id_base: bounded(&row, "command_id_base", 0, i64::MAX as u64 - 1)?,
            account: account(signed(&row, "account")?)?,
            symbol: bounded(&row, "symbol", 0, 255)? as u32,
            instrument: instrument(signed(&row, "instrument")?)?,
            side: side(&row)?,
            source: match text(&row, "source")?.as_str() {
                "last" => TriggerSourceV1::Last,
                "mark" => TriggerSourceV1::Mark,
                _ => return Err(error("close-all supports last/mark only")),
            },
            trigger_kind: match text(&row, "trigger_kind")?.as_str() {
                "stop_market" => CloseAllTriggerKindV1::StopMarket,
                "take_profit_market" => CloseAllTriggerKindV1::TakeProfitMarket,
                _ => return Err(error("close-all requires conditional market trigger")),
            },
            trigger_ticks: count(&row, "trigger_ticks", 1)?,
            starts_at: signed(&row, "starts_at")?,
            submit_at: signed(&row, "submit_at")?,
            deadline_at: signed(&row, "deadline_at")?,
            mandate: mandate(&row.getattr("mandate")?)?,
        };
        spec.validate()
            .map_err(|e| error(format!("close-all spec: {e:?}")))?;
        if spec.starts_at < started_at
            || spec.starts_at > native.valuation.as_of
            || spec
                .submit_at
                .checked_add(profile.submit_latency_ns)
                .is_none_or(|arm| arm >= spec.deadline_at)
            || spec.profile_revision != profile.revision
            || !native.plan.accounts.contains(&spec.account)
        {
            return Err(error("close-all profile/account/arming window mismatch"));
        }
        let binding = bindings
            .iter()
            .find(|b| b.symbol == spec.symbol)
            .ok_or_else(|| error("close-all symbol is not bound"))?;
        if binding.kind
            != (OrderInstrumentKindV1::Position {
                instrument: spec.instrument,
            })
            || binding.definition_revision != spec.mandate.definition_revision
        {
            return Err(error("close-all instrument/definition mismatch"));
        }
        let financial = native
            .plan
            .instruments
            .get(spec.instrument.0 as usize)
            .ok_or_else(|| error("close-all instrument outside financial plan"))?;
        if financial.product != FinancialProductV1::Linear
            || financial.price_domain != PriceDomain::Positive
        {
            return Err(error("close-all requires positive linear position"));
        }
        for previous in &out {
            if previous.policy_id == spec.policy_id
                || previous.task_id == spec.task_id
                || previous.order_id == spec.order_id
                || (previous.account == spec.account && previous.symbol == spec.symbol)
                || (previous.account == spec.account && previous.instrument == spec.instrument)
                || (previous.command_id_base <= spec.command_id_base + 1
                    && spec.command_id_base <= previous.command_id_base + 1)
            {
                return Err(error("conflicting close-all identities/position authority"));
            }
        }
        for row in scheduled.iter() {
            let command = commands::command(&row.getattr("command")?)?;
            let id = match &command.kind {
                OrderCommandKindV1::Place(p) => {
                    if p.task_id == spec.task_id {
                        return Err(error("external command overlaps close-all task"));
                    }
                    p.order_id
                }
                OrderCommandKindV1::Cancel { order_id }
                | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
            };
            if id == spec.order_id
                || (spec.command_id_base..=spec.command_id_base + 1).contains(&command.command_id)
            {
                return Err(error("external command overlaps close-all reserved IDs"));
            }
        }
        out.push(spec);
    }
    if out.is_empty() {
        return Err(error("close-all bundle requires tasks"));
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use pyo3::exceptions::{PyTypeError, PyValueError};
    use quantbt_domain::{
        ids::{AccountId, CurrencyId, InstrumentId},
        quantity_contract::{DecimalQuantumV1, ExactDecimalV1, RoundingMode},
    };
    use quantbt_engine::{account::native_currency::*, orders::lifecycle_v1::ReportModeV1};

    fn namespace<'py>(py: Python<'py>) -> Bound<'py, PyAny> {
        py.import("types")
            .unwrap()
            .getattr("SimpleNamespace")
            .unwrap()
            .call0()
            .unwrap()
    }

    fn mandate_row<'py>(py: Python<'py>) -> Bound<'py, PyAny> {
        let row = namespace(py);
        for (name, value) in [
            ("scope", "whole_net_position"),
            ("venue", "binance_usdm"),
            ("position_mode", "net"),
            ("margin_mode", "cross"),
        ] {
            row.setattr(name, value).unwrap();
        }
        for (name, value) in [
            ("mandate_id", 9),
            ("revision", 1),
            ("account", 7),
            ("symbol", 0),
            ("instrument", 0),
            ("profile_revision", 1),
            ("definition_revision", 1),
            ("known_at", 0),
            ("effective_from", 0),
            ("effective_to", 30),
        ] {
            row.setattr(name, value).unwrap();
        }
        row.setattr("profile_fingerprint", "a".repeat(64)).unwrap();
        row.setattr("definition_fingerprint", "b".repeat(64))
            .unwrap();
        row.setattr("whole_position_authorized", true).unwrap();
        row
    }

    fn task_row<'py>(py: Python<'py>) -> Bound<'py, PyAny> {
        let row = namespace(py);
        row.setattr("kind", "account_position_close_all_v1")
            .unwrap();
        row.setattr("source", "last").unwrap();
        row.setattr("trigger_kind", "stop_market").unwrap();
        for (name, value) in [
            ("policy_id", 7),
            ("profile_revision", 1),
            ("task_id", 70),
            ("order_id", 700),
            ("command_id_base", 7000),
            ("account", 7),
            ("symbol", 0),
            ("instrument", 0),
            ("side", -1),
            ("trigger_ticks", 100),
            ("starts_at", 1),
            ("submit_at", 10),
            ("deadline_at", 30),
        ] {
            row.setattr(name, value).unwrap();
        }
        row.setattr("mandate", mandate_row(py)).unwrap();
        row
    }

    fn lower_task(row: &Bound<'_, PyAny>) -> PyResult<Vec<CloseAllSpecV1>> {
        let py = row.py();
        let bundle = namespace(py);
        bundle.setattr("schema_version", 2).unwrap();
        bundle.setattr("tasks", PyTuple::empty(py)).unwrap();
        bundle
            .setattr("close_all_tasks", PyTuple::new(py, [row]).unwrap())
            .unwrap();
        let unit = ExactDecimalV1::new(1, 0).unwrap();
        let quantum = DecimalQuantumV1::new(unit).unwrap();
        let native = FinancialReplayRequestV1 {
            version: 1,
            plan: std::sync::Arc::new(FinancialPlanV1 {
                accounts: vec![AccountId(7)],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum,
                    rounding: RoundingMode::Exact,
                    principal_limit: 0,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: quantum,
                    multiplier: unit,
                    product: FinancialProductV1::Linear,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 1,
            }),
            opening: FinancialStateV1 {
                balances: Default::default(),
                positions: Default::default(),
                reservations: Default::default(),
                transfer_claims: Default::default(),
            },
            operations: vec![],
            admission: FinancialAdmissionV1::ModelProposal,
            retention: FinancialRetentionV1::Score,
            valuation: FinancialValuationFrameV1 {
                as_of: 30,
                reporting_currency: CurrencyId(0),
                fx_to_reporting: vec![None],
                instrument_marks: vec![None],
                collateral_haircuts: vec![0.0],
                locked_collateral_eligible: vec![false],
                profile_revision: 1,
            },
        };
        let profile = OrderExecutionProfileV1 {
            revision: 1,
            report_mode: ReportModeV1::Incremental,
            maximum_orders: 1,
            maximum_reports_per_order: 1,
            maximum_commands_per_callback: 1,
            submit_latency_ns: 0,
            cancel_latency_ns: 0,
            amend_latency_ns: 0,
            feedback_latency_ns: 0,
        };
        let binding = OrderInstrumentBindingV1 {
            symbol: 0,
            definition_revision: 1,
            kind: OrderInstrumentKindV1::Position {
                instrument: InstrumentId(0),
            },
            price_quantum: quantum,
            quantity_quantum: quantum,
            minimum_lots: 1,
            maximum_lots: 100,
            minimum_quote_notional_count: 0,
            lower_price_ticks: None,
            upper_price_ticks: None,
            maker_fees: vec![],
            taker_fees: vec![],
        };
        specs(
            &bundle,
            &PyTuple::empty(py),
            &[binding],
            &profile,
            &native,
            1,
        )
    }

    #[test]
    fn mandate_preserves_exact_unsigned_ids_and_signed_clocks_without_quantity() {
        Python::initialize();
        Python::attach(|py| {
            let row = mandate_row(py);
            for field in [
                "mandate_id",
                "revision",
                "profile_revision",
                "definition_revision",
            ] {
                row.setattr(field, u64::MAX).unwrap();
            }
            row.setattr("known_at", i64::MIN).unwrap();
            row.setattr("effective_from", -1).unwrap();
            row.setattr("effective_to", i64::MAX).unwrap();
            let value = mandate(&row).unwrap();
            assert_eq!(value.mandate_id, u64::MAX);
            assert_eq!(value.revision, u64::MAX);
            assert_eq!(value.profile_revision, u64::MAX);
            assert_eq!(value.definition_revision, u64::MAX);
            assert_eq!(
                (value.account, value.symbol, value.instrument),
                (AccountId(7), 0, InstrumentId(0))
            );
            assert_eq!(
                (value.known_at, value.effective_from, value.effective_to),
                (i64::MIN, -1, i64::MAX)
            );
            assert_eq!(value.profile_fingerprint, "a".repeat(64));
            assert_eq!(value.definition_fingerprint, "b".repeat(64));
            assert!(value.whole_position_authorized);
            assert!(!row.hasattr("quantity").unwrap());
            assert!(!row.hasattr("lots").unwrap());
        });
    }

    #[test]
    fn mandate_rejects_unsupported_scope_venue_position_and_margin_modes() {
        Python::initialize();
        Python::attach(|py| {
            for (field, value) in [
                ("scope", "campaign"),
                ("venue", "other"),
                ("position_mode", "hedge"),
                ("margin_mode", "isolated"),
            ] {
                let row = mandate_row(py);
                row.setattr(field, value).unwrap();
                let err = mandate(&row).unwrap_err();
                assert!(err.is_instance_of::<PyValueError>(py));
                assert!(
                    err.to_string()
                        .contains(&format!("unsupported close-all mandate {field}"))
                );
            }
        });
    }

    #[test]
    fn mandate_requires_actual_strings_and_boolean_authority() {
        Python::initialize();
        Python::attach(|py| {
            for field in [
                "scope",
                "venue",
                "position_mode",
                "margin_mode",
                "profile_fingerprint",
                "definition_fingerprint",
            ] {
                for expression in [
                    c"None",
                    c"True",
                    c"1",
                    c"b'net'",
                    c"type('Text', (str,), {})('net')",
                ] {
                    let row = mandate_row(py);
                    row.setattr(field, py.eval(expression, None, None).unwrap())
                        .unwrap();
                    let err = mandate(&row).unwrap_err();
                    assert!(
                        err.is_instance_of::<PyTypeError>(py),
                        "{field}: {expression:?}"
                    );
                    assert!(err.to_string().contains(field));
                }
            }
            for expression in [c"None", c"0", c"1", c"1.0", c"'True'"] {
                let row = mandate_row(py);
                row.setattr(
                    "whole_position_authorized",
                    py.eval(expression, None, None).unwrap(),
                )
                .unwrap();
                assert!(mandate(&row).unwrap_err().is_instance_of::<PyTypeError>(py));
            }
        });
    }

    #[test]
    fn mandate_rejects_coerced_numbers_and_unsigned_overflow() {
        Python::initialize();
        Python::attach(|py| {
            for field in [
                "mandate_id",
                "revision",
                "account",
                "symbol",
                "instrument",
                "profile_revision",
                "definition_revision",
                "known_at",
                "effective_from",
                "effective_to",
            ] {
                for expression in [
                    c"True",
                    c"1.0",
                    c"'1'",
                    c"type('Integer', (int,), {})(1)",
                    c"type('Index', (), {'__index__': lambda self: 1})()",
                ] {
                    let row = mandate_row(py);
                    row.setattr(field, py.eval(expression, None, None).unwrap())
                        .unwrap();
                    assert!(
                        mandate(&row).unwrap_err().is_instance_of::<PyTypeError>(py),
                        "{field}: {expression:?}"
                    );
                }
            }
            for expression in [c"-1", c"2**64"] {
                let row = mandate_row(py);
                row.setattr("mandate_id", py.eval(expression, None, None).unwrap())
                    .unwrap();
                assert!(mandate(&row).is_err(), "{expression:?}");
            }
        });
    }

    #[test]
    fn quantity_free_tasks_lower_last_mark_and_conditional_market_enums() {
        Python::initialize();
        Python::attach(|py| {
            for (source, expected_source) in [
                ("last", TriggerSourceV1::Last),
                ("mark", TriggerSourceV1::Mark),
            ] {
                for (kind, expected_kind) in [
                    ("stop_market", CloseAllTriggerKindV1::StopMarket),
                    (
                        "take_profit_market",
                        CloseAllTriggerKindV1::TakeProfitMarket,
                    ),
                ] {
                    let row = task_row(py);
                    row.setattr("source", source).unwrap();
                    row.setattr("trigger_kind", kind).unwrap();
                    let values = lower_task(&row).unwrap();
                    assert_eq!(values.len(), 1);
                    assert_eq!(values[0].source, expected_source);
                    assert_eq!(values[0].trigger_kind, expected_kind);
                    assert_eq!(
                        values[0].mandate,
                        mandate(&row.getattr("mandate").unwrap()).unwrap()
                    );
                    for field in [
                        "quantity",
                        "lots",
                        "demand_count",
                        "template",
                        "reduce_only",
                        "post_only",
                    ] {
                        assert!(!row.hasattr(field).unwrap(), "{field}");
                    }
                }
            }
        });
    }

    #[test]
    fn tasks_reject_quantity_templates_and_even_false_or_none_flags() {
        Python::initialize();
        Python::attach(|py| {
            for field in [
                "quantity",
                "lots",
                "demand_count",
                "template",
                "reduce_only",
                "post_only",
            ] {
                for expression in [c"None", c"False", c"True", c"5"] {
                    let row = task_row(py);
                    row.setattr(field, py.eval(expression, None, None).unwrap())
                        .unwrap();
                    let err = lower_task(&row).unwrap_err();
                    assert!(err.is_instance_of::<PyValueError>(py));
                    assert!(
                        err.to_string()
                            .contains(&format!("close-all task forbids {field}"))
                    );
                }
            }
        });
    }

    #[test]
    fn tasks_reject_unknown_and_non_string_enums() {
        Python::initialize();
        Python::attach(|py| {
            for (field, unsupported, message) in [
                ("kind", "close_all", "unsupported close-all task kind"),
                ("source", "index", "close-all supports last/mark only"),
                (
                    "trigger_kind",
                    "stop_limit",
                    "close-all requires conditional market trigger",
                ),
            ] {
                let row = task_row(py);
                row.setattr(field, unsupported).unwrap();
                let err = lower_task(&row).unwrap_err();
                assert!(err.is_instance_of::<PyValueError>(py));
                assert!(err.to_string().contains(message));
                for expression in [
                    c"None",
                    c"True",
                    c"1",
                    c"b'last'",
                    c"type('Text', (str,), {})('last')",
                ] {
                    let row = task_row(py);
                    row.setattr(field, py.eval(expression, None, None).unwrap())
                        .unwrap();
                    let err = lower_task(&row).unwrap_err();
                    assert!(
                        err.is_instance_of::<PyTypeError>(py),
                        "{field}: {expression:?}"
                    );
                    assert!(err.to_string().contains(field));
                }
            }
            let row = task_row(py);
            row.getattr("mandate")
                .unwrap()
                .setattr("whole_position_authorized", false)
                .unwrap();
            assert!(
                lower_task(&row)
                    .unwrap_err()
                    .to_string()
                    .contains("close-all spec:")
            );
        });
    }
}
