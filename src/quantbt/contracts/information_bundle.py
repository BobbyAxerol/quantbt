"""Explicit scalar mini-row lowering to the shared information selector."""

from .data import MAX_MINI_ROWS, _check, _items
from ._shared import content_digest
from .information import InformationKeyV1, InformationRevisionV1, InformationViewV1


def information_from_bundle(bundle, mappings):
    from .bundle import QualifiedMiniBundle, _verified_content
    _check(type(bundle) is QualifiedMiniBundle, "INVALID_SCHEMA", "bundle", "expected exact byte-owned mini bundle")
    manifest, verified_rows, _, witness = _verified_content(bundle.manifest_bytes, bundle.rows_bytes, bundle.request)
    entries = _items(mappings, "information_mappings", MAX_MINI_ROWS)
    rows = {row.record_id: row for row in verified_rows}
    layers = {(layer.instrument_id, layer.kind, layer.role): layer for layer in manifest.layers}
    keys, revisions, seen = [], [], set()
    for entry in entries:
        pair = _items(entry, "information_mapping", 2)
        _check(len(pair) == 2 and type(pair[1]) is InformationKeyV1,
               "INVALID_SCHEMA", "information_mapping", "expected record ID and exact information key")
        record_id, key = pair
        _check(type(record_id) is str and record_id in rows and record_id not in seen,
               "INVALID_INFORMATION_MAPPING", "record_id", "map an existing row once")
        seen.add(record_id); row = rows[record_id]; layer = layers[row.key]
        _check(row.kind in ("funding_rate", "fx", "borrow_rate", "borrow_capacity") and row.available_ns is not None,
               "UNSUPPORTED_INFORMATION_MAPPING", "kind", "only available existing scalar information kinds are supported")
        _check((key.instrument_id, key.kind, key.role, key.unit, key.clock_role, key.source_id) ==
               (row.instrument_id, row.kind, row.role, row.unit, row.clock_role, manifest.dataset_id),
               "INFORMATION_IDENTITY_MISMATCH", "key", "do not promote roles or change source/units")
        _check(key.basis_ref == (layer.rate_basis if layer.rate_basis is not None else layer.profile_id)
               and key.max_staleness_ns <= layer.max_staleness_ns
               and key.allow_negative_borrow_rate == layer.allow_negative_borrow_rate,
               "INFORMATION_POLICY_MISMATCH", "key", "explicit basis/profile, age and signed-rate policy must match source")
        if key not in keys:
            keys.append(key)
        revisions.append(InformationRevisionV1(key, record_id, record_id, 0, row.payload["value"],
            row.event_ns, row.effective_from_ns, row.effective_to_ns, row.known_ns, row.available_ns,
            row.received_ns, observation=row.observation))
    return InformationViewV1(tuple(keys), tuple(revisions), content_digest(witness))
