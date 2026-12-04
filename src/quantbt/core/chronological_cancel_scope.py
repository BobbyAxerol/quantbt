"""Pure source-metadata preparation for native chronological CANCEL_ALL.

Relations identify possible creators, not accepted or live orders. The native
owner applies standard filters and checks actual OrderState.command_index.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from numbers import Integral

import numpy as np

from .orders import OrderAction, OrderCommand


CANCEL_CREATOR_SCOPE_SCHEMA = "quantbt.native_event.cancel_creator_scope.v1"
MAX_CANCEL_SCOPE_RELATION_ELEMENTS = 1_000_000
MAX_CANCEL_SCOPE_ROWS = 1_000_000
MAX_CANCEL_SCOPE_COMPARISONS = 10_000_000
_U32_MAX = 2**32 - 1
_METADATA_KEYS = ("campaign_id", "cycle_id", "level_id")


def _source_index(value: object) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise TypeError("source index must be a nonboolean integer")
    result = int(value)
    if not 0 <= result <= _U32_MAX:
        raise ValueError("source index must be in 0..u32max")
    return result


def _command(value: object) -> OrderCommand:
    if type(value) is not OrderCommand:
        raise TypeError("expected an exact OrderCommand")
    if type(value.action) is not OrderAction:
        raise TypeError("command action must be an OrderAction")
    if not isinstance(value.metadata, Mapping):
        raise TypeError("command metadata must be a mapping")
    return value


def _i64_array(value: object, name: str, maximum: int) -> np.ndarray:
    if type(value) is not np.ndarray or value.dtype != np.dtype(np.int64):
        raise TypeError(f"{name} must be an exact int64 ndarray")
    if value.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if value.size > maximum:
        raise ValueError(f"{name} exceeds the cancel scope element cap")
    return np.frombuffer(value.tobytes(order="C"), dtype=np.int64)


@dataclass(frozen=True, slots=True)
class CancelCreatorScopeV1:
    """Bytes-backed immutable CSR relation, with present-empty rows allowed.

    The canonical SHA256 input is the ASCII schema followed by NUL, then each
    array in field order: its unsigned little-endian 64-bit element count and
    its signed little-endian 64-bit values. No account state enters identity.
    """

    command_indices: np.ndarray = field(repr=False, compare=False)
    offsets: np.ndarray = field(repr=False, compare=False)
    creator_indices: np.ndarray = field(repr=False, compare=False)
    schema: str = field(default=CANCEL_CREATOR_SCOPE_SCHEMA, init=False)
    fingerprint: str = field(init=False)

    def __post_init__(self) -> None:
        commands = _i64_array(self.command_indices, "command_indices", MAX_CANCEL_SCOPE_ROWS)
        offsets = _i64_array(self.offsets, "offsets", MAX_CANCEL_SCOPE_ROWS + 1)
        creators = _i64_array(
            self.creator_indices, "creator_indices", MAX_CANCEL_SCOPE_RELATION_ELEMENTS
        )
        if commands.size == 0:
            raise ValueError("cancel scope requires at least one row; use None for no scopes")
        for name, values in (("command_indices", commands), ("creator_indices", creators)):
            if np.any(values < 0) or np.any(values > _U32_MAX):
                raise ValueError(f"{name} must contain IDs in 0..u32max")
        if np.any(commands[1:] <= commands[:-1]):
            raise ValueError("command_indices must be strictly increasing")
        if offsets.size != commands.size + 1:
            raise ValueError("offsets must contain one more element than command_indices")
        if offsets[0] != 0 or offsets[-1] != creators.size:
            raise ValueError("offsets must start at zero and end at the creator count")
        if np.any(offsets[1:] < offsets[:-1]):
            raise ValueError("offsets must be monotone")
        if creators.size > 1:
            # Adjacent IDs may restart only at an actual CSR row boundary.
            invalid = creators[1:] <= creators[:-1]
            boundaries = offsets[1:-1]
            boundaries = boundaries[(boundaries > 0) & (boundaries < creators.size)]
            invalid[boundaries - 1] = False
            if np.any(invalid):
                raise ValueError("each creator row must be strictly sorted and unique")

        digest = sha256(self.schema.encode("ascii") + b"\0")
        for name, values in (
            ("command_indices", commands), ("offsets", offsets), ("creator_indices", creators)
        ):
            object.__setattr__(self, name, values)
            digest.update(int(values.size).to_bytes(8, "little"))
            digest.update(values.astype("<i8", copy=False).tobytes())
        object.__setattr__(self, "fingerprint", digest.hexdigest())

    def as_native(self) -> dict[str, np.ndarray]:
        """Return only the three readonly CSR arrays required by the native ABI."""
        return {
            "command_indices": self.command_indices,
            "offsets": self.offsets,
            "creator_indices": self.creator_indices,
        }

    def __copy__(self) -> CancelCreatorScopeV1:
        return type(self)(self.command_indices, self.offsets, self.creator_indices)

    def __deepcopy__(self, memo: dict) -> CancelCreatorScopeV1:
        result = self.__copy__()
        memo[id(self)] = result
        return result

    def __reduce__(self):
        # NumPy's own pickle/copy reconstruction need not preserve readonly flags.
        return type(self), (self.command_indices, self.offsets, self.creator_indices)


def requires_extra_cancel_scope(command: OrderCommand) -> bool:
    """Whether a CANCEL_ALL needs the opt-in source-creator relation."""
    command = _command(command)
    return command.action is OrderAction.CANCEL_ALL and (
        command.tag is not None
        or command.tag_prefix is not None
        or any(key in command.metadata for key in _METADATA_KEYS)
    )


def _different(left: object, right: object) -> bool:
    result = left != right
    if not isinstance(result, (bool, np.bool_)):
        raise TypeError("cancel scope comparison must produce a scalar boolean")
    return bool(result)


def matches_extra_cancel_scope(cancel: OrderCommand, target: OrderCommand) -> bool:
    """Match only tag/prefix and scoped metadata, using the Python predicate.

    Standard symbol/side/type/parent/group/OCO filtering belongs to native.
    Metadata presence on the cancel selects a filter; target lookup uses .get,
    so a missing target key and explicit None compare identically.
    """
    cancel, target = _command(cancel), _command(target)
    if cancel.tag is not None and _different(cancel.tag, target.tag):
        return False
    if cancel.tag_prefix is not None:
        if isinstance(target.tag, np.ndarray):
            raise TypeError("cancel scope prefix requires a scalar target tag")
        if not (target.tag or "").startswith(cancel.tag_prefix):
            return False
    for key in _METADATA_KEYS:
        if key in cancel.metadata and _different(cancel.metadata.get(key), target.metadata.get(key)):
            return False
    return True


def compile_cancel_creator_scopes(
    commands: Iterable[tuple[int, OrderCommand]],
    creators: Mapping[int, OrderCommand],
) -> CancelCreatorScopeV1 | None:
    """Compile all supplied SOURCE creator metadata, never a live-order snapshot.

    Only scoped CANCEL_ALL rows enter the relation. Every command ID is unique;
    creator entries must be PLACE/REPLACE, including earlier or future sources
    regardless of acceptance. AMEND never contributes creator metadata.
    """
    if not isinstance(creators, Mapping):
        raise TypeError("creators must be a source-index mapping")
    scoped: list[tuple[int, OrderCommand]] = []
    seen: set[int] = set()
    for pair in commands:
        try:
            source_index, command = pair
        except (TypeError, ValueError) as error:
            raise TypeError("commands must contain (source_index, OrderCommand) pairs") from error
        index, command = _source_index(source_index), _command(command)
        if index in seen:
            raise ValueError("command source indices must be unique")
        seen.add(index)
        if requires_extra_cancel_scope(command):
            if len(scoped) >= MAX_CANCEL_SCOPE_ROWS:
                raise ValueError("cancel scope row cap exceeded")
            scoped.append((index, command))

    if len(scoped) * len(creators) > MAX_CANCEL_SCOPE_COMPARISONS:
        raise ValueError("cancel scope preparation comparison cap exceeded")
    creator_rows: dict[int, OrderCommand] = {}
    for source_index, command in creators.items():
        index, command = _source_index(source_index), _command(command)
        if command.action not in (OrderAction.PLACE, OrderAction.REPLACE):
            raise ValueError("creator metadata must come from PLACE or REPLACE, not AMEND")
        if index in creator_rows:
            raise ValueError("creator source indices must be unique")
        if len(scoped) * (len(creator_rows) + 1) > MAX_CANCEL_SCOPE_COMPARISONS:
            raise ValueError("cancel scope preparation comparison cap exceeded")
        creator_rows[index] = command
    if not scoped:
        return None

    scoped.sort(key=lambda row: row[0])
    ordered_creators = sorted(creator_rows.items())
    offsets = [0]
    matches: list[int] = []
    for _, cancel in scoped:
        for index, target in ordered_creators:
            if matches_extra_cancel_scope(cancel, target):
                if len(matches) >= MAX_CANCEL_SCOPE_RELATION_ELEMENTS:
                    raise ValueError("cancel scope relation element cap exceeded")
                matches.append(index)
        offsets.append(len(matches))
    return CancelCreatorScopeV1(
        np.asarray([index for index, _ in scoped], dtype=np.int64),
        np.asarray(offsets, dtype=np.int64),
        np.asarray(matches, dtype=np.int64),
    )


__all__ = [
    "CANCEL_CREATOR_SCOPE_SCHEMA",
    "CancelCreatorScopeV1",
    "compile_cancel_creator_scopes",
    "requires_extra_cancel_scope",
    "matches_extra_cancel_scope",
]
