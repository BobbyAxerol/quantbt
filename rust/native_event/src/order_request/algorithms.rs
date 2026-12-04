//! Exact cold policy lowering into the existing order/financial request.
use super::{commands, parse::*};
use pyo3::prelude::*;
use quantbt_engine::orders::{algorithms_v1::*, execution_v1::*};
mod contingent;

pub(super) fn source(row: &Bound<'_, PyAny>, name: &str) -> PyResult<TriggerSourceV1> {
    match text(row, name)?.as_str() {
        "last" => Ok(TriggerSourceV1::Last),
        "mark" => Ok(TriggerSourceV1::Mark),
        "index" => Ok(TriggerSourceV1::Index),
        _ => Err(error("trigger source must be last/mark/index")),
    }
}

fn reference(row: &Bound<'_, PyAny>) -> PyResult<BboReferenceV1> {
    Ok(BboReferenceV1 {
        same_side: flag(row, "same_side")?,
        level: bounded(row, "level", 1, 1000)? as usize,
        offset_ticks: signed(row, "offset_ticks")?,
        maximum_age_ns: count(row, "maximum_age_ns", 0)?,
        resolve: match text(row, "resolve")?.as_str() {
            "decision" => ReferenceResolveV1::Decision,
            "arrival" => ReferenceResolveV1::Arrival,
            "refresh" => ReferenceResolveV1::Refresh,
            _ => return Err(error("BBO resolve must be decision/arrival/refresh")),
        },
    })
}

fn policy(row: &Bound<'_, PyAny>) -> PyResult<AlgorithmPolicyV1> {
    Ok(match text(row, "kind")?.as_str() {
        "bbo" => AlgorithmPolicyV1::Bbo {
            reference: reference(&row.getattr("reference")?)?,
        },
        "chase" => AlgorithmPolicyV1::Chase {
            reference: reference(&row.getattr("reference")?)?,
            cadence_ns: count(row, "cadence_ns", 1)?,
            max_attempts: bounded(row, "max_attempts", 1, 4096)? as usize,
            max_distance_ticks: count(row, "max_distance_ticks", 0)?,
        },
        "slicing" => {
            let seed = row.getattr("random_seed")?;
            AlgorithmPolicyV1::Slicing {
                reference: if row.getattr("reference")?.is_none() {
                    None
                } else {
                    Some(reference(&row.getattr("reference")?)?)
                },
                child_count: count(row, "child_count", 1)?,
                minimum_child_count: count(row, "minimum_child_count", 1)?,
                cadence_ns: count(row, "cadence_ns", 1)?,
                random_seed: if seed.is_none() {
                    None
                } else {
                    Some(unsigned(row, "random_seed")?)
                },
                twap: flag(row, "twap")?,
            }
        }
        "bracket" | "bracket_handoff_v2" => {
            let legacy = AlgorithmPolicyV1::Bracket {
                activation: match text(row, "activation")?.as_str() {
                    "incremental" => ProtectionActivationV1::PartialFill,
                    "full_or_cancel" => ProtectionActivationV1::ParentTerminalWithFill,
                    _ => return Err(error("unsupported protection activation")),
                },
                oco: match text(row, "oco")?.as_str() {
                    "fill" => OcoCancelV1::Fill,
                    "trigger" => OcoCancelV1::Trigger,
                    _ => return Err(error("OCO cause must be fill/trigger")),
                },
                source: source(row, "source")?,
                stop_ticks: count(row, "stop_ticks", 1)?,
                stop_limit_ticks: optional_count(row, "stop_limit_ticks", 1)?,
                stop_expires_at: optional_attr(row, "stop_expires_at")?
                    .filter(|value| !value.is_none())
                    .map(|value| integer(&value, "stop_expires_at"))
                    .transpose()?,
                take_profits: rows(row, "take_profits", 64)?
                    .iter()
                    .map(|target| {
                        Ok(ProfitTargetV1 {
                            trigger_ticks: count(&target, "trigger_ticks", 1)?,
                            limit_ticks: count(&target, "limit_ticks", 1)?,
                            lots: count(&target, "lots", 1)?,
                        })
                    })
                    .collect::<PyResult<Vec<_>>>()?,
            };
            if text(row, "kind")? == "bracket_handoff_v2" {
                let AlgorithmPolicyV1::Bracket {
                    activation,
                    oco,
                    source,
                    stop_ticks,
                    stop_limit_ticks,
                    stop_expires_at,
                    take_profits,
                } = legacy
                else {
                    unreachable!()
                };
                AlgorithmPolicyV1::BracketHandoffV2 {
                    activation,
                    oco,
                    source,
                    stop_ticks,
                    stop_limit_ticks,
                    stop_expires_at,
                    take_profits,
                }
            } else {
                legacy
            }
        }
        "bracket_actual_fill_v1" => AlgorithmPolicyV1::FillBracket {
            spec: contingent::policy(row)?,
        },
        "trailing" => {
            let distance = row.getattr("distance")?;
            let distance = match text(&distance, "kind")?.as_str() {
                "ticks" => TrailingDistanceV1::Ticks(count(&distance, "value", 1)?),
                "ppm" => TrailingDistanceV1::Ppm(bounded(&distance, "value", 1, 999999)? as u32),
                _ => return Err(error("trailing distance must be ticks/ppm")),
            };
            AlgorithmPolicyV1::Trailing {
                source: source(row, "source")?,
                activation_ticks: optional_count(row, "activation_ticks", 1)?,
                distance,
                stop_limit_offset_ticks: optional_count(row, "stop_limit_offset_ticks", 0)?,
            }
        }
        _ => return Err(error("unsupported algorithm policy kind")),
    })
}

pub(super) fn specs(
    bundle: &Bound<'_, PyAny>,
    scheduled: &Bound<'_, pyo3::types::PyTuple>,
    started_at: i64,
    horizon: i64,
) -> PyResult<Vec<AlgorithmSpecV1>> {
    if unsigned(bundle, "schema_version")? != 1 {
        return Err(error("unsupported algorithm schema"));
    }
    let mut result = Vec::new();
    for row in rows(bundle, "tasks", 64)?.iter() {
        let command = commands::command(&row.getattr("template")?)?;
        let OrderCommandKindV1::Place(template) = command.kind else {
            return Err(error("algorithm requires a place template"));
        };
        let spec = AlgorithmSpecV1 {
            policy_id: unsigned(&row, "policy_id")?,
            profile_revision: unsigned(&row, "profile_revision")?,
            locus: match text(&row, "locus")?.as_str() {
                "client" => AlgorithmLocusV1::Client,
                "native" => AlgorithmLocusV1::Native,
                _ => return Err(error("algorithm locus must be client/native")),
            },
            starts_at: signed(&row, "starts_at")?,
            submit_at: signed(&row, "submit_at")?,
            deadline_at: signed(&row, "deadline_at")?,
            maximum_actions: bounded(&row, "maximum_actions", 1, 4096)? as usize,
            command_id_base: unsigned(&row, "command_id_base")?,
            template,
            policy: policy(&row.getattr("policy")?)?,
        };
        if spec.starts_at < started_at || spec.starts_at > horizon {
            return Err(error("algorithm start outside financial horizon"));
        }
        AlgorithmStateV1::new(spec.clone()).map_err(|e| error(format!("algorithm spec: {e:?}")))?;
        result.push(spec);
    }
    if result.is_empty() {
        return Err(error("algorithm bundle requires at least one task"));
    }
    for (i, spec) in result.iter().enumerate() {
        let command_end = spec
            .command_id_base
            .checked_add(spec.maximum_actions as u64)
            .ok_or_else(|| error("algorithm command range overflow"))?;
        let order_end = spec
            .template
            .order_id
            .checked_add(spec.maximum_actions as u64)
            .ok_or_else(|| error("algorithm order range overflow"))?;
        for other in &result[..i] {
            let oc = other.command_id_base + other.maximum_actions as u64;
            let oo = other.template.order_id + other.maximum_actions as u64;
            if spec.policy_id == other.policy_id
                || spec.template.task_id == other.template.task_id
                || (spec.command_id_base <= oc && other.command_id_base <= command_end)
                || (spec.template.order_id <= oo && other.template.order_id <= order_end)
            {
                return Err(error("algorithm policy/task/command/order range conflict"));
            }
        }
        for row in scheduled.iter() {
            let cmd = commands::command(&row.getattr("command")?)?;
            if (spec.command_id_base..=command_end).contains(&cmd.command_id)
                || matches!(&cmd.kind, OrderCommandKindV1::Place(p) if (spec.template.order_id..=order_end).contains(&p.order_id))
            {
                return Err(error("scheduled input overlaps reserved algorithm IDs"));
            }
            if matches!(&cmd.kind, OrderCommandKindV1::Amend { order_id, .. } if (spec.template.order_id..=order_end).contains(order_id))
            {
                return Err(error(
                    "external algorithm child amendment unsupported; policy owns revisions",
                ));
            }
        }
    }
    Ok(result)
}

pub(super) fn observation(row: &Bound<'_, PyAny>) -> PyResult<OrderActionV1> {
    Ok(OrderActionV1::AlgorithmObservation {
        symbol: small(row, "symbol")?,
        source: source(row, "source")?,
        price_ticks: count(row, "price_ticks", 1)?,
    })
}

pub(super) fn financial_combinations(
    specs: &[AlgorithmSpecV1],
    actions: &[quantbt_engine::account::carry::CarryEventV1],
) -> PyResult<()> {
    use quantbt_engine::account::carry::CarryActionV1;
    for spec in specs {
        if !matches!(
            spec.policy,
            AlgorithmPolicyV1::Bracket { .. }
                | AlgorithmPolicyV1::BracketHandoffV2 { .. }
                | AlgorithmPolicyV1::FillBracket { .. }
                | AlgorithmPolicyV1::Trailing { .. }
        ) {
            continue;
        }
        let mut bindings = Vec::new();
        for row in actions {
            if let CarryActionV1::Order(action) = &row.action {
                match action {
                    OrderActionV1::Configure {
                        instruments,
                        profile,
                        ..
                    } => {
                        let targets = match &spec.policy {
                            AlgorithmPolicyV1::Bracket { take_profits, .. }
                            | AlgorithmPolicyV1::BracketHandoffV2 { take_profits, .. } => {
                                Some(take_profits.len())
                            }
                            AlgorithmPolicyV1::FillBracket { spec } => {
                                Some(spec.take_profits.len())
                            }
                            _ => None,
                        };
                        if targets
                            .is_some_and(|count| count + 2 > profile.maximum_commands_per_callback)
                        {
                            return Err(error("split protection exceeds command batch capacity"));
                        }
                        bindings.extend(
                            instruments
                                .iter()
                                .filter(|b| b.symbol == spec.template.symbol),
                        );
                    }
                    OrderActionV1::Definition { definition, .. }
                        if definition.binding.symbol == spec.template.symbol =>
                    {
                        bindings.push(&definition.binding)
                    }
                    _ => (),
                }
            }
        }
        for binding in bindings {
            let OrderInstrumentKindV1::Spot { base, quote } = binding.kind else {
                continue;
            };
            if spec.template.side != 1 {
                return Err(error(
                    "spot protection is long-only; use a position instrument for short protection",
                ));
            }
            let mut fees: Vec<_> = binding
                .maker_fees
                .iter()
                .chain(&binding.taker_fees)
                .collect();
            for row in actions {
                if let CarryActionV1::Order(OrderActionV1::ConfigureFees {
                    scope, schedules, ..
                }) = &row.action
                {
                    if scope.account != spec.template.account || scope.currency != quote {
                        continue;
                    }
                    for schedule in schedules {
                        for tier in &schedule.tiers {
                            if let Some(rules) = &tier.maker_override {
                                fees.extend(rules);
                            }
                            if let Some(rules) = &tier.taker_override {
                                fees.extend(rules);
                            }
                        }
                    }
                }
            }
            if fees.iter().any(|fee| {
                fee.currency == u32::from(base.0)
                    && (fee.minimum_count != 0 || fee.rate.coefficient() != 0)
            }) {
                return Err(error(
                    "spot protection with base-denominated fees requires net-acquired protection contract; unsupported in algorithm v1",
                ));
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod protective_expiry_tests {
    use super::*;
    use pyo3::types::PyTuple;

    fn bracket_row<'py>(py: Python<'py>) -> Bound<'py, PyAny> {
        let row = py
            .import("types")
            .unwrap()
            .getattr("SimpleNamespace")
            .unwrap()
            .call0()
            .unwrap();
        row.setattr("kind", "bracket").unwrap();
        row.setattr("activation", "incremental").unwrap();
        row.setattr("oco", "fill").unwrap();
        row.setattr("source", "last").unwrap();
        row.setattr("stop_ticks", 95).unwrap();
        row.setattr("stop_limit_ticks", 94).unwrap();
        row.setattr("take_profits", PyTuple::empty(py)).unwrap();
        row
    }

    fn expiry(row: &Bound<'_, PyAny>) -> PyResult<Option<i64>> {
        match policy(row)? {
            AlgorithmPolicyV1::Bracket {
                stop_expires_at, ..
            } => Ok(stop_expires_at),
            _ => panic!("expected bracket"),
        }
    }

    #[test]
    fn missing_and_none_expiry_keep_legacy_parent_gtd() {
        Python::initialize();
        Python::attach(|py| {
            let row = bracket_row(py);
            assert_eq!(expiry(&row).unwrap(), None);
            row.setattr("stop_expires_at", py.None()).unwrap();
            assert_eq!(expiry(&row).unwrap(), None);
        });
    }

    #[test]
    fn expiry_parser_preserves_exact_signed_i64_without_clock_conversion() {
        Python::initialize();
        Python::attach(|py| {
            let row = bracket_row(py);
            for value in [i64::MIN, -10, 0, 5, i64::MAX] {
                row.setattr("stop_expires_at", value).unwrap();
                assert_eq!(expiry(&row).unwrap(), Some(value));
            }
        });
    }

    #[test]
    fn expiry_parser_rejects_bool_float_string_coercion_and_overflow() {
        Python::initialize();
        Python::attach(|py| {
            let row = bracket_row(py);
            for expression in [
                c"True",
                c"5.0",
                c"'5'",
                c"type('ExpiryInt', (int,), {})(5)",
                c"type('ExpiryIndex', (), {'__index__': lambda self: 5})()",
                c"2**63",
                c"-2**63-1",
            ] {
                row.setattr("stop_expires_at", py.eval(expression, None, None).unwrap())
                    .unwrap();
                assert!(expiry(&row).is_err(), "accepted {expression:?}");
            }
        });
    }
}
