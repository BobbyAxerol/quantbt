"""Project the original V4 owned-spot cash population into RI Quick."""

from fractions import Fraction
import re

from quantbt.contracts import ContractError
from quantbt.core.financial_action import FinancialActionBindingV1, _financial_action_context
from quantbt.core.financial_action_partition import OWNED_SPOT_CASH_RULE_V1, partitioned_action_metrics
from quantbt.core.financial_action_plan import FinancialActionPlanV4
from quantbt.core.financial_execution_binding import FinancialExecutedBindingV1
from quantbt.core.financial_outcomes import _amount
from quantbt.core.financial_shared_package_cash import _order_reports
from quantbt.core.financial_stream_binding import FinancialExecutedBindingV2
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.metrics.report_contracts import ReportingContractV1
from quantbt.metrics.reporting.action_lifecycle import ActionCompletionV1
from quantbt.metrics.reporting.amounts import sum_amounts

from .apf.errors import EvidenceError
from .apf.normalization_inputs import validate_points


_POSTED_FEES = "AUDITED_NATIVE_POSTINGS_INDEPENDENT_OF_CLIENT_RECEIPT"
_QUANTUM = re.compile(r"[1-9][0-9]{0,39}(?:/[1-9][0-9]{0,39})?")


def native_closed_action(result, *, manifest, points, reporting, original_stream_requests=None):
    """Read signed amounts and membership from the original outcome owner."""
    binding = result.metadata.get("financial_action_binding_v1")
    if type(binding) is not FinancialActionBindingV1 or type(binding.plan) is not FinancialActionPlanV4:
        raise EvidenceError("original audited V4 owned-spot package result required")
    plan, executed = binding.plan, binding.executed
    if type(executed) is FinancialExecutedBindingV1:
        if original_stream_requests is not None:
            raise EvidenceError("original stream requests require an exact V2 owned-spot result")
    elif type(executed) is FinancialExecutedBindingV2 and original_stream_requests is not None:
        try:
            executed.request.validate_request_chain(original_stream_requests)
        except (ContractError, OutcomeInvalid, OutcomeUnavailable) as error:
            raise EvidenceError(f"owned-spot V2 original request chain refused: {error}") from error
    else:
        raise EvidenceError("original audited V4 owned-spot package result required")
    original = executed.request
    manifest_scope = manifest["scope"]
    economics = manifest["economics"]
    currency = f"currency:{plan.reporting_currency}"
    account = reporting.account
    start, end = original.opening_ns, original.closing_ns
    if (len(plan.accounts) != 1 or manifest_scope["attribution"] != "ACCOUNT_ONLY"
            or manifest_scope["members"] != [str(plan.accounts[0])]
            or manifest["reconciliation"] != "RECONCILED"
            or economics["execution_profile"] != OWNED_SPOT_CASH_RULE_V1
            or (economics["capital_basis"], economics["valuation_basis"])
            != ("FULL_ACCOUNT", "FULL_ECONOMIC_NAV")
            or (economics["native_currency"], economics["risk_numeraire"]) != (currency, currency)
            or (manifest["clock"]["start_ns"], manifest["clock"]["end_ns"]) != (start, end)
            or (account.scope, account.currency, account.baseline_time_ns, account.scope_end_ns)
            != ("full", currency, start, end)
            or not any(row["kind"] == "fill" and row["revision"] == reporting.result_identity
                       for row in manifest["source_revisions"])):
        raise EvidenceError("owned-spot cash scope, currency, cutoff or source revision mismatch")

    try:
        binding, pages = _financial_action_context(result)
        if pages.rows("account.capital_flows"):
            raise EvidenceError("owned-spot cash requires the authoritative no-flow account")
        group = partitioned_action_metrics(result, binding, pages,
                                           history=result.metadata.get("financial_action_history_v1"))
    except (OutcomeInvalid, OutcomeUnavailable) as error:
        raise EvidenceError(str(error)) from error
    source = group["source"]
    native_contract = ReportingContractV1.from_metadata(group["contract"])
    if (source["schema"] != "quantbt.financial-action-source.v6"
            or source["net_pnl_authority"] != OWNED_SPOT_CASH_RULE_V1
            or source["plan_identity"] != plan.identity or source["request_identity"] != original.identity
            or source["audit_identity"] != economics["flow_attestation"]
            or group["result_identity"] != group["source_identity"]
            or group["result_identity"] != reporting.result_identity
            or (native_contract.scope, native_contract.currency, native_contract.baseline_time_ns,
                native_contract.scope_end_ns, native_contract.baseline_equity)
            != ("full", currency, start, end, account.baseline_equity)):
        raise EvidenceError("owned-spot cash differs from the reviewed result, audit or reporting baseline")
    validate_points(points, manifest)
    if (len(points) != 2
            or (points[0]["time_ns"], points[0]["equity"], points[0]["status"])
            != (start, native_contract.baseline_equity, "VALID")
            or (points[-1]["time_ns"], points[-1]["equity"], points[-1]["status"])
            != (end, result.nav, "VALID")
            or any(point["available_at_ns"] > manifest["clock"]["available_at_ns"] for point in points)):
        raise EvidenceError("owned-spot cash account endpoints differ from the reviewed valuation")

    members = _members(result, plan, source, pages)
    retention = dict(
        authority=source["net_pnl_authority"], request_identity=executed.request.identity,
        execution_identity=executed.result_identity, audit_identity=source["audit_identity"],
        plan_identity=source["plan_identity"], observation_cutoff_ns=end,
        denomination=currency, quantum=source["currency_quantums"][plan.reporting_currency],
        posted_fee_basis=_POSTED_FEES, members=members,
    )
    return group, retention


def _members(result, plan, source, pages):
    headers = pages.rows("package.headers")
    packages = {row["package_id"]: row for row in headers}
    expected = [(item.action_id, item.package_id, list(item.accounts)) for item in plan.actions]
    actions = source["actions"]
    if ([(row["action_id"], row["package_id"], row["accounts"]) for row in actions] != expected
            or len(packages) != len(headers)
            or set(packages) != {item.package_id for item in plan.actions}):
        raise EvidenceError("owned-spot cash membership differs from the original package plan")
    nodes = {row["package_row"]: [] for row in headers}
    for row in pages.rows("package.nodes"):
        nodes[row["package_row"]].append(dict(node_id=row["node_id"], disposition=row["disposition"],
                                           known_at_ns=row["last_at"]))
    orders = {row["id"]: row["package_row"] for row in pages.rows("package.orders")}
    reports = _order_reports(result.native.order_execution, orders)
    received = {row["id"] for row in pages.rows("package.received_reports")}
    operations = {row["operation_id"]: row for row in pages.rows("account.operations") if row["kind"] == "SpotFill"}
    fills = {row["package_row"]: [] for row in headers}
    for link in pages.rows("carry.execution_links"):
        operation = operations.get(link["operation_id"])
        if operation is not None and link["report_id"] in received:
            fills[orders[link["order_id"]]].append(dict(
                operation_id=link["operation_id"], order_id=link["order_id"], report_id=link["report_id"],
                economic_at_ns=operation["economic_at"], available_at_ns=operation["available_at"],
                received_at_ns=reports[link["report_id"]][2]["received_at"],
            ))
    reporting = plan.reporting_currency
    return [
        dict(
            action_id=row["action_id"], package_id=row["package_id"], accounts=row["accounts"],
            completion=row["completion"], terminal_fill_receipt=row["terminal_fill_receipt"],
            posted_fee_count=row["native_fee_counts"][reporting],
            reporting_net_count=row["reporting_net_count"],
            actor_at_ns=packages[row["package_id"]]["actor_at"],
            nodes=nodes[packages[row["package_id"]]["package_row"]],
            received_fills=fills[packages[row["package_id"]]["package_row"]],
        )
        for row in actions
    ]


def native_cash_matches(group, manifest):
    """Check scope and structure in an independently registered archive."""
    try:
        evidence = group["original_native_cash"]
        economics, scope, clock = manifest["economics"], manifest["scope"], manifest["clock"]
        result_id, cutoff = group["result_identity"], clock["end_ns"]
        if (evidence["authority"] != OWNED_SPOT_CASH_RULE_V1
                or economics["execution_profile"] != OWNED_SPOT_CASH_RULE_V1
                or economics["flow_attestation"] != evidence["audit_identity"]
                or evidence["denomination"] != economics["native_currency"]
                or evidence["observation_cutoff_ns"] != cutoff or group["source_identity"] != result_id
                or evidence["posted_fee_basis"] != _POSTED_FEES
                or type(evidence["quantum"]) is not str or _QUANTUM.fullmatch(evidence["quantum"]) is None
                or not any(row["kind"] == "fill" and row["revision"] == result_id
                           for row in manifest["source_revisions"])):
            return False
        members = evidence["members"]
        if (type(members) is not list or not members or len(scope["members"]) != 1
                or len({row["package_id"] for row in members}) != len(members)
                or len({row["action_id"] for row in members}) != len(members)
                or any(metric["coverage"]["retained_rows"] != len(members) for metric in group["metrics"])):
            return False
        if not all(_member_matches(row, evidence, scope["members"], result_id, cutoff) for row in members):
            return False
        metrics = {row["metric_id"]: row["value"] for row in group["metrics"]}
        closed = [row for row in members if row["reporting_net_count"] is not None]
        quantum = Fraction(evidence["quantum"])
        if str(quantum) != evidence["quantum"]:
            return False
        expected = {
            "closed_count": len(closed),
            "open_at_observation_end_count": len(members) - len(closed),
            "net_pnl": sum_amounts([_amount(row["reporting_net_count"], quantum) for row in closed]),
            "allocated_fee": sum_amounts([_amount(row["posted_fee_count"], quantum) for row in closed]),
        }
        return all(metrics["reporting.closed_action." + key] == value for key, value in expected.items())
    except (KeyError, TypeError, ValueError, ZeroDivisionError, OutcomeInvalid, OutcomeUnavailable):
        return False


def _member_matches(row, evidence, accounts, result_id, cutoff):
    completion = ActionCompletionV1.from_metadata(row["completion"])
    net = row["reporting_net_count"]
    closed = completion.status == "closed"
    receipt = row["terminal_fill_receipt"]
    if (set(row) != {"action_id", "package_id", "accounts", "completion", "terminal_fill_receipt",
                     "posted_fee_count", "reporting_net_count", "actor_at_ns", "nodes", "received_fills"}
            or type(row["package_id"]) is not int or [str(item) for item in row["accounts"]] != accounts
            or (completion.action_id, completion.source_identity, completion.result_identity,
                completion.request_identity, completion.observed_at_ns, completion.available_at_ns,
                completion.membership_complete) != (row["action_id"], result_id, result_id,
                evidence["request_identity"], cutoff, cutoff, True)
            or type(row["posted_fee_count"]) is not int
            or (closed and (type(net) is not int
                           or tuple(receipt) != (completion.terminal_at_ns, completion.terminal_sequence)))
            or (not closed and (net is not None or receipt is not None))):
        return False
    clocks = [row["actor_at_ns"]]
    for node in row["nodes"]:
        if set(node) != {"node_id", "disposition", "known_at_ns"}:
            return False
        clocks.append(node["known_at_ns"])
    fills = row["received_fills"]
    return (all(value is None or type(value) is int and value <= cutoff for value in clocks)
            and len({fill["report_id"] for fill in fills}) == len(fills)
            and all(set(fill) == {"operation_id", "order_id", "report_id", "economic_at_ns",
                                  "available_at_ns", "received_at_ns"}
                    and all(type(value) is int for value in fill.values())
                    and fill["economic_at_ns"] <= fill["available_at_ns"] <= fill["received_at_ns"] <= cutoff
                    for fill in fills)
            and (not closed or (completion.terminal_at_ns, completion.terminal_sequence)
                 == max((fill["received_at_ns"], fill["report_id"]) for fill in fills)))
