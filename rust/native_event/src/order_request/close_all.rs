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
