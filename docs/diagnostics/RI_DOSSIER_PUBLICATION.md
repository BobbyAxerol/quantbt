# Publish and review a local RI dossier

Use a caller-owned, existing publication directory outside the evidence
archives. The Quick and Research dossier objects export their existing
JSON, Markdown, manifest and commit marker as a complete generation.
The publication directory binds one stream, data role and dossier schema.
A descriptor-relative pointer selects the current generation.

```python
from quantbt.diagnostics.apf.dossier_publication import (
    DossierPublicationV1, inspect_publication_attempt,
    open_published_dossier, publish_dossier,
)

registration = DossierPublicationV1(
    stream_id=stream_id,
    dossier_id=dossier.identity,
    dossier_schema=dossier.data["schema"],
    role=reviewed_role,
    start_ns=source_start_ns,
    source_watermark_ns=reviewed_watermark_ns,
    ready_ns=publication_ready_ns,
)
receipt = publish_dossier(
    publication_root, dossier, registration=registration,
    attempt_id=reviewed_attempt_sha256, expected_previous=previous_attempt_sha256,
    access=diagnostic_access,
)
current = open_published_dossier(
    publication_root, access=diagnostic_access, expected_stream=stream_id,
    min_watermark_ns=reviewed_watermark_ns,
)
```

The reviewer grants the exact `registration.witness.manifest_id` with
its recorded role and a cutoff at or after readiness. A successor
requires the previous generation's grant and attempt ID as well as
its own grant. Use `expected_previous=None` for the first publication.
The caller supplies each reviewed source watermark. It covers the
dossier cutoffs and advances on replacement. Repeating an already
committed attempt with the same metadata returns its receipt.

Authors can still write and readers can still open a single legacy export
using the existing dossier methods. The publication interface adds a
bounded, root-scoped reader and separate release of the `CURRENT` pointer.

## Recover an interrupted attempt

1. Read the last published generation with its expected stream and a
   current diagnostic grant. A partial successor leaves this pointer
   untouched.
2. Diagnose the exact attempted generation with
   `inspect_publication_attempt(publication_root, attempt_id=..., access=...)`.
   `INCOMPLETE` indicates a partial generation. `SEALED_INACTIVE`
   identifies a complete export that is outside the current pointer.
3. Retain the failed attempt. Retry the reviewed registration under a
   fresh attempt ID with the current predecessor. A stale predecessor,
   unchanged watermark, changed stream or denied grant stops publication.
4. Reopen the published generation with its minimum source watermark.
   The reader verifies the intent, manifest hash and all members before
   returning the dossier.

The CLI reads a committed generation using the same policy and returns
the exact dossier JSON.

```bash
python -m quantbt.diagnostics.apf \
  --published-dossier ./publication \
  --publication-access ./viewer-policy.json \
  --publication-stream reviewed-stream \
  --publication-min-watermark 1790812800000000001
```

## Follow an episode or origin to its source

For Quick, call `dossier.review_episode(index, bundle=..., plan=..., access=...,
source_dependencies=...)` with the original account bundle and approved
plan. It returns the retained episode, mark keys with times and sequences,
valid equity, event references when present and the precise unavailable
reason otherwise. `max_marks` bounds the original mark review.

For Research, call `dossier.review_forward_origin(fold_id, catalog=...,
access=...)` with the exact roster and any retained origin registration
and evidence sources. A failed row links to the original decision and
revision plus both operands. A missing observer retains its roster
identity and abstention reason. The source may require a separate grant
from the publication witness.

`quantbt.diagnostics.apf.dossier_review.render_dossier_review(review)`
formats the returned evidence record as Markdown. It reads the reviewed
fields and preserves the original dossier, permissions and verdicts.
