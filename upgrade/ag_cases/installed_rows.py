"""Match installed and submitted pytest outcomes without splitting parameter IDs."""

from pathlib import PurePosixPath


def normalized_rows(rows):
    """Discard only the relocated module directory, preserving the full test suffix."""
    result = {}
    for row in rows:
        module, separator, suffix = row["test_id"].partition("::")
        if not separator or not suffix or not module.endswith(".py"):
            raise ValueError("invalid pytest node ID")
        key = PurePosixPath(module).name + separator + suffix
        if key in result:
            raise ValueError(f"duplicate normalized node ID {key}")
        result[key] = {k: v for k, v in row.items() if k != "test_id"}
    return result
