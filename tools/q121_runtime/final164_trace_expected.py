"""Independent frozen-input U07 graph; no actual packet or projection imports.

The specification extends the prior input-authored literal with full report
masks and quantities under the Rust lifecycle/last-command contracts. Report
IDs follow the declared serial allocator; internal dispatch IDs are not guessed.
"""
from fractions import Fraction

from .final164_trace_schema import Event, Field, REASON, RISK_FIELDS


def expected_u07():
    """Freeze the bounded graph without accepting or reading any actual output."""
    graph = []

    def add(key, stream, index, at, cause, fields):
        graph.append(Event(key, stream, index, at, cause, tuple(fields)))

    def clocks(at, received=True):
        return [Field(k, at, "ns") for k in (
            ("economic_at", "available_at", "received_at") if received else
            ("economic_at", "available_at"))]

    def report(i, at, order, command, kind, quantities, watermark=0):
        fill = kind == 3
        ids = (i + 1, order, order, command, 1, watermark)
        fields = clocks(at)
        for name, value, valid in zip(("report_id", "order_id", "task_id", "command_id",
                "revision_id", "execution_detail_watermark"), ids,
                (True, True, True, True, True, bool(watermark)), strict=True):
            fields.extend((Field(name, value, "id"), Field(name + ".valid", valid, "bool")))
        for name, value, unit, valid in (
            ("symbol", 0, "symbol_id", True), ("account", 0, "account_id", True),
            ("report_kind", kind, "report_kind_code", True),
            ("liquidity_role", int(fill), "liquidity_role_code", fill),
            ("side", 1, "signed_side", True),
        ):
            fields.extend((Field(name, value, unit), Field(name + ".valid", valid, "bool")))
        for name, value in zip(("accepted_count", "filled_count", "working_count",
                "terminal_unfilled_count", "actual_fill_lots"), quantities, strict=True):
            fields.extend((Field(name, value, "lots"), Field(name + ".valid", True, "bool")))
        fields.extend((Field("fill_delta_lots", int(fill), "lots"),
            Field("fill_price_ticks", 100 if fill else 0, "price_ticks (quantum 1 quote/base)"),
            Field("fill_price_ticks.valid", fill, "bool"),
            Field("reason", REASON if kind in (2, 7) else None, "reason"),
            Field("fee_report_ids", (4,) if fill else (), "id_join"),
            Field("fee_currencies", (0,) if fill else (), "currency_id"),
            Field("fee_counts", (100,) if fill else (), "native_counts[0.01]")))
        add("report:" + str(i + 1), "reports", i, at,
            {1: "W place input 710", 2: "X nonempty package starts at 2",
             3: "TOTAL-3 amend input 711", 5: "opportunity input 712; last command remains 10001",
             7: "opportunity input 713 after profile update 701"}[at], fields)

    def posting(i, at, operation, bucket, before, after):
        add("posting:" + str(i), "postings", i, at,
            ("W reservation", "release W before fill", "one W fill fee",
             "reserve W remaining lot", "cancel W remainder")[operation],
            clocks(at, False) + [Field("operation_index", operation, "relative_operation"),
                Field("source_matches_operation", True, "id_join"),
                Field("account", 0, "account_id"), Field("currency", 0, "currency_id"),
                Field("bucket", bucket, "wallet_bucket_code"),
                Field("before_count", before, "native_counts[0.01]"),
                Field("after_count", after, "native_counts[0.01]")])

    def checkpoint(i, at, kind):
        lots = int(at >= 5)
        reserve = 200 if 1 <= at < 5 else 100 if 5 <= at < 7 else 0
        cash = 2500 - 100 * lots - reserve
        add("history:checkpoint:" + str(at), "checkpoints", i, at, "frozen observation plan",
            [Field("sampled_at", at, "ns"), *clocks(at), Field("kind", kind, "snapshot_kind_code"),
             Field("identity", (0, 0, 0), "boundary_ids"), Field("valid", True, "bool"),
             Field("issues", (), "issues"), Field("flow_counts", 0, "capital_flow_count"),
             Field("wallet_keys", ((0, 0),), "(account_id, currency_id)"),
             Field("wallet_counts", ((cash, reserve, 0, 0, 0, 0, 0),), "native_counts[0.01]"),
             Field("position_keys", ((0, 0),) if lots else (), "(account_id, instrument_id)"),
             Field("position_lots", (1,) if lots else (), "lots"),
             Field("position_basis", (100.,) if lots else (), "quote/base", True),
             Field("position_value", (0.,) if lots else (), "reporting_currency", True),
             Field("position_valid", (True,) if lots else (), "bool"),
             Field("account_ids", (0,), "account_id"), Field("account_valid", (True,), "bool"),
             Field("nav", Fraction(2500 - 100 * lots, 100), "reporting_currency", True),
             Field("account_nav", (25. - lots,), "reporting_currency", True),
             Field("price_keys", ((0, 0), (1, 0)), "(price_kind, key)"),
             Field("price_clocks", ((0, 0, 100), (0, 0, 100)), "(economic_ns, available_ns, max_age_ns)"),
             Field("price_values", (1., 100.), "FX; quote/base", True),
             Field("price_revisions", (0, 0), "revision_id")])

    checkpoint(0, 0, 0)
    posting(0, 1, 0, 0, 2500, 2300)
    posting(1, 1, 0, 1, 0, 200)
    report(0, 1, 10000, 10000, 1, (2, 0, 2, 0, 0))
    checkpoint(1, 1, 4)
    # Rejected submission retains its original one-lot terminal remainder,
    # without ever acquiring accepted or working demand (lifecycle_v1 law).
    report(1, 2, 200000, 200000, 2, (0, 0, 0, 1, 0))
    checkpoint(2, 2, 4)
    report(2, 3, 10000, 10001, 2, (2, 0, 2, 0, 0))
    checkpoint(3, 3, 4)
    checkpoint(4, 4, 4)
    # Release journals debit the reserved bucket before crediting available
    # (native_currency/operations.rs K::Release); do not sort actual rows.
    posting(2, 5, 1, 1, 200, 0)
    posting(3, 5, 1, 0, 2300, 2500)
    posting(4, 5, 2, 0, 2500, 2400)
    add("position:fill", "positions", 0, 5, "opportunity 712; join to fee operation 2",
        clocks(5, False) + [Field("operation_index", 2, "relative_operation"),
            Field("source_matches_operation", True, "id_join"),
            Field("account", 0, "account_id"), Field("instrument", 0, "instrument_id"),
            Field("before_lots", 0, "lots"), Field("after_lots", 1, "lots"),
            Field("before_basis", Fraction(0), "quote/base", True),
            Field("after_basis", Fraction(100), "quote/base", True)])
    posting(5, 5, 3, 0, 2400, 2300)
    posting(6, 5, 3, 1, 0, 100)
    report(3, 5, 10000, 10001, 3, (2, 1, 1, 0, 1), 4)
    add("fee:fill", "fees", 0, 5, "report 4, native-per-lot fee 1 / currency quantum 0.01",
        [Field("report_id", 4, "id_join"), Field("currency", 0, "currency_id"),
         Field("count", 100, "native_counts[0.01]")])
    checkpoint(5, 5, 4)
    checkpoint(6, 6, 4)
    posting(7, 7, 4, 1, 100, 0)
    posting(8, 7, 4, 0, 2300, 2400)
    report(4, 7, 10000, 10001, 7, (2, 1, 0, 1, 1), 4)
    checkpoint(7, 7, 4)
    checkpoint(8, 8, 5)
    nav, lots, mark = Fraction(25) - 1, 1, 100
    im, mm = Fraction("0.12") * lots * mark, Fraction("0.05") * lots * mark
    risk = (nav, nav, lots * mark, im, mm, max(im - nav, 0), max(mm - nav, 0), 0)
    fields = [Field("schema_version", 1, "schema_version"), Field("status", "COMPLETE", "status"),
        Field("valuation_issues", (), "issues"), Field("risk_discrepancies", (), "issues"),
        Field("balance_keys", ((0, 0),), "(account_id, currency_id)"),
        Field("balance_counts", ((2400, 0, 0, 0, 0, 0, 0),), "native_counts[0.01]"),
        Field("position_keys", ((0, 0),), "(account_id, instrument_id)"),
        Field("position_lots", (1,), "lots"), Field("position_basis", (100.,), "quote/base", True),
        Field("position_realized_counts", (0,), "native_counts[0.01]"),
        Field("nav", nav, "reporting_currency", True),
        Field("collateral_adjusted_value", nav, "reporting_currency", True),
        Field("account_ids", (0,), "account_id"), Field("account_nav", (24.,), "reporting_currency", True),
        Field("account_nav_valid", (True,), "bool"),
        Field("last_operation_index", 4, "relative_operation"),
        Field("reservation_count", 0, "rows"), Field("reservation_resource_count", 0, "rows"),
        Field("capital_flow_count", 0, "rows"), Field("transfer_claim_count", 0, "rows"),
        Field("risk.schema_version", 1, "schema_version"), Field("risk.as_of", 8, "ns"),
        Field("risk.currency", 0, "currency_id"), Field("risk.status", "SolventAndLiquid", "status"),
        Field("risk.unavailable", False, "bool"), Field("risk.unit_count", 1, "units"),
        Field("risk.account", 0, "account_id"), Field("risk.unit_status", "SolventAndLiquid", "status"),
        Field("risk.profile_id", 1, "id"), Field("risk.profile_revision", 2, "revision_id"),
        Field("risk.method", "Gross", "method"), Field("risk.issues", (), "issues"),
        Field("risk.scenarios", (), "scenarios"), Field("risk.keys", (0,), "account_id"),
        Field("risk.valid", (True,) * 8, "bool"),
        Field("risk.execution_integration_pending", True, "bool"),
        Field("risk.planner_status", "NotRequested", "status")]
    for name, value in zip(RISK_FIELDS, risk, strict=True):
        fields.extend((Field("risk." + name, value, "reporting_currency", True),
                       Field("risk.buffer." + name, value, "reporting_currency", True)))
    add("terminal:account-risk", "terminal", 0, 8, "committed long 1; fee 1; risk profile revision 2", fields)
    sizes = dict(reports=5, postings=9, positions=1, fees=1, checkpoints=9, terminal=1)
    counts = [Field(k, v, "rows") for k, v in sizes.items()]
    counts += [Field(k, v, "rows") for k, v in dict(report_count=5, original_fill_count=1,
        rejected_count=2, correction_count=0, posting_count=9, audit_posting_rows=9).items()]
    counts += [Field("reports_available", True, "bool"), Field("callback_failed", False, "bool")]
    add("terminal:stream-counts", "counts", 0, 8, "complete graph; no hidden extra report/posting/fee", counts)
    return tuple(graph)
