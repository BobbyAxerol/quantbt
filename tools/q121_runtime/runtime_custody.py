"""Cold result custody controls; never owns financial execution or account state."""
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def capture_returns(service_class, persist, *, ceiling):
    original = service_class.apf
    counts = dict(calls=0)

    def captured(service, *args, **kwargs):
        if counts["calls"] >= ceiling:
            raise ValueError("unregistered APF reduction; no retry")
        counts["calls"] += 1
        result = original(service, *args, **kwargs)
        persist(counts["calls"], result)
        return result

    service_class.apf = captured
    try:
        yield counts
    finally:
        service_class.apf = original


def check_retention(root, limit):
    total = 0
    for path in Path(root).rglob("*"):
        if path.is_symlink():
            raise ValueError("retained symlink is not a complete output")
        if path.is_file():
            total += path.stat().st_size
    if total > limit:
        raise ValueError("complete final output exceeds retained cap; every file kept")
    return total
