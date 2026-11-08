"""Archive original native outputs, not only synthetic serialization records."""
import json

import numpy as np

from tests.financial_wfo_q121163.test_public_carry import run
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive
from tools.q121_runtime.wfo163_study_reporting import account_parity, retain_account, save


def test_actual_native_carry_outputs_roundtrip_before_reporting(tmp_path):
    score, audit = run("score"), run("audit")
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=4*1024**2, codec="xz")
    retain_account(archive, "score", score)
    retain_account(archive, "audit", audit)
    for label, original in (("score", score), ("audit", audit)):
        payload = archive.read(label).to_records()[0]["payload"]
        np.testing.assert_array_equal(payload["native"]["balance_counts"], original.native.balance_counts)
        np.testing.assert_array_equal(payload["score"]["nav"], original.score.nav)
        assert payload["score"]["original_fill_count"] == 2
        assert payload["observations"]
    assert account_parity(score, audit)["status"] == "PASS"
    save(tmp_path/"report.json", dict(metrics=score.full_report(), archive=archive.manifest()))
    restored = json.loads((tmp_path/"report.json").read_text())
    assert restored["metrics"]["raw_sharpe"] == score.score.raw_sharpe
