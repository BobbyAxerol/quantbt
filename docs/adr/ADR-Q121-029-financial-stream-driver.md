# ADR-Q121-029: Financial stream admission and result provenance

**Status:** Opt-in driver; acceptance requires the29terminal custody receipt.

Extend the existing financial feedback owner with the engineV2input token.
Bind the root before original execution, and each suffix before native atomic
admission. Native receipts retain the actual input identity and generation;
Python reporting consumes the immutable native chain and actual audit owner.
A later full request cannot become a V1before-original witness.

Keep the pure reporting context in the before-admission witness. Root-only
restore recovers the latest admitted context from the checkpoint, without a
future request or financial replay. Driver metadata and opaque caller state
have separate4MiB/1MiB limits. Their contents share the existing QBTFC002owner
envelope; QBTFC001and FullSession formats are unchanged by this driver.

Fix the execution source before construction: native liquidity and recorded
reports cannot mix. Keep initial valuation facts, risk/observation/audit laws,
algorithm flags and order contract immutable; only the admitted horizon may
extend. Refused admission leaves the checkpoint unchanged. A successful retry
returns the same admission and does not mutate or execute financial state.

A completed chunk may return a result while observations remain incomplete.
Explicit finalization closes observations and prevents new input. Pending
callback knowledge, delayed reports, native liquidity, reservations, original
fill counters and once-only costs survive a fresh-process restore through the
existing durable fork. No second account engine is introduced.

Common episode/funding/clock readers accept the exact V2executed binding.
Existing V1action ownership does not acquire future stream membership by
analogy. General actions, controller input continuation, isolated/cross margin,
multi-currency execution and hedge ownership remain required. See the
[report](../upgrades/q121-16/FINANCIAL_STREAM_DRIVER_REPORT.md) and
[full requirements](../upgrades/q121-16/GENERAL_COMPLETION_REQUIREMENTS.md).
