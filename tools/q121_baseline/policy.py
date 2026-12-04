"""Frozen candidate scope and registered, not executed, later-phase workloads."""


# Scopes come from guide29.3; no release target is demoted after a failed repro.
CAPABILITIES = (
    ("linear_targets", "CORE_REQUIRED", "target", [2, 4, 8, 15], "gross-cross/netting close-target; explicit native shapes only"),
    ("spot_debt_inverse", "CORE_REQUIRED", "arbitrage", [2, 4, 5, 6, 7, 12], "native-currency spot assets/debt and inverse payoff required; current generic path is linear"),
    ("funding_basis_calendar", "RELEASE_TARGET", "arbitrage", [5, 6, 12, 15], "actual entitlement and settlement; fixed-position daily pass does not close all funding"),
    ("spot_perp_stat_arb_basket", "RELEASE_TARGET", "arbitrage", [4, 5, 11, 12], "same-account primitives; no duplicate standalone capital"),
    ("nleg_triangle", "RELEASE_TARGET", "arbitrage", [8, 9, 11, 12], "currency-flow actual net outputs; existing schema guard is not execution"),
    ("prefunded_cross_venue", "RELEASE_TARGET", "arbitrage", [5, 7, 11, 12], "separate venue/account spendability and non-atomic fills; currently schema-only"),
    ("receipt_debt_hedge", "RELEASE_TARGET", "arbitrage", [5, 6, 7, 11, 12], "rebase/share/claim/debt exposures; no reward-to-funding workaround"),
    ("orders_lifecycle", "CORE_REQUIRED", "static_event", [3, 4, 8], "TIF/reduce/post/partial/amend/cancel under qualified matching scope"),
    ("bbo_parent_algorithms", "RELEASE_TARGET", "static_event", [8, 9, 10, 12], "BBO/bracket/chase/iceberg/trailing/TWAP; current bracket is not all algorithms"),
    ("european_options_hedge", "RELEASE_TARGET", "options", [4, 6, 7, 11, 12], "existing Python option ledger retained; joint option/hedge finance requires qualification"),
    ("scenario_margin", "CORE_REQUIRED", "portfolio", [4, 5, 6, 7], "joint value/risk/reservations; gross-cross is not portfolio margin"),
    ("historical_venue_pm_rfq", "PROFILE_GATED", "arbitrage", [7, 9, 11, 12], "versioned profile/data/firm-access evidence; NOT_VENUE_EXACT at baseline"),
    ("american_physical_quanto", "PROFILE_GATED", "options", [2, 6, 12], "only lifecycle-certified subtype; existing unsupported guards preserved"),
    ("amm_dex_chain", "EXTENSION_GUARDED", "arbitrage", [2, 11, 12], "generic schema/guard boundary required; no CLOB or NAV surrogate support"),
    ("corporate_complex_deliverables", "EXTENSION_GUARDED", "options", [2, 6, 12], "entitlement interfaces, not an automatic product capability"),
    ("apf_contribution", "RELEASE_TARGET", "apf", [13, 14, 15, 16], "read-only folder/frame dependence/marginal/replay service; existing diagnostics adjacent only"),
)

CONTRACT_TUPLE_IDS = {"LINEAR-CLOSE", "EVENT-V2-V3", "SPOT-CREDIT", "INVERSE",
                      "NLEG-RECEIPT", "OPTIONS-EUROPEAN", "L2-PARENT-RFQ", "APF-READONLY"}

SEMANTICS = (
    ("ADJ-01", [4, 13, 14], "No-fill/no-trade does not mean zero MTM, carry or FX return."),
    ("ADJ-02", [4, 13, 14, 15], "Flow-adjusted unitNAV or explicit flow-aware returns/DD; preserve cashflows=none legacy reporting."),
    ("ADJ-03", [2, 4, 8, 11], "Quote trade-notional versus fee-inclusive budget and fee/remainder currencies are explicit."),
    ("ADJ-04", [2, 6, 7, 11, 13], "Native risk/obligation numeraire is independent of display currency."),
    ("ADJ-05", [3, 4, 5, 6, 8, 13], "Fill corrections retain observed/revised history and explicit downstream carry/settlement effects."),
    ("ADJ-06", [5, 7, 11, 12], "Bounded credit mechanics do not certify later collateral-sensitive borrowing integration."),
    ("ADJ-07", [4, 7, 13, 14, 15], "Negative equity/DD above100% retained; no silent change to WFO metric contracts."),
)

WORKLOADS = (
    ("target_units", "target", 100_000, "units/close/gross-cross; same fee/slippage/funding/constraints", "score,compact,audit"),
    ("pct_transition", "pct_equity", 100_000, "legacy transition; canonical fee/2 and execution-position semantics", "score,audit"),
    ("static_commands", "static_event", 100_000, "same exogenous command IDs/v2-close or v3-next-open; compare separately", "score,compact,audit"),
    ("generic_callback", "callback", 100_000, "same actual-feedback Python policy; no numeric substitute", "minimal,audit"),
    ("numeric_reactive", "reactive_numeric", 100_000, "same certified numeric policy and wake schedule", "score,compact,audit"),
    ("intrabar", "intrabar_rust", 100_000, "same session/bracket/funding/ambiguity and terminal policy", "score,audit"),
    ("shared_portfolio", "portfolio", 20_000, "eight symbols; same admission/order/leverage and execution authority", "minimal,audit"),
    ("bounded_package", "bounded_package", 10_000, "same policy/leg quantities; not new currency-graph comparison", "score,audit"),
    ("options", "options", 1000, "same premium/currency/settlement/margin and hedge contract", "minimal,audit"),
    ("wfo_five_modes", "wfo", 4096, "fixed16-candidate synthetic small-fold roster; modes1..5 separately", "score,selected_audit"),
    ("diagnostics_mode5", "mode5", 4096, "same sealed observations/geometry/objectives/selectors/sampler sequence", "diagnostics,decision"),
    ("plot_report", "reporting_renderer", 4096, "same completed account/retained ledgers; numerical versus rendering costs separate", "json,light_png,dark_png"),
    ("new_finance_sparse", "arbitrage", 120, "120 simulated days; explicit carry/claims/expiry/debt; no dense/no-cost substitute", "score,audit"),
    ("apf", "apf", 4096, "same artifact/return/flow/overlap/estimator/allocation contract", "json,panels,optional_png"),
)


def performance_plan() -> dict:
    return {"schema": "quantbt.q121.benchmark_plan.v1", "status": "REGISTERED_BEFORE_FINANCIAL_PATCH",
            "comparators": {"B0": "installed1.2.0/native0.4.3 exact retained wheels",
                            "B1": "pinned checkout, original declared backend/reference contract",
                            "B2": "later candidate; no artifact exists yet"},
            "policy": {"existing_fast_path_median_ratio_max": 1.05, "p95_ratio_max": 1.10,
                       "working_rss_ratio_max": 1.10, "decision": "freeze guide31.7 defaults for same-contract comparisons",
                       "paired_alternating_repeats": 20, "warmup_repeats": 3,
                       "cold_fresh_process_repeats": 5, "numeric_threads": 1,
                       "confidence": .95, "noisy_short_cell": "INCONCLUSIVE_BENCHMARK",
                       "changed_economics": "separate corrected-contract workload, never parity with known bug",
                       "new_economics": "pilot budget before optimization; no arbitrary latency promise"},
            "partitions": ["load_validate_prepare", "strategy_context", "matching", "account_carry_settlement",
                           "risk_valuation", "metrics", "render_serialize_flush"],
            "counters": ["bars", "events", "commands", "fills", "copied_bytes", "callback_crossings",
                         "retained_bytes", "peak_rss", "cache_state", "fallback_reason"],
            "workloads": [{"id": key, "binding_id": route, "size": size, "contract": contract,
                           "retention": retention, "status": "NOT_MEASURED",
                           "timing_claim": "NO_SPEEDUP_CLAIM"}
                          for key, route, size, contract, retention in WORKLOADS]}
