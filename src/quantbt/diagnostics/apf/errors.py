"""Typed read-only APF failures; no implicit downgrade or simulation fallback."""


class EvidenceError(ValueError):
    """Malformed, conflicting or unqualified source evidence."""


class ArchiveSecurityError(EvidenceError):
    """A source or export escapes its declared read/write budget or root."""


class EvidenceConflict(EvidenceError):
    """One immutable identity resolves to different content."""


class ResourceLimit(EvidenceError):
    """A complete result cannot be produced inside the caller's budget."""
