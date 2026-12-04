# ADR-Q121-035: Wait for owned crossing-entry cancellation before protection

Status: static long spot and long/short linear financial controls pass on source/wheel/sdist; terminal custody pending. General scope remains OPEN.

The saved native17 partial market-entry control leaves three units open because
its parallel TP meets the still-working entry and STP cancels the taker. The
ledger correctly reports19700cash plus3inventory at110; NAV20030 cannot prove a
closed trade. Preserve this counterexample and the old parallel bracket.

Add explicit AlgorithmBracketV2 with its own kind, capability and native version
constant. Before emitting protection, find owned nonterminal entry children
whose accepted or pending style could cross it. Request their ordinary cancel
and wait for terminal reports known at the declared client/native locus. A
pending cancel is not an acknowledgement. Recompute quantity from all cumulative
actual fills after acknowledgement. Cancel rejection stops explicitly; absence
of exit liquidity leaves a visible open position. Never bypass STP or fabricate
an exit, and never cancel other tasks' orders. Keep noncrossing limit entry live.

Append the Rust policy variant without changing existing serialized variant
indices or child-state layout. Use existing command budgets, scheduling,
reporting, risk admission, matching and money owners. Old native wheels refuse
the new contract before creating an owner. No endpoint or second account engine.

Prove command-state races in account-free unit tests, then freeze independent
literal financial controls with nonzero cancellation/report latency and a fill
during cancellation. Preserve original books and run source/installed consumers
as separate admitted lifetimes. Actual-fill/trailing and general margin/hedge/
async/outcome contracts remain separately required. No CI/release/default change.

Native locus retains its existing local command semantics. Configured client
transport delays do not create native venue processing delay. A delayed native
ACK must be explicitly declared through OrderBusinessResponsePlan; the new
handoff waits for that canonical terminal report and includes late fills. The
first native control's local cancel5 is preserved with its failed4-lot oracle;
a separate cold contract correction qualifies the actual3-lot flat return.
