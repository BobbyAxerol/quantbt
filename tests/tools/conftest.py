"""Keep the local final-grant self-test out of ungranted test execution."""
import os
from pathlib import Path

import pytest


def pytest_collection_modifyitems(items):
    if os.environ.get("Q121_FINAL164_ENTRY"):
        return
    target=Path(__file__).with_name("test_final164_control.py")
    marker=pytest.mark.skip(reason="local retained-source grant required; not public artifact proof")
    for item in items:
        if Path(item.path)==target:
            item.add_marker(marker)
