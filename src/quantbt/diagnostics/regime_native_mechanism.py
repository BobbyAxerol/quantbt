"""Project one completed close-ingress native account into existing RI evidence."""

from dataclasses import asdict, dataclass
from math import fsum, isclose, ulp

import pandas as pd

from quantbt.core.results import BacktestResultV2
from quantbt.mode5.dossier.records import Record, require_text

from .apf.contracts import EvidenceBundle, EvidenceManifest
from .regime_catalog import _is_sha256
from .regime_mechanism_evidence import NATIVE_CLOSE_PROFILE, SCHEMA


_CONTRACT = "event_lifecycle_v5_close_chronological"
_PROFILE = "native_modeled_close_ingress"


@dataclass(frozen=True, slots=True)
class NativeOpportunity:
    opportunity_id: str
    observed_ns: int
    available_ns: int
    expires_ns: int
    order_ids: tuple[str, ...] = ()

    def __post_init__(self):
        require_text(self.opportunity_id)
        if (any(type(t) is not int for t in (self.observed_ns, self.available_ns, self.expires_ns))
                or not self.observed_ns <= self.available_ns < self.expires_ns):
            raise ValueError("explicit causal opportunity clock required")
        if type(self.order_ids) is not tuple or len(set(self.order_ids)) != len(self.order_ids):
            raise ValueError("distinct producer order references required")
        for order in self.order_ids:
            require_text(order)


def _result(result, manifest):
    if not isinstance(result, BacktestResultV2) or not isinstance(manifest, EvidenceManifest):
        raise TypeError("original V2 result and reviewed manifest required")
    metadata = result.metadata
    clock = metadata.get("event_clock_contract", {})
    policy = metadata.get("accounting_policy_v1", {})
    checks = metadata.get("accounting_invariants_v1", {})
    source = metadata.get("canonical_trace_fingerprint")
    data = manifest.record.data
    native = data["economics"]
    if (metadata.get("native_event_backend_resolved") != "rust" or clock.get("contract_id") != _CONTRACT
            or not _is_sha256(source) or checks.get("passed") is not True or result.liquidated
            or len(result.symbols) != 1 or policy.get("pnl_model") != "linear_quote_settled"
            or policy.get("fee_model") != "quote_one_way_per_fill"
            or policy.get("funding_model") != "actual_position_before_close_fills_modeled_settlement"
            or policy.get("borrow_carry_model") != "unsupported_zero"):
        raise ValueError("reconciled single-symbol native linear close-ingress account required")
    index = result.equity.index
    ledger = metadata.get("accounting_ledger_v1")
    start, end, ready = (data["clock"][k] for k in ("start_ns", "end_ns", "available_at_ns"))
    if (data["status"] != "COMMITTED" or data["scope"]["kind"] != "ACCOUNT"
            or native["execution_profile"] != _PROFILE or native["flow_contract"] != "ATTESTED_NONE"
            or native["capital_basis"] != "FULL_ACCOUNT" or native["valuation_basis"] != "FULL_ECONOMIC_NAV"
            or data["reconciliation"] != "RECONCILED" or data["clock"]["watermark_ns"] != end
            or not any(row["kind"] == "valuation" and row["revision"] == source for row in data["source_revisions"])
            or not isinstance(ledger, pd.DataFrame) or not ledger.index.equals(index)
            or index.tz is None or not 2 <= len(index) <= 4000 or not index.is_unique
            or not index.is_monotonic_increasing or (index[0].value, index[-1].value) != (start, end)
            or not result.positions.index.equals(index) or result.positions.shape[1] != 1
            or not all(getattr(result, field).index.equals(index) for field in ("fees", "funding"))):
        raise ValueError("reviewed native manifest differs from original committed account and clocks")
    for field, retained in (("equity_actual", result.equity), ("fee", result.fees), ("funding", result.funding)):
        if tuple(ledger[field]) != tuple(retained):
            raise ValueError("native account and original accounting ledger differ")
    if any(ledger[field].any() for field in ("liquidation_cost", "borrow_carry", "slippage_cost")):
        raise ValueError("unsupported extra accounting component on close-ingress profile")
    return ledger, index, ready, source


def native_close_account_bundle(result, *, manifest):
    """Seal original account marks under the caller's reviewed APF manifest."""
    _, index, ready, _ = _result(result, manifest)
    marks = [dict(time_ns=t.value, sequence=2, equity=float(equity), available_at_ns=ready,
                  status="VALID", segment_id="native-account", active_exposure=None, event_refs=[])
             for t, equity in zip(index, result.equity, strict=True)]
    return EvidenceBundle.from_frames(manifest, economic_path=marks)


def _order_attempts(result, opportunities, exits, ready):
    if (type(opportunities) is not tuple or len(opportunities) > 4000
            or any(type(row) is not NativeOpportunity for row in opportunities)
            or len({row.opportunity_id for row in opportunities}) != len(opportunities)
            or type(exits) is not tuple):
        raise ValueError("exact complete producer opportunity and lifecycle-only order rosters required")
    mapped = {order: row.opportunity_id for row in opportunities for order in row.order_ids}
    requested = tuple(order for row in opportunities for order in row.order_ids) + exits
    if len(set(requested)) != len(requested):
        raise ValueError("order cannot belong to multiple producer dispositions")
    commands = result.metadata["command_report"]
    if (set(commands["order_id"]) != set(requested) or len(commands) != len(requested)
            or not commands["order_type"].eq("market").all() or not commands["action"].eq("place").all()
            or any(not row.reduce_only for row in commands.itertuples() if row.order_id in exits)):
        raise ValueError("original native command census must match the complete producer roster")
    attempts = []
    statuses = {}
    for row in commands.itertuples():
        if row.lifecycle_order_status not in {"FILLED", "REJECTED"}:
            raise ValueError("unsupported or nonterminal close-ingress command lifecycle")
        statuses[row.order_id] = row.lifecycle_order_status
        if row.order_id in mapped:
            attempts.append(dict(id=row.order_id, opportunity_id=mapped[row.order_id], time_ns=row.timestamp.value,
                available_ns=ready, disposition="ADMITTED" if row.lifecycle_order_status == "FILLED" else "REJECTED"))
    lifecycle = result.metadata["lifecycle_event_report_v1"]
    native_rows = {(row.order_id, row.event_name, int(row.chronological_event_sequence)): row
                   for row in lifecycle.itertuples()}
    by_time, fills, observed = {}, [], set()
    for fill in result.fills:
        t = pd.Timestamp(fill.timestamp).value
        seq = fill.metadata.get("chronological_event_sequence")
        event = native_rows.get((fill.order_id, "fill", seq))
        if (event is None or event.phase != "CLOSE" or event.close_timestamp_ns != t
                or event.chronological_event_sequence in observed or statuses.get(fill.order_id) != "FILLED"
                or fill.symbol != result.symbols[0] or fill.metadata.get("close_timestamp_ns") != t):
            raise ValueError("native fill lacks its exact close-phase order lifecycle")
        observed.add(event.chronological_event_sequence)
        by_time.setdefault(t, []).append(fill)
        if fill.order_id in mapped:
            fills.append(dict(id=f"native-fill-{seq}", attempt_id=fill.order_id, time_ns=t, available_ns=ready))
    terminal = {(row.order_id, row.event_name, row.phase) for row in lifecycle.itertuples()
                if row.event_name in {"fill", "reject"}}
    for order, status in statuses.items():
        event_name = "fill" if status == "FILLED" else "reject"
        if (order, event_name, "CLOSE") not in terminal:
            raise ValueError("terminal command has no same-order close-phase lifecycle event")
    if len(observed) != sum(row.event_name == "fill" for row in lifecycle.itertuples()):
        raise ValueError("native fill and lifecycle memberships differ")
    return attempts, fills, by_time


def register_native_opportunities(opportunities, *, lifecycle_only_ids, producer_id, definition_revision,
                                  currency, published_ns):
    """Seal the caller-owned complete eligibility and order-input roster."""
    for name in (producer_id, definition_revision, currency):
        require_text(name)
    if (type(opportunities) is not tuple or not opportunities
            or any(type(row) is not NativeOpportunity for row in opportunities)
            or type(lifecycle_only_ids) is not tuple or type(published_ns) is not int
            or published_ns > min(row.available_ns for row in opportunities)):
        raise ValueError("complete immutable opportunity plan available by the first decision required")
    return Record.of(dict(schema="quantbt.ri.native_opportunity_registration.v1", producer_id=producer_id,
        definition_revision=definition_revision, currency=currency, published_ns=published_ns,
        opportunities=[asdict(row) for row in opportunities], lifecycle_only_ids=list(lifecycle_only_ids)))


def freeze_native_close_mechanism(result, *, bundle, context, registration, include_transition_facts=False):
    """Read the original account, explicit opportunities and model clock without execution."""
    if not isinstance(registration, Record) or type(include_transition_facts) is not bool:
        raise TypeError("original frozen producer registration and explicit retention option required")
    plan = registration.data
    opportunities = tuple(NativeOpportunity(**(v | {"order_ids": tuple(v["order_ids"])}))
                          for v in plan["opportunities"])
    lifecycle_only_ids = tuple(plan["lifecycle_only_ids"])
    if registration != register_native_opportunities(
            opportunities, lifecycle_only_ids=lifecycle_only_ids, producer_id=plan["producer_id"],
            definition_revision=plan["definition_revision"], currency=plan["currency"], published_ns=plan["published_ns"]):
        raise ValueError("producer opportunity registration differs from its canonical contract")
    ledger, index, ready, source = _result(result, bundle.manifest)
    if native_close_account_bundle(result, manifest=bundle.manifest).identity != bundle.identity:
        raise ValueError("retained APF marks differ from original native account")
    attempts, fills, by_time = _order_attempts(result, opportunities, lifecycle_only_ids, ready)
    rows = [dict(id=row.opportunity_id, observed_ns=row.observed_ns, available_ns=row.available_ns,
                 expires_ns=row.expires_ns) for row in opportunities]
    costs, gross, exposure, close_facts = [], [], [], []
    command_times = ({row.order_id: row.timestamp.value for row in result.metadata["command_report"].itertuples()}
                     if include_transition_facts else {})
    position = 0.0
    times = [t.value for t in index]
    if set(by_time) - set(times[1:]):
        raise ValueError("native fill outside the completed economic interval")
    for i, (time, row) in enumerate(zip(times, ledger.itertuples(index=False), strict=True)):
        native_fills = by_time.get(time, ())
        if not isclose(fsum(fill.fee for fill in native_fills), row.fee, rel_tol=0, abs_tol=4*ulp(row.fee)):
            raise ValueError("native fill fees do not reconcile to booked close recognition")
        if i:
            start = times[i-1]
            exposure.append(dict(id=f"native-interval-{i}", start_ns=start, end_ns=time,
                available_ns=ready, active=position != 0))
            pnl = fsum((row.realized_pnl, row.unrealized_pnl, -previous.realized_pnl, -previous.unrealized_pnl))
            gross.append(dict(id=f"native-gross-{i}", start_ns=start, end_ns=time, available_ns=ready, amount=pnl))
            for kind, amount in (("FEE", row.fee), ("CARRY", row.funding)):
                if amount:
                    costs.append(dict(id=f"native-{kind.lower()}-{i}", kind=kind,
                                      time_ns=time, available_ns=ready, amount=-float(amount)))
        elif row.fee or row.funding:
            raise ValueError("initial snapshot carries an unsupported fee or funding posting")
        if include_transition_facts:
            ordered = sorted(native_fills, key=lambda fill: fill.metadata["chronological_event_sequence"])
            running = position
            for fill in ordered:
                after = fsum((running, fill.signed_qty))
                seq = fill.metadata["chronological_event_sequence"]
                close_facts.append(dict(id=f"native-fill-{seq}", order_id=fill.order_id,
                    decision_ns=command_times[fill.order_id], time_ns=time, available_ns=ready, sequence=seq,
                    fee=float(fill.fee), fee_id=f"native-fee-{i}" if row.fee else None,
                    position_before=running, position_after=after,
                    terminal_exit=fill.order_id in lifecycle_only_ids and running != 0. and after == 0.))
                running = after
        position = fsum((position, *(fill.signed_qty for fill in native_fills)))
        if not isclose(position, result.positions.iat[i, 0], rel_tol=0, abs_tol=4*ulp(position)):
            raise ValueError("native close-phase position and original fill quantities differ")
        previous = row
    tables = dict(opportunities=rows, attempts=attempts, fills=fills, exposure=exposure, costs=costs, gross=gross)
    metadata = bundle.manifest.record.data
    if plan["currency"] != metadata["economics"]["native_currency"]:
        raise ValueError("producer registration currency differs from original account currency")
    binding = dict(manifest_id=bundle.manifest.identity, evidence_id=bundle.identity,
        scope_id=context.scope_id, axis_id=context.axis_id, account_scope_id=metadata["scope"]["scope_id"],
        currency=metadata["economics"]["native_currency"])
    native = dict(trace_id=source, registration_id=registration.identity, clock_contract=_CONTRACT)
    if include_transition_facts:
        native["transition_fills"] = close_facts
    return Record.of(dict(schema=SCHEMA, profile=NATIVE_CLOSE_PROFILE, binding=binding,
        producer=dict(id=plan["producer_id"], definition_revision=plan["definition_revision"], denominator="POLICY_ELIGIBLE",
                      exposure_measure="ACTUAL_OPEN_POSITION"), native=native,
        roster={name: [row["id"] for row in values] for name, values in tables.items()}, tables=tables))
