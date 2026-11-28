"""Bind the same committed native V2 facts to the existing result/source contracts."""
import json
from ..core.native_capacity_closeout_facts import NativeCapacityCloseoutFactsV2,project_capacity_closeout_facts
from ..core.event_outcome_source import event_calendar,native_calendar_identity
from ..core.bar_outcome_source import bind_bar_outcome_source
from ..core.position_episodes import near
from ..core.outcome_source import OutcomeInvalid

def attach_outcomes(result,owner,payload,*,stream_identity=None):
 openings = owner.chronology.opening_ns
 if getattr(owner, '_bar_input_uses_native_window', False):
  openings = openings[owner.window.slice]
 facts=NativeCapacityCloseoutFactsV2.from_payload(payload,symbols=owner.symbols,multipliers=owner.contract_sizes,
  opening_ns=openings,calendar_ns=event_calendar(result))
 h=json.loads(facts.header_json);w=h['capacity_closeout'];completed=w is not None and w['complete']
 if (h['native_scope_identity']!=owner._executed_outcome_scope_identity
   or h['native_calendar_identity']!=native_calendar_identity(event_calendar(result))
   or h['capacity_closeout_fee_rate']!=owner.liquidation_execution.additional_fee_rate
   or completed!=bool(result.liquidated)):
  raise OutcomeInvalid('native capacity outcome owner/calendar/policy/completion binding mismatch')
 near(h['initial_equity'],float(result.initial_capital),'native capacity opening equity')
 near(h['terminal_equity'],float(result.equity.iloc[-1]),'native capacity terminal equity')
 result.metadata.update(liquidation_execution_v1=owner.liquidation_execution.to_metadata(),
  native_capacity_closeout_facts_v2=facts)
 bind_bar_outcome_source(result,journal=project_capacity_closeout_facts(facts),family='event',backend='rust',
  currency=owner._executed_outcome_currency,producer='native_fullsession_capacity_closeout_v2',
  observed_terminal_unrealized=h['terminal_unrealized'],policy=dict(
   native_scope_identity=h['native_scope_identity'],native_facts_identity=facts.identity,
   execution_policy=owner._executed_outcome_policy_identity,market=owner._executed_outcome_market_identity,
   chronology=owner.chronology.to_metadata(),quantity_steps=tuple(map(float,owner.constraints.qty_step)),
   liquidation_execution_v1=owner.liquidation_execution.to_metadata(),
   basis_arithmetic='stable_incremental_weighted_mean_v1',
   **({'stream_identity': stream_identity} if stream_identity is not None else {})))
