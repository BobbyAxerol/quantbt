use super::*;
use crate::{
    account::native_currency::*,
    orders::{algorithms_v1::TriggerSourceV1, execution_v1::*},
};

#[derive(Clone, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub struct CloseAllStateV1 {
    pub(crate) output: CloseAllOutputV1,
}

impl CloseAllStateV1 {
    pub fn new(spec: CloseAllSpecV1, submit_latency_ns: i64) -> FinancialResult<Self> {
        let m = &spec.mandate;
        let arm_at = spec
            .submit_at
            .checked_add(submit_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        spec.command_id_base
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let fingerprint = |text: &str| {
            text.len() == 64
                && text
                    .bytes()
                    .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        };
        if spec.order_id > i64::MAX as u64
            || spec.command_id_base > i64::MAX as u64 - 1
            || spec.symbol > 255
            || ![-1, 1].contains(&spec.side)
            || spec.source == TriggerSourceV1::Index
            || spec.trigger_ticks <= 0
            || submit_latency_ns < 0
            || spec.starts_at > spec.submit_at
            || arm_at >= spec.deadline_at
            || i128::from(spec.deadline_at) - i128::from(spec.starts_at) > 1_000_000_000_000_000_000
            || !m.whole_position_authorized
            || m.account != spec.account
            || m.symbol != spec.symbol
            || m.instrument != spec.instrument
            || m.profile_revision != spec.profile_revision
            || m.known_at > spec.starts_at
            || m.effective_from > spec.starts_at
            || m.effective_to < spec.deadline_at
            || m.effective_from >= m.effective_to
            || !fingerprint(&m.profile_fingerprint)
            || !fingerprint(&m.definition_fingerprint)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "close-all mandate/identity/source/time bounds",
            ));
        }
        Ok(Self {
            output: CloseAllOutputV1 {
                spec,
                arm_at,
                trigger: None,
                position_snapshot_lots: None,
                latched_lots: None,
                place_command_id: None,
                cancel_command_id: None,
                child_order_id: None,
                filled_lots: 0,
                working_lots: 0,
                terminal_unfilled_lots: 0,
                status: CloseAllStatusV1::Scheduled,
                reason: None,
                terminal_at: None,
                transition_count: 0,
            },
        })
    }

    pub fn spec(&self) -> &CloseAllSpecV1 {
        &self.output.spec
    }
    pub fn output(&self) -> &CloseAllOutputV1 {
        &self.output
    }

    pub(crate) fn owns_active_commitment(&self) -> bool {
        self.output.latched_lots.is_some() && !self.output.status.is_terminal()
    }

    pub(crate) fn transition(
        &mut self,
        status: CloseAllStatusV1,
        reason: Option<&'static str>,
        at: i64,
    ) {
        if (self.output.status, self.output.reason) != (status, reason) {
            self.output.transition_count += 1;
        }
        self.output.status = status;
        self.output.reason = reason;
        if status.is_terminal() {
            self.output.terminal_at = Some(at);
        }
    }

    pub(crate) fn eligible(&self, source: TriggerSourceV1, price: i64, at: i64) -> bool {
        if self.output.status.is_terminal()
            || self.output.trigger.is_some()
            || at < self.output.arm_at
            || at >= self.spec().deadline_at
            || source != self.spec().source
        {
            return false;
        }
        match (self.spec().trigger_kind, self.spec().side) {
            (CloseAllTriggerKindV1::StopMarket, -1)
            | (CloseAllTriggerKindV1::TakeProfitMarket, 1) => price <= self.spec().trigger_ticks,
            _ => price >= self.spec().trigger_ticks,
        }
    }

    /// Caller supplies the committed native position in this observation's
    /// transition, never at the later generated wake or from received state.
    pub(crate) fn latch(
        &mut self,
        observation: CloseAllTriggerObservationV1,
        position: i64,
        competing: bool,
    ) -> FinancialResult<()> {
        if !self.eligible(
            observation.source,
            observation.price_ticks,
            observation.available_at,
        ) {
            return Ok(());
        }
        let lots = if position.signum() == -i64::from(self.spec().side) {
            Some(position.checked_abs().ok_or(FinancialErrorV1::Overflow)?)
        } else {
            None
        };
        let at = observation.available_at;
        self.output.trigger = Some(observation);
        self.output.position_snapshot_lots = Some(position);
        if lots.is_none() {
            self.transition(
                CloseAllStatusV1::NoOppositePosition,
                Some("NO_OPPOSITE_POSITION"),
                at,
            );
        } else if competing {
            self.transition(
                CloseAllStatusV1::Rejected,
                Some("COMPETING_REDUCING_COMMITMENT"),
                at,
            );
        } else {
            self.output.latched_lots = lots;
            self.transition(CloseAllStatusV1::Triggered, None, at);
        }
        Ok(())
    }

    pub(crate) fn place_command(&self) -> Option<OrderCommandV1> {
        let s = self.spec();
        Some(OrderCommandV1 {
            command_id: s.command_id_base,
            kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                order_id: s.order_id,
                task_id: s.task_id,
                revision_id: 1,
                account: s.account,
                symbol: s.symbol,
                side: s.side,
                style: OrderStyleV1::Market,
                tif: OrderTimeInForceV1::Ioc,
                demand: OrderDemandV1::Lots(self.output.latched_lots?),
                reduce_only: true,
                post_only: false,
            }),
        })
    }

    pub(crate) fn cancel_command(&self) -> OrderCommandV1 {
        OrderCommandV1 {
            command_id: self.spec().command_id_base + 1,
            kind: OrderCommandKindV1::Cancel {
                order_id: self.spec().order_id,
            },
        }
    }
}

impl CloseAllSpecV1 {
    /// Pure structural admission; native profile latency and binding checks
    /// additionally run in the existing CarrySession configuration transition.
    pub fn validate(&self) -> FinancialResult<()> {
        CloseAllStateV1::new(self.clone(), 0).map(|_| ())
    }
}
