"""Source-reviewed reuse map; route names never imply execution authority."""

from __future__ import annotations

from pathlib import Path

from .catalogue import checked_binding


ROUTES = (
    ("target", "QuantBTEndpoint.signal_notional", "src/quantbt/backends/native_vectorized.py", "def run_target_units(",
     "src/quantbt/core/vectorized.py", "def _engine_units_v2(", "Numba close-target by default; explicit target_runtime=rust selects direct-target Rust"),
    ("pct_equity", "QuantBTEndpoint.pct_equity", "src/quantbt/endpoint.py", "def _run_pct_equity_transition_native(",
     "src/quantbt/core/engine.py", "def _engine_pct_equity(", "Legacy Numba default; explicit certified Rust transition is a separate lowering"),
    ("static_event", "QuantBTEndpoint.event_driven", "src/quantbt/api/event_driven.py", "def execute_native_event_lifecycle(",
     "rust/crates/quantbt-engine/src/session.rs", "pub struct FullSession", "Explicit Python lifecycle/Numba versus explicit Rust FullSession; auto has shape gates"),
    ("callback", "QuantBTEndpoint.native_event_strategy", "src/quantbt/backends/native_event.py", "def run_strategy(",
     "src/quantbt/backends/native_event.py", "class _NativeEventReactiveSession", "Python strategy remains Python; selected Python/Rust sessions own finances under declared runtime"),
    ("reactive_numeric", "QuantBTEndpoint.native_event_strategy", "src/quantbt/backends/native_event.py", "def _run_reactive_numeric_coruntime(",
     "rust/native_event/src/reactive_numeric.rs", "struct ReactiveNumericRunnerCore", "Opt-in numeric every-bar/sparse/block shapes; not arbitrary Python conversion"),
    ("intrabar", "QuantBTEndpoint.intrabar_bracket", "src/quantbt/endpoint.py", "def _run_intrabar_bracket_fast(",
     "src/quantbt/core/intrabar_kernel.py", "def run_intrabar_kernel(", "Specialized reference/Numba bracket/session contracts retained"),
    ("intrabar_rust", "QuantBTEndpoint.intrabar_bracket_rust", "src/quantbt/backends/native_intrabar_rust.py", "def run_rust_intrabar_kernel(",
     "rust/crates/quantbt-execution/src/intrabar.rs", "pub fn execute(&self)", "Specialized single-symbol Rust; not FullSession order replay"),
    ("fill_replay", "QuantBTEndpoint.fill_replay", "src/quantbt/core/fill_replay_v2.py", "def run_fill_replay_v2_native(",
     "rust/crates/quantbt-engine/src/account/linear_v1.rs", "pub struct LinearGrossCrossAccountV1", "Recorded facts; Numba default or explicit Rust V2; not matcher certification"),
    ("portfolio", "QuantBTEndpoint.portfolio", "src/quantbt/backends/native_portfolio.py", "def run_signals(",
     "src/quantbt/core/engine.py", "def _engine_portfolio(", "Current generic native_portfolio executes Numba gross-cross/netting; lower-level Rust targets are distinct"),
    ("legacy_portfolio", "QuantBTEndpoint.portfolio", "src/quantbt/portfolio.py", "class MultiSymbolPortfolio",
     "src/quantbt/core/engine.py", "def _engine_portfolio(", "Legacy preparation shares a numeric kernel, not identical sizing/report contracts"),
    ("basket", "QuantBTEndpoint.basket", "src/quantbt/backends/native_event.py", "def run_basket(",
     "src/quantbt/core/event.py", "def _engine_event_v1(", "Frozen generated orders use compatibility run_orders; policy metadata is not venue atomicity"),
    ("arbitrage", "QuantBTEndpoint.arbitrage", "src/quantbt/backends/native_vectorized.py", "def run_package_arbitrage(",
     "src/quantbt/core/vectorized.py", "def _engine_units_v2(", "Basis/stat-arb/calendar/funding/spot-perp/index variants use existing linear targets; new currency graph absent"),
    ("bounded_package", "quantbt.backends.native_portfolio_package.run_bounded_package_market", "src/quantbt/preparation/native_package_requests.py", "def prepare_package_market_v2_request(",
     "rust/crates/quantbt-execution/src/lib.rs", "fn execute_package_market_v2(", "Exported bounded helper uses FullSession commitment; NOT reached by generic arbitrage facade"),
    ("options", "QuantBTEndpoint.options", "src/quantbt/backends/native_option.py", "def run(",
     "src/quantbt/options/ledger.py", "class OptionLedger", "Current option finance authority is Python preview/commit ledger; unified option/perp book is a target"),
    ("wfo", "QuantBTEndpoint.walk_forward", "src/quantbt/walkforward.py", "class WalkForwardEngine",
     "src/quantbt/endpoint.py", "class _WalkForwardEndpointScorer", "Mode1..5 retain original schedule/cutoffs; actual evaluation routes own finance"),
    ("prepared_wfo", "QuantBTEndpoint.walk_forward", "src/quantbt/backends/native_wfo_public.py", "class NativePreparedPublicWfoScorerV1",
     "src/quantbt/optimization/study_schedule.py", "def run_ordered_study(", "Prepared reuse is route/contract-gated and preserves sequential versus batch semantics"),
    ("diagnostics", "AlphaDiagnostics", "src/quantbt/diagnostics/assessment.py", "class AlphaDiagnostics",
     "src/quantbt/diagnostics/report.py", "AUTHORITY", "Existing pre-search geometry/archive/decision reports; not APF contribution analytics"),
    ("mode5", "QuantBTEndpoint.walk_forward", "src/quantbt/mode5/runtime.py", "class PublicMode5Runtime",
     "src/quantbt/mode5/continuous_runtime.py", "class PublicContinuousMode5Runtime", "Opt-in sealed full-development calibration; do not relabel independent OOS"),
)


def source_bindings(root: Path) -> list[dict]:
    rows = []
    for key, public, path, symbol, owner_path, owner_symbol, limit in ROUTES:
        public_path = "src/quantbt/diagnostics/assessment.py" if public == "AlphaDiagnostics" else "src/quantbt/endpoint.py"
        public_symbol = "class AlphaDiagnostics" if public == "AlphaDiagnostics" else "def " + public.split(".")[-1] + "("
        if key == "bounded_package":
            public_path = "src/quantbt/backends/native_portfolio_package.py"
        rows.append({"id": key, "public_entry": public,
                     "public_binding": checked_binding(root, public_path, public_symbol),
                     "lowering": checked_binding(root, path, symbol),
                     "financial_or_policy_authority": checked_binding(root, owner_path, owner_symbol),
                     "status": "SOURCE_VERIFIED_EXISTING_NOT_RUNTIME_CERTIFIED", "scope": limit})
    rows.append({"id": "apf", "public_entry": "NOT_IMPLEMENTED_AT_B1",
                 "public_binding": checked_binding(root, "src/quantbt/endpoint.py", "class QuantBTEndpoint"),
                 "lowering": checked_binding(root, "src/quantbt/diagnostics/assessment.py", "class AlphaDiagnostics"),
                 "financial_or_policy_authority": checked_binding(root, "src/quantbt/metrics/reporting/public.py", "def build_completed_report("),
                 "status": "NEW_SERVICE_REQUIRED", "scope": "Closest reuse surfaces inspected; proposed APF API not fabricated"})
    return rows
