# Q121-16.5 - Approved Transitive Reason Review And Native Admission Design

## Authority And Boundaries

Owner approves completion of the source proof and preparation of a **separate**
native admission after `cb00e7b`. Follow the
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16)
and [current result](COMPACT_REGULAR_FILE_REPORT.md). No account/native import,
execution/staging/restore, market decode, build/network, optimizer/CI/release
or phase16.6. No core/Rust, request, financial-output cap or old receipt edit.

This step is source/document review, **not new pytest/native certification**.
Keep the311-case pure target and all earlier failures unchanged. Read only
source and artifact/admission metadata; source inspection can have a wider
over-approximation than the seven exact requests, not a narrower sample.
Tracked review/design metadata<=128KiB; no `.maturin` file or scratch is
created. Its retained ledger remains exactly2,359,296/2,359,296B: documentation
does not authorize additional runtime evidence or hide financial output there.

Carry source842.1328800616669/900s, previous90s grant75.60550743283238/90s and
native577.6772434144054s; no reset. Metadata inspection forecast<=6s, final
source/hash/link/resource verification<=3s and metadata closeout reserve2s,
at most11s within the14.39449256716762s remaining. If the inspection exceeds
its bound, keep its complete output, report HOLD, no automatic rerun. One
reader plus two read-only reviewers; no test/build/decode workers. RSS512MiB,
disk reserve5GiB+512MiB, RAM available512MiB/inodes10,000. No deletion or
claimed reclaimed capacity in this no-scratch review.

## Proof Method

1. Review typed provenance: FinancialError.InvalidInput, reports and package
   reason fields use `&'static str`; registered Python input has no arbitrary
   report/reason/callback ingress. Enumerate all forwarding edges and literals,
   including effective rules, risk and atomic callees. Formatting at the PyErr
   boundary is separate from raw report reasons.
2. Inspect a deliberately wider source set: engine account/orders/session
   plus domain source. Pin **all** files, including test files; only explicit
   `tests`/`test_*`/`*_tests`/`*_test_support`/`*_test_*` path modules are excluded
   from production literal maxima, never from the source-set identity. Inline
   tests remain a conservative part of their containing file.
3. Use the existing installed Pygments Rust lexer to inventory source literals
   (not a Rust compiler or type/reachability proof). Count complete contiguous
   string tokens, excluding doc/char tokens. Encoded source spelling, including
   delimiters/escapes, conservatively exceeds decoded UTF-8 length. Reject no
   data and preserve any >128 candidate for explicit review; a lexical maximum
   alone does not close provenance, macro generation or arbitrary static input.
4. Manual review must separately exclude manufactured dynamic static strings,
   concat/include/env macros and unreviewed imported static reason sources.
   Keep non-ASCII/control/escaped candidates visible. Record the decoder/lexer
   identity and limitations. A new source or request invalidates the scope.
5. Preserve current capture/certificate code and flags. A reviewed proof is a
   premise for future source-bound preflight, **not** a new executable native
   grant. Native admission must include binding and negative/mutation tests
   before staging/account execution; old certificates stay immutable.

## Metadata-Only Source Inventory Command

Run once with `.venv/bin/python -B`, no project/native module import. The
complete JSON stdout is source-review metadata summarized in the review, not
an account packet or a replacement unit-test receipt.

```python
import time
START = time.monotonic()
import hashlib, json, resource
from pathlib import Path
from pygments.lexers.rust import RustLexer
from pygments.token import String, Error
ROOT = Path.cwd()
prefixes = ("rust/crates/quantbt-engine/src/account", "rust/crates/quantbt-engine/src/orders",
    "rust/crates/quantbt-engine/src/session", "rust/crates/quantbt-domain/src")
files = sorted({p for prefix in prefixes for p in (ROOT/prefix).rglob("*.rs")})
pins, maxima, excluded, specials, errors, literals = {}, [], [], [], [], 0
lexer = RustLexer()
for path in files:
    if time.monotonic()-START > 6:
        raise RuntimeError("SOURCE_METADATA_TIME_GUARD_NO_RETRY")
    rel = str(path.relative_to(ROOT))
    data = path.read_bytes(); pins[rel] = hashlib.sha256(data).hexdigest()
    if any(p == "tests" or p.startswith("test_") or p.endswith("_tests")
        or p.endswith("_test_support") or "_test_" in p for p in path.relative_to(ROOT).parts):
        excluded.append(rel); continue
    text, pending, offset, rows = data.decode(), "", 0, []
    def flush():
        global pending, literals
        if pending:
            rows.append((len(pending.encode()), text.count("\n", 0, offset)+1, pending))
            literals += 1; pending = ""
    for at, kind, value in lexer.get_tokens_unprocessed(text):
        if kind in Error:
            errors.append([rel, text.count("\n", 0, at)+1, value])
        if kind in String and kind not in String.Doc and kind not in String.Char:
            if not pending: offset = at
            pending += value
        else:
            flush()
    flush()
    maximum = max(rows, default=(0, 0, ""))
    maxima.append([rel, *maximum])
    for size, line, value in rows:
        if size > 128 or not value.isascii() or "\\" in value or "\n" in value:
            specials.append([rel, size, line, value])
canonical = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
lexer_file = Path(__import__("pygments.lexers.rust", fromlist=["__file__"]).__file__)
print(json.dumps(dict(schema="quantbt.q121165.reason_source_inventory_review.v1",
    kind="LEXICAL_METADATA_NOT_RUST_REACHABILITY_OR_TEST_CERTIFICATE", prefixes=prefixes,
    all_files=len(files), production_files=len(maxima), excluded_test_modules=excluded,
    source_set_sha256=hashlib.sha256(canonical(pins)).hexdigest(), literal_groups=literals,
    maximum=max(maxima, key=lambda r: r[1]), top12=sorted(maxima, key=lambda r: (-r[1], r[0]))[:12],
    special_literals=specials, lexical_errors=errors,
    lexer_file=str(lexer_file.relative_to(ROOT)), lexer_sha256=hashlib.sha256(lexer_file.read_bytes()).hexdigest(),
    seconds=time.monotonic()-START, peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),
    sort_keys=True, allow_nan=False))
```
