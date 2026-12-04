# Full-Value Greek Qualification

The actual public proof is [native qualification](evidence/native-qualified.json)
and the pure-Rust proof is [Rust qualification](evidence/product-rust-qualified-final.json).
The [machine report](greek_units_fd_report.json) records units and registered
tolerances. This is a fixed-state supplied/model valuation certificate, not
historical surface calibration, an optimal hedge policy or matching certification.

Price derivatives use three relative bumps1e-3/1e-4/1e-5 around100, hence
0.1/0.01/0.001. Delta tolerance is abs1e-6+rel1e-5 and gamma
abs1e-5+rel1e-3. Full NAV includes actual wallet, principal, interest,
receivables/payables, product value and reporting FX with both chain terms.
Quantities, basis and financial state remain frozen; no policy is rerun.

The public matrix includes linear/inverse call/put, long/short, premium-paid and
futures-style conventions. The existing Python Black76 model provides marks and
native mark sensitivities at the cold boundary; Rust applies units/quantities and
the whole-value chain rule. Absolute-vol vega and elapsed-year theta first
derivatives are also checked at three relative bumps. Supplied time/vol curvature
is tested for aggregation only, not certified as an analytic higher-order Greek.

Unqualified sources return null derivatives and explicit status. Payoff kinks use
the source's nonsmooth flag or one-sided scenarios, not an invented unique
central derivative. Local delta zero still permits finite-shock gamma/FX PnL.
The risk output retains its own event ID, as-of and base NAV; these need not equal
the terminal run's frontier/value. Theta is not a separate cashflow.

The inverse wallet example has ideal NAV100 and delta0. Per-event1e-12 BASE
booking at settlement110 leaves a tiny native rounding residual; it is preserved
and disclosed, not clamped away or counted as an extra trading edge.
