# ADR Q121-031: Bar-input lifetime through the shared native driver

Status: additive native binding and local qualification; full program OPEN.

Reuse FullReactiveSessionCore, immutable prepared markets, chronological step/
batch capture and the existing driver projection state. Arm an explicit bounded
bar owner before execution, admit exact prepared extensions and retain separate
inherited/physical suffix work. Configuration becomes immutable while armed.
Input finalization is separate from economic and action completion.

QBTBS001 keeps driver metadata4MiB separate from explicit caller1MiB. Validate
the driver off-target and restore its cursors/last output along with financial
state. Centralize finite/signed readout and cursor validation in DriverState so
both QBTBS001 and existing QBTSC003 refuse malformed valid-digest scalars before
publication. Preserve wire field layouts and normal financial execution. Inspect
packets without constructing an account or granting root/restore authority.

The [report](../upgrades/q121-16/BAR_STREAM_NATIVE_BINDING_REPORT.md) records the
two actual counterexamples, exact artifact/installed/cold gates and cleanup.
Native binding qualification does not complete high-level callback input/report
integration or general outcome/restore/margin/async/FX/hedge requirements.
Existing defaults, frozen history and Nautilus scope remain; no CI/release.
