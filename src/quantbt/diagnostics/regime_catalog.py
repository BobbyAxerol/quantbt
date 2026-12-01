"""Shared content-bound grants for retained regime diagnostics."""

from quantbt.mode5.dossier.evidence import EvidenceCatalog

from .access import AccessWitness
from .identity import digest


def _is_sha256(value):
    return (type(value) is str and len(value) == 64
            and all(character in "0123456789abcdef" for character in value))


def bind_regime_evidence_source(artifact_sha256, *, role, start_ns, end_ns, ready_ns):
    """Identify the exact retained source revision for a policy grant."""
    if not _is_sha256(artifact_sha256):
        raise ValueError("exact source SHA-256 required")
    clocks = dict(role=role, start_ns=start_ns, end_ns=end_ns, ready_ns=ready_ns)
    manifest_id = digest(dict(schema="quantbt.ri.regime_catalog_source.v1", sha256=artifact_sha256, **clocks))
    return AccessWitness(manifest_id, **clocks)


def require_regime_catalog_sources(catalog, access, *refs):
    if not isinstance(catalog, EvidenceCatalog):
        raise TypeError("verified EvidenceCatalog required")
    sources = {entry["source_id"]: entry for entry in catalog.manifest.data["sources"]}
    for ref in refs:
        if (type(ref) is not dict or set(ref) != {"source", "pointer", "sha256"}
                or any(type(value) is not str for value in ref.values()) or ref["source"] not in sources):
            raise ValueError("exact registered catalog references required")
    if len({ref["source"] for ref in refs}) != len(refs) or len({ref["sha256"] for ref in refs}) != len(refs):
        raise ValueError("separate registered sources required")
    # verify_current checks every source, so recheck each current grant first.
    witnesses = {name: AccessWitness(**entry["witness"]) for name, entry in sources.items()}
    for witness in witnesses.values():
        access.require(witness)
    requested = []
    for ref in refs:
        source = sources[ref["source"]]
        witness = witnesses[ref["source"]]
        if source["sha256"] != ref["sha256"]:
            raise ValueError("catalog reference digest mismatch")
        expected = bind_regime_evidence_source(
            source["sha256"], role=witness.role, start_ns=witness.start_ns,
            end_ns=witness.end_ns, ready_ns=witness.ready_ns,
        )
        if witness != expected:
            raise PermissionError("catalog grant must bind the exact source bytes, role and clocks")
        requested.append(witness)
    return tuple(requested)
