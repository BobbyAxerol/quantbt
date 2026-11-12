"""Lossless manifest reuse only; callers separately authorize source changes."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import stat


SCHEMA = "quantbt.q121165.manifest_reference.v1"
TABLES = ("pins", "historical_stat_identities")
_PREFIX = (".maturin", "q121-16-5", "attempt-001")
_FIELDS = {"manifest_reference", "manifest_delta", "otherentryfields"}


def _json_value(value):
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) in (list, tuple):
        for item in value:
            _json_value(item)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for item in value.values():
            _json_value(item)
        return
    raise ValueError("MANIFEST_JSON_VALUE")


def _tables(entry):
    if type(entry) is not dict or "manifest_reference" in entry:
        raise ValueError("MANIFEST_FULL_ENTRY_REQUIRED")
    if any(type(entry.get(name)) is not dict for name in TABLES):
        raise ValueError("MANIFEST_TABLES_REQUIRED")
    _json_value(entry)


def _parts(reference):
    if isinstance(reference, Path):
        reference = reference.as_posix()
    if type(reference) is not str or "\\" in reference or "\x00" in reference:
        raise ValueError("MANIFEST_REFERENCE_PATH")
    parts = tuple(reference.split("/"))
    if (len(parts) <= len(_PREFIX) or parts[:len(_PREFIX)] != _PREFIX
            or any(part in ("", ".", "..") for part in parts)):
        raise ValueError("MANIFEST_REFERENCE_PATH")
    return parts


def _read(root, parts):
    try:
        root = Path(root)
        if not root.is_absolute() or ".." in root.parts:
            raise ValueError("MANIFEST_ROOT_PATH")
        # Walk descriptors without following symlinks, including root ancestors.
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        with ExitStack() as stack:
            fd = os.open(root.anchor, flags)
            stack.callback(os.close, fd)
            for part in (*root.parts[1:], *parts[:-1]):
                fd = os.open(part, flags, dir_fd=fd)
                stack.callback(os.close, fd)
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=fd)
            stack.callback(os.close, fd)
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("MANIFEST_REFERENCE_REGULAR_FILE")
            stream = stack.enter_context(os.fdopen(fd, "rb", closefd=False))
            return stream.read()
    except (OSError, TypeError) as exc:
        raise ValueError("MANIFEST_REFERENCE_UNREADABLE") from exc


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("MANIFEST_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _reference(root, relativepath, expected=None):
    raw = _read(root, _parts(relativepath))
    sha = hashlib.sha256(raw).hexdigest()
    if expected is not None and sha != expected:
        raise ValueError("MANIFEST_REFERENCE_HASH_CHANGED")
    try:
        entry = json.loads(raw, object_pairs_hook=_object)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("MANIFEST_REFERENCE_JSON") from exc
    _tables(entry)
    return entry, sha


def _same(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return left.keys() == right.keys() and all(
            _same(value, right[key]) for key, value in left.items())
    if type(left) in (list, tuple):
        return len(left) == len(right) and all(map(_same, left, right))
    if type(left) is float:
        return left.hex() == right.hex()
    return left == right


def pack(entry: dict, root: Path, reference: str | Path) -> dict:
    """Copy entry into a compact record referencing a full, retained JSON file.

    Reference paths are canonical root-relative paths below attempt-001.
    Table changes are set-only; this codec does not authorize those changes.
    Tuples, like the existing writer's test roster, are JSON-encodable inputs.
    """
    _tables(entry)
    parts = _parts(reference)
    previous, sha = _reference(root, "/".join(parts))
    delta = {}
    for name in TABLES:
        if previous[name].keys() - entry[name].keys():
            raise ValueError("MANIFEST_REMOVED_TABLE_KEYS: " + name)
        delta[name] = {key: deepcopy(value) for key, value in entry[name].items()
                       if key not in previous[name] or not _same(value, previous[name][key])}
    return dict(manifest_reference=dict(schema=SCHEMA, relativepath="/".join(parts), sha256=sha),
                manifest_delta=delta,
                otherentryfields=deepcopy({key: value for key, value in entry.items()
                                          if key not in TABLES}))


def expand(compact: dict, root: Path) -> dict:
    """Authenticate a compact v1 record and reconstruct its full entry.

    Full legacy entries are deliberately not accepted. No file is written.
    """
    if type(compact) is not dict or compact.keys() != _FIELDS:
        raise ValueError("MANIFEST_COMPACT_SCHEMA")
    ref = compact["manifest_reference"]
    if (type(ref) is not dict or ref.keys() != {"schema", "relativepath", "sha256"}
            or ref["schema"] != SCHEMA or type(ref["relativepath"]) is not str):
        raise ValueError("MANIFEST_COMPACT_REFERENCE_SCHEMA")
    sha = ref["sha256"]
    if (type(sha) is not str or len(sha) != 64
            or any(char not in "0123456789abcdef" for char in sha)):
        raise ValueError("MANIFEST_COMPACT_REFERENCE_SHA256")
    delta, other = compact["manifest_delta"], compact["otherentryfields"]
    if (type(delta) is not dict or delta.keys() != set(TABLES)
            or any(type(delta[name]) is not dict for name in TABLES)):
        raise ValueError("MANIFEST_COMPACT_DELTA_TABLES")
    if (type(other) is not dict or set(other) & {*TABLES, "manifest_reference"}):
        raise ValueError("MANIFEST_COMPACT_OTHER_FIELDS")
    _json_value(compact)
    previous, _ = _reference(root, ref["relativepath"], sha)
    entry = deepcopy(other)
    for name in TABLES:
        entry[name] = previous[name]
        entry[name].update(deepcopy(delta[name]))
    return entry
