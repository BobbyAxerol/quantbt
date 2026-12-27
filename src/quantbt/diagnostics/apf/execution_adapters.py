"""Cold projection of retained native facts; no execution or invented NAV path."""
from collections import defaultdict
from decimal import Decimal
from dataclasses import asdict
from quantbt.mode5.diagnostics.identity import digest

from .bridge import ExecutionEvidence, MEASURES
from .errors import EvidenceError
from .execution_capture import FinancialExecutionWitness


def _hedge_order_fills(result):
    from quantbt.core.financial_outcome_pages import collect_bound_hedge_audit_pages
    from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

    try:
        pages = collect_bound_hedge_audit_pages(result)
    except (OutcomeInvalid, OutcomeUnavailable) as error:
        raise EvidenceError(str(error)) from error
    operations = {row["operation_id"]: row for row in pages.rows("account.operations")
                  if row["kind"] == "PositionFillBySide" and row["parent_row"] is None}
    postings = {row["operation_id"]: row for row in pages.rows("account.position_postings")}
    fees = defaultdict(list)
    for row in pages.rows("account.fees"):
        fees[row["operation_row"]].append((row["currency"], row["count"]))
    fills = {}
    linked = set()
    for row in pages.rows("carry.execution_links"):
        identity = row["operation_id"]
        if identity not in operations:
            continue
        operation = operations[identity]
        posting = postings.get(identity)
        report = row["report_id"]
        if (report in fills or identity in linked or posting is None
                or any(posting.get(key) != operation[key] for key in (
                    "account", "instrument", "position_side", "source_event_id",
                    "economic_at", "available_at",
                ))
                or posting["after_lots"] - posting["before_lots"] != operation["lots"]):
            raise EvidenceError("ambiguous native hedge report/posting identity")
        fills[report] = row["order_id"], operation, sorted(fees[operation["row"]])
        linked.add(identity)
    if linked != operations.keys():
        raise EvidenceError("native hedge fill lacks an exact order report link")
    return fills


def financial_execution_evidence(witness, *, bindings, mode, source_revisions, artifact_refs, currency_names):
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    from quantbt.core.financial_replay import FinancialReplayRequest
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.financial_hedge import CAPABILITY as HEDGE_CAPABILITY
    if not isinstance(witness,FinancialExecutionWitness):
        raise TypeError("captured request/result witness required, not a free result/request pair")
    result,captured = witness.result,witness.request
    request = captured.financial if type(captured) is FinancialExecutionRequestV1 else captured
    if not isinstance(result,NativeFinancialReplayResult) or not isinstance(request,FinancialReplayRequest) or digest(asdict(captured)) != witness.request_digest:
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
    hedge = HEDGE_CAPABILITY in result.metadata.get("financial_transport_capabilities", ())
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
        hedge_fills = _hedge_order_fills(result) if hedge else {}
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
            report_kind = codes.get(int(kind[0]),"UNKNOWN_NATIVE_REPORT_KIND")
            row = {k:None for k in MEASURES}
            row.update(event_id="report:"+str(int(ids[0])),instrument_id=str(symbol),quantity_unit="native_instrument_quantity",
                economic_at_ns=int(times[0]),available_at_ns=max(int(times[1]),int(times[2])),
                quantity=quantity,fill_price=price,fee=fee,decision=report_kind)
            if hedge and report_kind == "Filled":
                linked = hedge_fills.pop(int(ids[0]), None)
                if linked is None:
                    raise EvidenceError("hedge order fill lacks its native position posting")
                order, operation, committed_fees = linked
                if (definition is None or order != int(ids[1])
                        or operation["instrument"] != definition.instrument
                        or not keys_valid[1] or operation["account"] != int(keys[1])
                        or not side_valid or not price_valid
                        or operation["lots"] != int(delta) * int(side)
                        or operation["economic_at"] != int(times[0])
                        or operation["available_at"] != int(times[1])
                        or sorted(fees) != committed_fees
                        or Decimal(operation["price"]) != Decimal(int(ticks)) * Decimal(definition.price_quantum)):
                    raise EvidenceError("hedge position posting differs from its native fill report")
                row["position_side"] = operation["position_side"]
            if row["available_at_ns"] > request.as_of:
                continue
            events.append(row)
        if hedge_fills:
            raise EvidenceError("native hedge position postings include unseen fill reports")
    terminal = {k:None for k in MEASURES}
    terminal.update(event_id="terminal_native_nav",instrument_id="account",quantity_unit="NOT_APPLICABLE",
        economic_at_ns=request.as_of,available_at_ns=request.as_of,decision=None,
        nav=None if result.nav is None else float(result.nav))
    events.append(terminal)
    return ExecutionEvidence.from_dict(dict(schema="quantbt.apf_execution_evidence.v1",kind=mode,bindings=bindings,
        available_at_ns=request.as_of,events=events,source_revisions=source_revisions,
        reconciliation="UNKNOWN" if result.nav is None else "RECONCILED",
        artifact_refs=[*artifact_refs,"financial_request_sha256:"+witness.request_digest],observation_status="modeled_control"))
