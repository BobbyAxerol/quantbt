"""Cold projection of retained native facts; no execution or invented NAV path."""
from decimal import Decimal
from dataclasses import asdict
from quantbt.mode5.diagnostics.identity import digest

from .bridge import ExecutionEvidence, MEASURES
from .errors import EvidenceError
from .execution_capture import FinancialExecutionWitness


def financial_execution_evidence(witness, *, bindings, mode, source_revisions, artifact_refs, currency_names):
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    from quantbt.core.financial_replay import FinancialReplayRequest
    if not isinstance(witness,FinancialExecutionWitness):
        raise TypeError("captured request/result witness required, not a free result/request pair")
    result,request = witness.result,witness.request
    if not isinstance(result,NativeFinancialReplayResult) or not isinstance(request,FinancialReplayRequest) or digest(asdict(request)) != witness.request_digest:
        raise EvidenceError("captured execution request identity changed")
    if type(currency_names) is not tuple or len(currency_names) != len(request.currencies) or len(set(currency_names)) != len(currency_names) or any(type(v) is not str or not v for v in currency_names):
        raise EvidenceError("explicit unique native currency-index to evidence-name mapping required")
    if bindings["currency"] != currency_names[request.reporting_currency]:
        raise EvidenceError("binding currency differs from declared native reporting-currency mapping")
    if mode == "recorded_fill_accounting" and request.order_bundle is not None:
        raise EvidenceError("matching request cannot be relabeled recorded-fill accounting")
    if mode in {"observed_intent_execution","policy_replay"} and request.order_bundle is None:
        raise EvidenceError("order runtime evidence required")
    if mode == "policy_replay" and (not witness.policy_rerun or not result.metadata.get("callback_invocations",0)):
        raise EvidenceError("fresh policy callbacks required, not a captured static command tape")
    native,events = result.native,[]
    orders = native.order_execution if request.order_bundle is not None else None
    if orders is not None:
        if request.order_bundle.definition_events:
            raise EvidenceError("effective definition revisions need explicit per-report unit mapping; initial-unit projection rejected")
        if not orders.reports_available:
            raise EvidenceError("audit order reports required; score output is not a fill history")
        definitions = {d.symbol:d for d in request.order_bundle.instruments}
        fee_rows = {}
        for key,currency,count in zip(orders.report_fee_report_ids,orders.report_fee_currencies,orders.report_fee_counts,strict=True):
            fee_rows.setdefault(int(key),[]).append((int(currency),int(count)))
        codes = dict(next(values for name,values in orders.enum_schema if name=="report_kind"))
        for ids,keys,keys_valid,times,kind,side,side_valid,delta,ticks,price_valid in zip(
            orders.report_ids.reshape(-1,6),orders.report_keys.reshape(-1,2),orders.report_keys_valid.reshape(-1,2),orders.report_times.reshape(-1,3),
            orders.report_codes.reshape(-1,2),orders.report_sides,orders.report_sides_valid,
            orders.report_fill_delta_lots,orders.report_fill_price_ticks,orders.report_fill_price_valid,strict=True):
            symbol = int(keys[0])
            definition = definitions.get(symbol) if keys_valid[0] else None
            quantity = float(Decimal(int(delta))*Decimal(definition.quantity_quantum))*int(side) if definition is not None and side_valid else None
            price = float(Decimal(int(ticks))*Decimal(definition.price_quantum)) if definition is not None and price_valid else None
            fees = fee_rows.get(int(ids[0]),[])
            fee = (sum(float(Decimal(n)*Decimal(request.currencies[c].quantum)) for c,n in fees)
                   if all(c==request.reporting_currency for c,_ in fees) else None)
            row = {k:None for k in MEASURES}
            row.update(event_id="report:"+str(int(ids[0])),instrument_id=str(symbol),quantity_unit="native_instrument_quantity",
                economic_at_ns=int(times[0]),available_at_ns=max(int(times[1]),int(times[2])),
                quantity=quantity,fill_price=price,fee=fee,decision=codes.get(int(kind[0]),"UNKNOWN_NATIVE_REPORT_KIND"))
            events.append(row)
    terminal = {k:None for k in MEASURES}
    terminal.update(event_id="terminal_native_nav",instrument_id="account",quantity_unit="NOT_APPLICABLE",
        economic_at_ns=request.as_of,available_at_ns=request.as_of,decision=None,nav=float(result.nav))
    events.append(terminal)
    return ExecutionEvidence.from_dict(dict(schema="quantbt.apf_execution_evidence.v1",kind=mode,bindings=bindings,
        available_at_ns=request.as_of,events=events,source_revisions=source_revisions,reconciliation="RECONCILED",
        artifact_refs=[*artifact_refs,"financial_request_sha256:"+witness.request_digest],observation_status="modeled_control"))
