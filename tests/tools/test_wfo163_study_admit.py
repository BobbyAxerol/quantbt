"""A reviewed source successor is not a blanket financial-unchanged waiver."""
import hashlib

import pytest

from tools.q121_runtime.wfo163_study_admit import verify_control_sources


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def fixture(tmp_path):
    path = tmp_path/"src/quantbt/walkforward.py"
    path.parent.mkdir(parents=True)
    path.write_text("new approved guard")
    other = tmp_path/"src/account.py"
    other.write_text("original account")
    production = {"src/quantbt/walkforward.py": digest("old guard"),
        "src/account.py": digest("original account")}
    amendment = dict(status="OWNER_APPROVED_NARROW_PREFLIGHT_EXTENSION",
        source="src/quantbt/walkforward.py", before_sha256=digest("old guard"),
        after_sha256=digest("new approved guard"))
    return production, amendment


def test_exact_guard_successor_preserves_all_other_control_dependencies(tmp_path):
    production, amendment = fixture(tmp_path)
    assert verify_control_sources(tmp_path, production, amendment)["unchanged_members"] == 1


@pytest.mark.parametrize("mutation", ["account", "guard", "predecessor", "approval"])
def test_unreviewed_or_unbound_source_changes_fail_closed(tmp_path, mutation):
    production, amendment = fixture(tmp_path)
    if mutation == "account":
        (tmp_path/"src/account.py").write_text("different accounting")
    elif mutation == "guard":
        (tmp_path/"src/quantbt/walkforward.py").write_text("different guard")
    elif mutation == "predecessor":
        production[amendment["source"]] = digest("unqualified prior source")
    else:
        amendment["status"] = "PROPOSED"
    with pytest.raises(ValueError):
        verify_control_sources(tmp_path, production, amendment)
