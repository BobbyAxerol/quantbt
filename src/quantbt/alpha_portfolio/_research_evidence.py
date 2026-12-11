"""Project the original MAC account into existing APF evidence contracts."""

from math import isclose

from ..backends.financial_observations import financial_observation_identity
from ..backends.financial_replay_adapter import NativeFinancialReplayResult
from ..contracts.numeric import DecimalQuantumV1
from ..core.financial_execution_binding import FinancialRequestBindingV1, executed_financial_binding
from ..core.financial_stream_binding import FinancialExecutedBindingV2
from ..diagnostics.apf.contracts import EvidenceBundle, EvidenceManifest
from ..diagnostics.apf.errors import EvidenceError
from ..metrics.financial_fixed_valuation import _require_observation_source
from ._result import AlphaPortfolioResult, _audit_rows
from .spec import AlphaPortfolioSpec


def _account(result):
    if type(result) is not AlphaPortfolioResult or type(result.native_result) is not NativeFinancialReplayResult:
        raise TypeError("original joint AlphaPortfolioResult required")
    native = result.account(result.physical_account)
    binding = executed_financial_binding(native.metadata)
    if type(binding) is not FinancialExecutedBindingV2:
        raise EvidenceError("completed native execution must match the joint run manifest")
    request = binding.request
    prepared = FinancialRequestBindingV1(
        request_identity=request.request_identity, transport_identity=request.transport_identity,
        opening_ns=request.opening_ns, closing_ns=request.closing_ns, profile_revision=request.profile_revision,
    )
    if not request.to_metadata()["finalized"] or prepared.identity != result.manifest.financial_binding_sha256:
        raise EvidenceError("completed native execution must match the joint run manifest")
    binding.validate_native(native.native)
    if native.native.status not in ("COMPLETE", "UNPRICEABLE"):
        raise EvidenceError("completed native account required")
    _require_observation_source(native, binding)
    history = native.observation_history
    if not history.complete or history.validate_native_schema() < 2:
        raise EvidenceError("complete native account observations required")
    return native, history, binding


def account_observation_digest(result: AlphaPortfolioResult) -> str:
    """Return the source revision for an APF manifest, bound to actual observations."""
    _, history, binding = _account(result)
    return financial_observation_identity(history, binding.result_identity)


def _account_marks(buffers, account):
    offsets = buffers["account_offsets"]
    if any(int(high - low) != 1 for low, high in zip(offsets[:-1], offsets[1:], strict=True)):
        raise EvidenceError("observation roster differs from the sole MAC account")
    if any(int(item) != account for item in buffers["account_ids"]):
        raise EvidenceError("observation scope differs from the bound physical account")
    return tuple(float(value) if valid else None for value, valid in zip(
        buffers["account_nav"], buffers["account_valid"], strict=True,
    ))


def _account_receipts(native, buffers):
    """Associate client account receipts with the actual observed posting event."""
    execution = native.native.order_execution
    reports = execution.account_report_ids.reshape(-1, 2)
    times = execution.account_report_times.reshape(-1, 3)
    offsets = execution.account_operation_ptr
    operations = execution.account_operation_ids
    delivered = execution.account_report_delivered
    if len(offsets) != len(reports) + 1 or offsets[0] != 0 or offsets[-1] != len(operations):
        raise EvidenceError("native account report operation membership is incomplete")
    observations = {}
    for index, (kind, identity, clock) in enumerate(zip(
        buffers["kinds"], buffers["identities"], buffers["clocks"], strict=True,
    )):
        if kind in (1, 3):
            key = int(identity[0]), int(clock[1]), int(clock[2])
            observations[key] = None if key in observations else index
    seen = set()
    receipts = {}
    for row, ((report, source), (economic, available, received), done) in enumerate(zip(
        reports, times, delivered, strict=True,
    )):
        report_id, source_id, economic_at, available_at, received_at = map(
            int, (report, source, economic, available, received),
        )
        index = observations.get((source_id, economic_at, available_at))
        low, high = map(int, offsets[row:row + 2])
        if (report_id in seen or index is None or not done or received_at < available_at
                or not 0 <= low < high <= len(operations)):
            raise EvidenceError("account report lacks a distinct delivered receipt and posting clock")
        seen.add(report_id)
        receipts.setdefault(index, []).append((received_at, tuple(map(int, operations[low:high]))))
    return receipts


def _fill_receipt_clocks(native, end):
    orders = native.native.order_execution
    if orders is None:
        raise EvidenceError("joint evidence requires original native order reports")
    codes = dict(next(values for name, values in orders.enum_schema if name == "report_kind"))
    clocks = []
    for (kind, _), (economic, available, received) in zip(
        orders.report_codes.reshape(-1, 2), orders.report_times.reshape(-1, 3), strict=True,
    ):
        if codes[int(kind)] not in ("Filled", "Corrected"):
            continue
        if not int(economic) <= int(available) <= int(received) <= end:
            raise EvidenceError("joint valuation requires a fill receipt within the completed horizon")
        clocks.append((int(available), int(received)))
    return iter(sorted(clocks))


def _cashflows(native, buffers, marks, ready, receipts, spec, data, observation_id, account):
    rows = tuple(_audit_rows(native, "account.capital_flows"))
    counts = tuple(map(int, buffers["flow_counts"]))
    before = [index for index, kind in enumerate(buffers["kinds"]) if kind == 2]
    after = [index for index, kind in enumerate(buffers["kinds"]) if kind == 3]
    increments = [index for index in range(1, len(counts)) if counts[index] != counts[index - 1]]
    if (counts[0] != 0 or counts[-1] != len(rows) or len(before) != len(rows)
            or after != increments or after != [index + 1 for index in before]):
        raise EvidenceError("native flow ledger requires one exact pre/post valuation per capital posting")
    economics = data["economics"]
    if not rows:
        if economics["flow_contract"] != "ATTESTED_NONE" or economics["flow_attestation"] != observation_id:
            raise EvidenceError("no-flow attestation must bind the complete native observation revision")
        return []
    if economics["flow_contract"] != "EXPLICIT_EVENTS":
        raise EvidenceError("native capital postings require an explicit flow contract")
    refs = [row for row in data["source_revisions"] if row["kind"] == "flow" and row["revision"] == observation_id]
    if len(refs) != 1:
        raise EvidenceError("one flow source revision must identify the native observations")
    source_id = refs[0]["source_id"]
    operations = {row["operation_id"]: row for row in _audit_rows(native, "account.operations")
                  if row["kind"] == "Capital" and row["parent_row"] is None}
    if len(operations) != len(rows) or set(operations) != {row["operation_id"] for row in rows}:
        raise EvidenceError("every native flow must match exactly one original Capital operation")
    root_rows = {row["row"] for row in operations.values()}
    fees = {}
    for fee in _audit_rows(native, "account.fees"):
        key = fee["operation_row"]
        if key in root_rows:
            if fee["currency"] != 0:
                raise EvidenceError("capital fees must be in the sole quote wallet")
            fees[key] = fees.get(key, 0) + fee["count"]

    scope = data["scope"]["scope_id"]
    external = "external:investor" if scope != "external:investor" else "external:capital"
    quantum = DecimalQuantumV1(spec.accounts[0].cash_quantum)
    flows = []
    for ordinal, (index, row) in enumerate(zip(before, rows, strict=True)):
        post = index + 1
        operation_id = row["operation_id"]
        operation = operations[operation_id]
        clock = tuple(map(int, buffers["clocks"][index]))
        identity = tuple(map(int, buffers["identities"][index]))
        if (counts[index:post + 1] != (ordinal, ordinal + 1) or identity[0] != operation_id
                or identity != tuple(map(int, buffers["identities"][post]))
                or clock != tuple(map(int, buffers["clocks"][post]))
                or clock[1:3] != (operation["economic_at"], operation["available_at"])
                or any(row[key] != operation[key] for key in ("economic_at", "from", "to", "currency", "count"))
                or operation["revision"] != 0):
            raise EvidenceError("native capital posting identity or pre/post clock differs from its audit row")
        reports = receipts.get(post, ())
        if len(reports) != 1 or reports[0][1] != (operation_id,):
            raise EvidenceError("native capital posting requires its exact client account receipt")
        endpoints = row["from"], row["to"]
        if row["currency"] != 0 or row["count"] <= 0 or endpoints not in ((None, account), (account, None)):
            raise EvidenceError("only external flows in the sole quote wallet are qualified")
        incoming = endpoints[0] is None
        quantity = float(quantum.amount(row["count"]))
        pre, after_value = marks[index], marks[post]
        signed = quantity if incoming else -quantity
        fee = float(quantum.amount(fees.get(operation["row"], 0)))
        if pre is None or after_value is None or not isclose(after_value, pre + signed - fee, rel_tol=1e-12, abs_tol=0.):
            raise EvidenceError("native pre/post valuations must reconcile the external principal and fees")
        # The native Capital operation books the sole quote principal first
        # and applies its attached fees second, under the same posting receipt.
        # Their exact intervening NAV follows from that booked quote principal.
        principal_nav = pre + signed
        flows.append(dict(flow_id=str(operation_id), time_ns=clock[0], sequence=2 * post - 1,
                          available_at_ns=ready[post], kind="DEPOSIT" if incoming else "WITHDRAWAL",
                          from_scope=external if incoming else scope, to_scope=scope if incoming else external,
                          quantity=quantity, currency=spec.reporting_currency, pre_equity=pre,
                          post_equity=principal_nav if fee else after_value,
                          legs=[], source_id=source_id, revision=observation_id))
        if fee:
            counterparty = "external:fee" if scope != "external:fee" else "external:cost"
            source, target = (scope, counterparty) if fee > 0 else (counterparty, scope)
            flows.append(dict(flow_id=f"{operation_id}-fee", time_ns=clock[0], sequence=2 * post,
                              available_at_ns=ready[post], kind="FEE", from_scope=source, to_scope=target,
                              quantity=abs(fee), currency=spec.reporting_currency, pre_equity=principal_nav,
                              post_equity=after_value, legs=[], source_id=source_id, revision=observation_id))
    return flows


def account_evidence(result: AlphaPortfolioResult, *, spec: AlphaPortfolioSpec,
                     manifest: EvidenceManifest) -> EvidenceBundle:
    """Bind retained full account marks and actual investor flows to an APF template.

    The manifest supplies the research role and publication clock. Only native
    opening, declared grid and closing marks enter the period endpoint series.
    External flow boundaries retain native order and full pre/post account NAV.
    Internal claims and gross exposure have no evidence table on this route.
    """
    if type(spec) is not AlphaPortfolioSpec or type(manifest) is not EvidenceManifest:
        raise TypeError("exact MAC spec and APF evidence manifest required")
    native, history, binding = _account(result)
    account = spec.accounts[0]
    data = manifest.record.data
    scope, economics = data["scope"], data["economics"]
    if (spec.fingerprint != result.manifest.spec_sha256 or account.cash_quantum != result.cash_quantum
            or manifest.key.run_id != result.manifest.run_sha256
            or (scope["scope_id"], scope["kind"], scope["attribution"]) != (account.id, "ACCOUNT", "ACCOUNT_ONLY")
            or not set(scope["members"]) <= {account.id}
            or (economics["native_currency"], economics["risk_numeraire"]) != (account.currency, account.currency)
            or (economics["capital_basis"], economics["valuation_basis"]) != ("FULL_ACCOUNT", "FULL_ECONOMIC_NAV")
            or (data["stage"], data["observation_status"], data["status"], data["reconciliation"])
            != ("research", "modeled", "COMMITTED", "RECONCILED")):
        raise EvidenceError("APF manifest must match the actual quote account, run and modeled evidence scope")
    observation_id = financial_observation_identity(history, binding.result_identity)
    if not any(row["kind"] == "valuation" and row["revision"] == observation_id for row in data["source_revisions"]):
        raise EvidenceError("valuation source revision must identify the native observations")

    buffers = history.buffers
    kinds, clocks = buffers["kinds"], buffers["clocks"]
    if not any(kinds == 1):
        raise EvidenceError("a retained native event clock witness is required for account research")
    start, end = int(clocks[0, 0]), int(clocks[-1, 0])
    clock = data["clock"]
    if (kinds[0] != 0 or kinds[-1] != 5 or (start, end) != (binding.request.opening_ns, binding.request.closing_ns)
            or (clock["start_ns"], clock["end_ns"], clock["watermark_ns"]) != (start, end, end)):
        raise EvidenceError("APF coverage must match the complete native observation boundaries")
    marks = _account_marks(buffers, result.physical_account)
    receipts = _account_receipts(native, buffers)
    available = start
    fills = _fill_receipt_clocks(native, end)
    next_fill = next(fills, None)
    ready = []
    points = {}
    for index, (kind, (sampled, _, _, received)) in enumerate(zip(kinds, clocks, strict=True)):
        at = int(sampled)
        available = max((available, at, int(received), *(rx for rx, _ in receipts.get(index, ()))))
        if kind != 0:
            while next_fill is not None and next_fill[0] <= at:
                available = max(available, next_fill[1])
                next_fill = next(fills, None)
        ready.append(available)
        if kind not in (0, 4, 5) or at == start and index != 0:
            continue
        value = marks[index]
        points[at] = dict(time_ns=at, sequence=2 * index, available_at_ns=available, equity=value,
                          status="VALID" if value is not None else "UNVALUED", segment_id="native-account",
                          active_exposure=None, event_refs=[f"native-observation:{observation_id}:{index}"])
    if clock["available_at_ns"] < ready[-1]:
        raise EvidenceError("evidence publication precedes required native receipt availability")
    flows = _cashflows(native, buffers, marks, ready, receipts, spec, data, observation_id, result.physical_account)
    if flows and (flows[0]["time_ns"], flows[0]["sequence"]) <= (start, points[start]["sequence"]):
        raise EvidenceError("native capital flow precedes the authoritative opening mark")
    return EvidenceBundle.from_frames(manifest, economic_path=list(points.values()), cashflows=flows)
