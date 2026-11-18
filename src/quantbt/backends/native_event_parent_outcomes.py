"""Session-owned parent facts, independent of optional terminal-order reporting."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ParentOutcomeFacts:
    primary_id: str
    ever_filled: bool = False
    full_fill_reached: bool = False
    terminal: bool = False


class ParentOutcomeStore:
    """Latest accepted alias bindings; a replacement starts a fresh revision.

    Retention is O(accepted named revisions), not O(active orders). No command,
    metadata, strategy or account object is kept by this owner.
    """

    def __init__(self):
        self._aliases: dict[str, ParentOutcomeFacts] = {}
        self._records: list[ParentOutcomeFacts] = []

    def register(self, primary_id: str | None, aliases: tuple[str, ...]) -> ParentOutcomeFacts | None:
        if not primary_id:
            return None
        facts = ParentOutcomeFacts(primary_id)
        self._records.append(facts)
        for alias in aliases:
            self._aliases[alias] = facts
        return facts

    def lookup(self, alias: str | None) -> ParentOutcomeFacts | None:
        return self._aliases.get(alias) if alias else None

    @property
    def record_count(self) -> int:
        return len(self._records)

    @property
    def alias_count(self) -> int:
        return len(self._aliases)

    def clear(self) -> None:
        self._aliases.clear()
        self._records.clear()
