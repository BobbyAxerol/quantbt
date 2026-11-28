# Imported action history with actual FX

The audited Rust orders endpoint reconciles a working linear correction,
funding revision and expiry payment with foreign cash conversion. A separate
original fill-replay owner supplies the imported opening position and cash.
The original reporting API refuses the standalone imported position. It also
refuses to join the complete prior history when that prior root holds foreign
opening cash, even if its exact original FX source is already attached. The
opposite operation order refuses the imported position before history is attached.

Qualify a history attachment using only complete immutable prior FX sources
that each match their original action segment. Current action reporting remains
unavailable until the current original request or finalized stream request
chain supplies its own FX authority. Reject missing or mismatched prior FX.
Use the existing native account and reporting reducers to verify the joined
positions, realized cash, fees, funding, claim payment and actual conversion.
The native provider and financial execution contract are the exact prior build.
CI and release remain held.
