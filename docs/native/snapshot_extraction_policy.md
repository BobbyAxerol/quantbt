# Frozen Native Snapshot Extraction

The unpublished Q121 candidate makes the existing PyO3 0.29 owned-extraction
contract explicit for five frozen work snapshots. It does not introduce a new
account, endpoint, schema, capability, default or economic calculation.

| Python Class | Rust Owned Extraction |
|---|---|
| `NativeSignalWfoWorkSnapshotV1` | Clone the immutable snapshot's `Arc` |
| `NativeTargetWfoWorkSnapshotV1` | Clone the immutable snapshot's `Arc` |
| `NativeActualWorkBatchCore` | Clone the immutable batch's `Arc` |
| `FinancialActualWorkCore` | Copy scalar and optional snapshot values |
| `FinancialBarControllerWorkCoreV1` | Copy scalar and optional controller values |

Rust `FromPyObject` extraction is not Python `copy`, `deepcopy`, serialization
or pickle support. Extracting `Py<T>` retains the Python wrapper; `PyRef<T>` and
`PyClassGuard<T>` borrow it. Owned extraction may intentionally extend the
immutable payload's lifetime. It does not share a mutable runtime/account,
order book, strategy or RNG between runs. Existing classes explicitly opting
out with `skip_from_py_object` remain opted out.

The explicit `from_py_object` implementation preserves the previous blanket
Clone implementation. Its extraction error is `PyClassGuardError`; callers
needing Python exception classification convert it through `PyErr::from`.
Wrong dictionaries and other wrappers remain rejected. Frozen wrapper fields
cannot be assigned, and detached dictionary projections do not mutate them.

Five direct compiled tests cover borrowed/owned extraction, all three Arc
pointer identities/refcounts, final Weak release, scalar/optional isolation and
wrong-type rejection. The full affected 250-test FFI executable and one exact
default native wheel also passed. [Qualification report](../upgrades/q121-16/SNAPSHOT_CLONE_POLICY_REPORT.md).

This is bounded compatibility evidence, not universal leak freedom, Python
copy/pickle support or a new account/performance qualification. Historical
wheel receipts retain their original binary identities. Final-source formatting,
affected artifact/installed consumers and release handoff remain Q121-16.8;
this document does not claim a final installed core/native pair.
