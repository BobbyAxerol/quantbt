"""Read a hash-linked custody chain without retaining every decoded generation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def current_image_peak_rss(status: str | None = None) -> int:
    """Use procfs image HWM, not a pre-exec launcher's rusage high-water mark."""
    text = Path('/proc/self/status').read_text() if status is None else status
    values = {}
    for line in text.splitlines():
        fields = line.split()
        if fields and fields[0] in ('VmHWM:', 'VmRSS:'):
            if fields[0] in values or len(fields) != 3 or fields[2] != 'kB' or not fields[1].isascii() or not fields[1].isdecimal():
                raise ValueError('invalid current-image RSS observation')
            values[fields[0]] = int(fields[1]) * 1024
    if set(values) != {'VmHWM:', 'VmRSS:'} or not 0 < values['VmRSS:'] <= values['VmHWM:']:
        raise ValueError('missing or inconsistent current-image RSS observation')
    return values['VmHWM:']


def _read(path: Path, expected: str | None = None):
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if expected is not None and actual != expected:
        raise ValueError('custody layer hash changed: ' + str(path))
    value = json.loads(data)
    if type(value) is not dict:
        raise ValueError('custody layer must be a mapping')
    return value, actual


def read_protected_files(path: Path) -> dict[str, str]:
    """Replay exact deltas; reject changed parents, cycles and invalid mutations."""
    layers = []
    visited = set()
    current, expected = Path(path), None
    while True:
        identity = current.resolve(strict=True)
        if identity in visited or len(layers) >= 4096:
            raise ValueError('custody cycle or layer limit')
        visited.add(identity)
        row, actual = _read(current, expected)
        if 'parent' not in row:
            result = row
            break
        layers.append((current, actual))
        current, expected = Path(row['parent']), row['parent_sha256']
        del row
    for member, sha in reversed(layers):
        row, _ = _read(member, sha)
        for name in row.get('removed_files', ()):
            del result[name]
        result.update(row.get('added_files', {}))
        for name, change in row.get('authorized_changed_files', {}).items():
            if result[name] != change['old']:
                raise ValueError('custody replacement old hash mismatch: ' + name)
            result[name] = change['current']
        del row
    return result
