# Atomic Parent Quantity-Control Source Admission

Existing ATM-10 target in [Q121-16.8](../../../upgrade/implement.md#q121-16-8),
under the owner-authorized [completion contract](COMPLETION_EXECUTION_CONTRACT.md).
The preceding [cold reconciliation](FINAL_SCOPE_AND_PARENT_CONTRACT_REPORT.md)
is terminal; its deadlines and receipts are not renewed.
Implement the [parent contract](ATOMIC_PARENT_CONTROL_CONTRACT_PROPOSAL.md),
not a new matching/account owner or arbitrary package-replacement system.

## Frozen Source Scope

Add an opt-in version-one parent-control component to the existing package
bundle and financial envelope. Scheduled commands have transport event identity,
logical command identity, package/account, expected/successor parent revision,
cancel or replacement TOTAL, source clocks and provenance. Initial parent
revision is0; accepted commands advance exactly one revision. TOTAL is a positive
native i64 package-unit count. Cancel carries no new TOTAL. Replacing a canceled,
completed or deadline-terminal parent is a business rejection, not resurrection.
Replacement equal to matched quantity may complete without new fills; replacement
below physical matched quantity rejects. Existing profile/quote revisions, graph,
ratios, account, prices/fees/net limit, deadline and resource budgets never change.

Source event clocks identify availability/client receipt of the declared
request. Request processing uses the existing causal scheduler; effectiveness is
request dispatch plus registered cancel/amend latency, with a separate feedback
receipt at effectiveness plus feedback latency. No backdating. Native-locus
matching may continue before effectiveness; client planning waits while its own
control acknowledgement is pending. Cause/source ordering remains authoritative.

Exact logical retry has the same economic payload but may use another transport
event. It preserves the first command's physical/receipt clocks, revision and
financial effect; all transport work remains charged. Conflicting logical command
payload is rejected, not treated as another amendment. Stale expected revision
is a business rejection without changing accepted state. No command resets
attempts, steps, deadline or quote capacity.

Atomic attempt tokens distinguish queued work and committed-but-unreceived
feedback. A superseded queued attempt cannot post money, consume a quote or
clear a newer attempt. Old committed feedback updates actor-known actual matched
quantity once even after cancellation/replacement; it cannot overwrite the new
parent disposition or resurrect activity. Preserve physical versus known parent
revision/target/matched states. Register bounded command/attempt/receipt storage
before copying; retain all native/public fields without truncation.

Capability `package_parent_control_v1` is required only when the new component
is present. Old wheels must fail before owner allocation; absent-component
legacy requests retain their existing accounting and output contract. New output
is explicitly versioned/scoped, not silently added to historical V1 guarantees.

Compatibility decision before verification: expose the component through exact
`PackageExecutionBundleV2`, with a required nonempty schema-one control plan.
Keep the original V1 dataclass fields/hash/serialized shape unchanged. Native
configuration installs the package and its registered bounded controls in one
transaction before its first wake. Future registered request payloads do not
become actor knowledge; only processed requests/effective receipts affect state.
An additional version-one frozen parent-output snapshot preserves physical and
known quantities/clocks; the original V1 arrays are unchanged. A missing or
masked value is null in the public view, never an observed zero or acceptance.

## Work And Verification

Main owns Rust state/scheduler/transaction integration and FFI/output integration.
One disjoint delegate may own the Python immutable component, bundle/envelope
validation and pure source tests; no shared-file writers. Run only source/pure
tests in this lane, with no native import or account execution. Write Rust tests
for conservation, matched partials, cancel/replace races, stale/conflicting retry,
token supersession, delayed/duplicate feedback and rollback/resource budgets.
Compile/build/exact-wheel qualification and actual public controls follow a new
finite admission after source gates; a pure helper PASS is not ATM-10 acceptance.

Opening and immutable90-minute hard stop precede edits in ignored lane
`.maturin/q121-16-8/attempt-002/atomic-parent-source-01`. Source commands<=600s
including180s main and90s implementation delegate allowance, plus a prospectively
booked90s for the same delegate's disjoint read-only native-state review after
its writer closes; whole/custody<=1,800s. A new review result may only identify
findings, not modify another writer's files or certify runtime. Aggregate
RSS<=512MiB, one numeric thread, retained<=32MiB, registered pure-test scratch
<=64MiB, disk>=5GiB+128MiB forecast, RAM available>=512MiB. No install, compile,
build, native/JIT/account/optimizer/fit, network, benchmark, CI or release.
Keep every failed attempt and all prior costs; a new failure is saved before
narrow prospective recovery, never a blind financial retry.

Seal only after all writers finish. Verify affected source/pure/negative tests,
architecture/docs, host ownership, exact registered scratch cleanup and inherited
protected custody. Capture genuine preimages of every changed protected file
before edits. Preserve original310/96 manifests, historic receipts, artifacts,
alpha/data/offline dependencies, R04UNKNOWN/R05INCONCLUSIVE and the unrelated
owner plan hunk. Scope does not reopen16.6or any completed study.
