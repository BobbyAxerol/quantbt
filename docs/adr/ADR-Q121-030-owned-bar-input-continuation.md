# ADR Q121-030: Owned bar-input continuation on FullSession

Status: engine-source implementation with named financial controls; public
driver/artifact qualification and the complete correctness objective remain OPEN.

An OHLC input chunk boundary cannot reset account/order/capacity state or imply
financial completion. Extending a sparse financial event stream does not
establish how the existing chronological FullSession consumes new OHLC inputs.

Use a bounded, generation-checked `BarInputStreamV1` attached to the existing
FullSession. Admit immutable prepared extensions atomically with exact prefix,
calendar, modeled path and economics. Step through the existing kernel; keep
inherited and physical suffix work distinct. Finalize inputs explicitly without
inventing flat positions or outcome completion. No new matcher or account engine.

Add QBTBS001 as a separate root-bound durable envelope carrying newly admitted
inputs, committed account/order/history, explicit caller bytes and owner metadata.
Validate off-target, restore into the known original root without replay, rotate
authority, and restore extended audit bounds together with the market range.
Keep old checkpoint layouts and compatibility bodies unchanged. Inspection has
no live account, original-root certification or action authority.

The [report](../upgrades/q121-16/OHLC_INPUT_CONTINUATION_REPORT.md) records the
restore-window defect, independent money/path/liquidation controls, retained
failures, artifact boundary and remaining general requirements. Installed
native15 does not expose this API. No endpoint default or release change.
