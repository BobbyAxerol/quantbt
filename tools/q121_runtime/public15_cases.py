"""Bounded synthetic public inputs. Imported only inside an isolated worker.

No benchmark module's path setup, kernel runner, or timing loop is executed.
The AST loader preserves existing input factories without importing their
current-source bootstrap code into B0/B1.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
MODES = ("mode_1_decay", "mode_2_sbb", "mode_3_flat_minima",
         "mode_4_is_only_robust", "mode_5_full_robust")
ROSTER = {
    "generic_callback": (100_000, "exact probe low churn; two commands"),
    "numeric_every_bar": (100_000, "exact probe low churn; two commands"),
    "generic_high_churn": (100_000, "feedback policy; entry/exit every eight bars"),
    "numeric_high_churn": (100_000, "same feedback policy; numeric every-bar context"),
    "static_commands": (100_000, "exact probe v3-next-open command tape"),
    "target_units": (100_000, "public run_target_units; same-close gross-cross"),
    "pct_transition": (100_000, "public pct_equity; legacy transition contract"),
    "shared_portfolio": (20_000, "eight symbols; public native shared-account helper"),
    "intrabar": (100_000, "public intrabar_bracket_rust; fee/funding/brackets"),
    "bounded_package": (10_000, "public bounded helper; two-leg actual-primary hedge"),
    "options": (1_000, "public options; 1000 snapshots, four contracts, 16 packages"),
    **{f"wfo_mode{i}": (4096, f"{mode}; 16 finite-space TPE attempts")
       for i, mode in enumerate(MODES, 1)},
    "plot_report": (4096, "public account then legacy JSON/light PNG/dark PNG"),
    "diagnostics_mode5": (4096, "UNSUPPORTED: no sealed geometry/access fixture registered here"),
    "apf": (4096, "UNSUPPORTED: return-only APF recipe not registered by this fixture"),
    "new_finance_sparse": (120, "UNSUPPORTED: no 120-day carry/claim/expiry/debt fixture"),
}
ALIASES = {"numeric_reactive": ("numeric_every_bar",),
           "wfo_five_modes": tuple(f"wfo_mode{i}" for i in range(1, 6))}


@dataclass
class Case:
    call: object
    contract: dict
    provenance: list = field(default_factory=list)
    strategy: object = None
    commands: object = None
    extras: dict = field(default_factory=dict)


def factories(relative, names, namespace):
    """Execute only the named definitions, with arm-owned library globals."""
    path = ROOT / relative
    payload = path.read_bytes()
    tree = ast.parse(payload, filename=str(path))
    selected = [node for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    if {node.name for node in selected} != set(names):
        raise ValueError(f"input factory changed: {relative}: {names}")
    module = ast.Module(body=[ast.ImportFrom(module="__future__",
        names=[ast.alias(name="annotations")], level=0), *selected], type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, str(path), "exec"), namespace)
    return {"path": relative, "file_sha256": hashlib.sha256(payload).hexdigest(),
            "definitions": list(names),
            "definitions_sha256": hashlib.sha256(ast.dump(module).encode()).hexdigest()}


def probe_case(name):
    # Preserve the complete old setup, including its classes, economics,
    # command IDs/timestamps, endpoint construction and 100k market formula.
    path = ROOT / "tools/q121_runtime/probe.py"
    payload = path.read_bytes()
    worker = next(node for node in ast.parse(payload).body
                  if isinstance(node, ast.FunctionDef) and node.name == "worker")
    setup = []
    for node in worker.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "print":
            break
        setup.append(node)
    namespace = {}
    exec(compile(ast.Module(body=setup, type_ignores=[]), str(path), "exec"), namespace)
    endpoints = namespace["endpoints"]
    base = "generic_callback" if name == "generic_high_churn" else (
        "numeric_every_bar" if name == "numeric_high_churn" else name)
    case = Case(None, {"bars": 100_000, "api": "QuantBTEndpoint.simulate",
        "factory": "probe.worker exact setup", "report_level": "minimal",
        "initial_capital": 20_000., "leverage": 3., "fee_rate": .0004,
        "use_funding": False, "slippage": "unchanged probe default",
        "native_backend": "rust", "reactive_kernel_mode": "single_pass",
        "audit_mode": "native_trace", "execution_contract": "event_lifecycle_v3_next_open",
        "churn": "high" if "high_churn" in name else "low"},
        [{"path": "tools/q121_runtime/probe.py",
          "file_sha256": hashlib.sha256(payload).hexdigest(), "definitions": ["worker setup"]}])
    if "high_churn" in name:
        from quantbt import OrderCommand, OrderSide, OrderType, StrategyContextRequirements

        class HighGeneric:
            def __init__(self):
                self.calls = self.commands = 0

            def on_bar_close(self, context):
                self.calls += 1
                _ = float(context.close[0])
                qty = float(context.positions.get("X", 0.))
                entry = context.bar_index % 8 == 0 and qty == 0.
                exit_ = context.bar_index % 8 == 4 and qty > 0.
                if not (entry or exit_):
                    return ()
                self.commands += 1
                return (OrderCommand(timestamp=context.timestamp, symbol="X",
                    order_type=OrderType.MARKET,
                    side=OrderSide.BUY if entry else OrderSide.SELL,
                    qty=1. if entry else qty, reduce_only=exit_,
                    order_id=f"churn-{context.bar_index}"),)

        class HighNumeric:
            quantbt_reactive_numeric_v1 = True
            quantbt_requirements = StrategyContextRequirements(market=("close",), account=("equity",),
                positions=("qty",), fills="none", events="none", active_orders="none", context_mode="numeric")

            def __init__(self):
                self.calls = self.commands = 0

            def on_bar_close(self, context, out):
                self.calls += 1
                _ = context.close(0)
                qty = context.position_qty(0)
                if context.bar_index % 8 == 0 and qty == 0.:
                    out.market(0, OrderSide.BUY, 1.)
                    self.commands += 1
                if context.bar_index % 8 == 4 and qty > 0.:
                    out.market(0, OrderSide.SELL, qty, reduce_only=True)
                    self.commands += 1

        strategy_class = HighGeneric if base == "generic_callback" else HighNumeric
        case.contract.update(churn_period=8, exit_phase=4, feedback="actual position quantity")
    else:
        strategy_class = namespace["Generic"] if base == "generic_callback" else namespace["Numeric"]

    def run():
        strategy = strategy_class()
        case.strategy = None if base == "static_commands" else strategy
        args = {"order_commands": namespace["commands"]} if base == "static_commands" else {"strategy": strategy}
        return endpoints[base].simulate(data=namespace["frame"], symbols=["X"], **args)

    case.call = run
    case.commands = len(namespace["commands"]) if base == "static_commands" else None
    return case


def make_case(name):
    # All third-party/library imports occur after public15_worker isolates paths.
    import numpy as np
    import pandas as pd
    from quantbt import QuantBTEndpoint

    if name in {"generic_callback", "numeric_every_bar", "static_commands",
                "generic_high_churn", "numeric_high_churn"}:
        return probe_case(name)
    if name in {"diagnostics_mode5", "apf", "new_finance_sparse"}:
        raise NotImplementedError(f"PUBLIC15_FIXTURE_UNSUPPORTED: {name}: {ROSTER[name][1]}")
    bars = ROSTER[name][0]
    namespace = {"np": np, "pd": pd}
    provenance = []
    contract = {"bars": bars, "synthetic": True, "report_level": "standard",
                "initial_capital": 20_000., "leverage": 3., "maintenance_ratio": .005}
    if name in {"target_units", "pct_transition", "plot_report"}:
        provenance.append(factories("benchmarks/native_event/benchmark_phase66_rust_target_vectorized.py",
                                    ("_fixture",), namespace))
        fixture = namespace["_fixture"](bars)
        index = fixture["index"]
        frame = pd.DataFrame({"open": fixture["close"][:, 0], "high": fixture["high"][:, 0],
            "low": fixture["low"][:, 0], "close": fixture["close"][:, 0], "volume": 100_000.}, index=index)
        funding = pd.Series(fixture["funding"][:, 0], index=index)
        if name == "target_units":
            from quantbt.backends.native_vectorized import NativeVectorizedBackend, NativeVectorizedConfig
            from quantbt.core.schema import AccountConfig, ExecutionConfig
            backend = NativeVectorizedBackend(NativeVectorizedConfig(
                account=AccountConfig(initial_capital=20_000., leverage=3., maintenance_ratio=.005),
                execution=ExecutionConfig(slippage_bps=2.), fee_rate=.0005,
                use_funding=True, target_runtime="rust"))
            call = lambda: backend.run_target_units(datetime_index=index,
                target_units={"BTCUSDT": pd.Series(fixture["target"][:, 0], index=index)},
                closes={"BTCUSDT": frame["close"]}, highs={"BTCUSDT": frame["high"]},
                lows={"BTCUSDT": frame["low"]}, funding_rate={"BTCUSDT": funding},
                contract_size=1., leverage=3., qty_step=.25, min_qty=.25, min_notional=10., symbols=["BTCUSDT"])
            contract.update(api="NativeVectorizedBackend.run_target_units",
                endpoint_limitation="no exact direct target-units endpoint factory",
                target_runtime="rust", execution_contract="close_target_v2_same_close",
                fee_rate=.0005, slippage_bps=2., use_funding=True,
                qty_step=.25, min_qty=.25, min_notional=10.)
        else:
            endpoint = QuantBTEndpoint.pct_equity(initial_capital=20_000., leverage=3.,
                maintenance_ratio=.005, alloc_per_trade=.1, fee=.001, fee_rate=.0005,
                slippage=.0002, use_funding=True, funding_rate=funding,
                use_pyramiding=True, target_runtime="rust", report_level="standard")
            signal = pd.Series(np.sign(fixture["target"][:, 0]), index=index)
            call = lambda: endpoint.backtest(data=frame, signal=signal, symbols=["BTCUSDT"])
            contract.update(api="QuantBTEndpoint.pct_equity.backtest", target_runtime="rust",
                execution_contract="pct_equity_transition_v1", alloc_per_trade=.1,
                fee=.001, fee_rate=.0005, slippage=.0002, use_funding=True)
        case = Case(call, contract, provenance)
        if name == "plot_report":
            import io
            import json
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            account_call = call

            def render():
                result = account_call()
                started = __import__("time").perf_counter_ns()
                report = result.full_report()
                # The worker records explicit nonfinite markers for optional
                # metrics, not non-standard JSON NaN/Infinity values.
                from public15_worker import canonical
                encoded = json.dumps(canonical(report), sort_keys=True, allow_nan=False).encode()
                outputs = {"json": {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest()}}
                try:
                    for theme in ("light", "dark"):
                        result.quick_plot(theme=theme, figsize=(8, 6))
                        figure = plt.gcf()
                        buffer = io.BytesIO()
                        figure.savefig(buffer, format="png", dpi=100)
                        data = buffer.getvalue()
                        outputs[theme + "_png"] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                        plt.close(figure)
                finally:
                    plt.close("all")
                case.extras = {"render_outputs": outputs,
                    "render_serialize_ns": __import__("time").perf_counter_ns() - started}
                return result

            case.call = render
            case.contract.update(rendering="legacy quick_plot, JSON, light/dark PNG", figsize=[8, 6], dpi=100)
        return case
    if name == "intrabar":
        from quantbt import ExecutionContract
        from quantbt.core.intrabar_reference import IntrabarIntentTape
        namespace["IntrabarIntentTape"] = IntrabarIntentTape
        provenance.append(factories("benchmarks/native_event/benchmark_phase69_rust_intrabar.py", ("_fixture",), namespace))
        frame, intent = namespace["_fixture"](bars)
        endpoint = QuantBTEndpoint.intrabar_bracket_rust(initial_capital=20_000., leverage=3.,
            maintenance_ratio=.005, fee_rate=.0005, slippage_bps=2., use_funding=True,
            funding_rate=frame["funding_rate"], execution_contract=ExecutionContract.intrabar_bracket(close_on_last_bar=True),
            report_level="standard")
        contract.update(api="QuantBTEndpoint.intrabar_bracket_rust.backtest", fee_rate=.0005,
            slippage_bps=2., use_funding=True, close_on_last_bar=True, execution_contract="intrabar_bracket_v1")
        return Case(lambda: endpoint.backtest(data=frame, intent=intent, symbols=["BTCUSDT"]), contract, provenance)
    if name in {"shared_portfolio", "bounded_package"}:
        from quantbt.backends.native_portfolio_package import run_shared_portfolio_target_market, run_bounded_package_market
        if name == "shared_portfolio":
            provenance.append(factories("benchmarks/native_event/benchmark_phase67_shared_portfolio.py", ("_fixture",), namespace))
            fixture = namespace["_fixture"](bars, 8)
            market = dict(timestamps_ns=np.ascontiguousarray(fixture["index"].asi8),
                opens=fixture["closes"], highs=fixture["highs"], lows=fixture["lows"], closes=fixture["closes"],
                volumes=np.ones_like(fixture["closes"]), funding=fixture["funding"],
                funding_mask=fixture["funding_mask"], symbols=fixture["symbols"])
            extra = dict(targets=fixture["targets"], target_kind="units", admission_policy="reduce_first_then_increase")
            runner = run_shared_portfolio_target_market
        else:
            provenance.append(factories("benchmarks/native_event/benchmark_phase68_bounded_package.py", ("_market", "_tape"), namespace))
            market = namespace["_market"](bars, 2)
            extra = namespace["_tape"](bars=bars, leg_count=2, command_bars=(1, bars // 2),
                package_id_start=10_000, order_id_start=100_000)
            runner = run_bounded_package_market
        count = len(market["symbols"])
        common = dict(contract_sizes=np.ones(count), leverages=np.full(count, 3.), fee_rates=np.full(count, .0005),
            initial_capital=1_000_000., maintenance_ratio=.005, slippage_rate=.0002, use_funding=True, report_level="audit")
        contract.update(api=runner.__module__ + "." + runner.__name__, symbols=count,
            endpoint_limitation="exact bounded policy is not the generic portfolio/arbitrage endpoint",
            initial_capital=1_000_000., fee_rate=.0005, slippage_rate=.0002, use_funding=True, report_level="audit",
            execution_contract="same-close gross-cross" if name == "shared_portfolio" else "event_lifecycle_v2_next_bar_close",
            policy="reduce_first_then_increase" if name == "shared_portfolio" else "hedge_after_primary; primary fill fraction 0.8")
        return Case(lambda: runner(**market, **common, **extra), contract, provenance)
    if name == "options":
        import quantbt
        for symbol in ("OptionInstrumentRegistry", "OptionInstrumentSpec", "OptionKind", "ExerciseStyle",
                       "PremiumConvention", "SettlementStyle", "OptionPackageIntent", "OptionPackageLeg", "OrderSide"):
            namespace[symbol] = getattr(quantbt, symbol)
        provenance.append(factories("benchmarks/run_options_engine.py", ("_registry", "_chain", "_packages"), namespace))
        registry = namespace["_registry"](4)
        chain = namespace["_chain"](registry, snapshots=bars, rng=np.random.default_rng(731))
        packages = namespace["_packages"](registry, chain, packages=16)
        config = quantbt.NativeOptionConfig(initial_balances={"USD": 100_000.}, reporting_currency="USD", random_seed=731)
        endpoint = QuantBTEndpoint.options(option_config=config)
        from dataclasses import asdict
        contract.update(api="QuantBTEndpoint.options.backtest", snapshots=bars, contracts=4, packages=16,
            quotes=len(chain), option_config=asdict(config), requested_backend="native_option",
            backend_note="native_option is not a claim of Rust ownership", report_level="unchanged options default")
        return Case(lambda: endpoint.backtest(chain=chain, instruments=registry, packages=packages), contract, provenance, commands=16)
    if name.startswith("wfo_mode"):
        mode = MODES[int(name[-1]) - 1]
        provenance.append(factories("benchmarks/native_event/benchmark_phase77_1_public_matrix.py",
                                    ("_market", "_transition_strategy", "_selection_config"), namespace))
        data = namespace["_market"](bars, frequency="1D")
        row = SimpleNamespace(mode=mode, schedule="global", scoring_backend="proxy" if mode == MODES[1] else "endpoint")
        options = namespace["_selection_config"](row, native_policy="off", profile=False)
        options.update(research_retention="full_trial_ledger", financial_retention="compact", wfo_execution_reuse="off",
                       sampler_config={"name": "tpe_legacy"})
        full = mode == MODES[4]
        split = "full_sample_is" if full else str(data.index[-730].date())
        ranges = {"amplitude": [.2, .4, .6, .8], "period": [5, 10, 20, 40]}
        endpoint = QuantBTEndpoint.walk_forward(strategy_class=namespace["_transition_strategy"],
            split_mode=split, split_frequency="single" if full else "semi_yearly",
            window_mode="expanding" if full else "rolling", train_window=None if full else "365D",
            target_mode="signal_notional", optimization_mode=mode, optimization_schedule="global",
            optimization_config=options, optuna_trials=16, optuna_early_stopping=None,
            random_seed=731, initial_capital=20_000., leverage=3., maintenance_ratio=.005,
            alloc_per_trade=1_000., fee=.0004, fee_rate=.0002, slippage=.0001,
            use_funding=True, funding_rate=data["funding_rate"], use_pyramiding=True,
            target_runtime="rust", report_level="standard")
        contract.update(api="QuantBTEndpoint.walk_forward.backtest", mode=mode, schedule="global",
            split_mode=split, split_frequency="single" if full else "semi_yearly",
            train_window=None if full else "365D", window_mode="expanding" if full else "rolling",
            first_timestamp=data.index[0].isoformat(), last_timestamp=data.index[-1].isoformat(),
            param_ranges=ranges, finite_space_size=16, attempted_proposals=16,
            sampler="tpe_legacy", random_seed=731, duplicate_policy="retain; not exhaustive grid",
            selection_contract="full-development, not causal/OOS" if full else "existing global selection; not meta-learning",
            scoring_backend=row.scoring_backend, native_prepared_wfo="off", target_runtime="rust",
            research_retention="full_trial_ledger", financial_retention="compact",
            fee=.0004, fee_rate=.0002, slippage=.0001, use_funding=True, alloc_per_trade=1_000.)
        return Case(lambda: endpoint.backtest(data=data, symbols=["BTC"], param_ranges=ranges), contract, provenance)
    raise NotImplementedError(f"PUBLIC15_FIXTURE_UNSUPPORTED: {name}")
