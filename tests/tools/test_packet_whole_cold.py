import pytest

from tools.q121_runtime.packet_public import codec, requests
from tools.q121_runtime.packet_public.whole_golden import result
from tools.q121_runtime.packet_public.whole_cold import check
from tools.q121_runtime.limited165.combined_goldens import _frozen


def packet(tmp_path, value=None):
    return codec.write(tmp_path/"packet", result() if value is None else value,
        case="G03", request=requests.build("G03"), proof_kind="synthetic_test")


def test_matching_financial_frontier_history_through_closing(tmp_path):
    p = packet(tmp_path)
    report = check(p, requests.build("G03"))
    assert report["financial"]["accounting"]["original_fills"] == 3
    assert report["financial"]["accounting"]["financial_postings"] == 22
    assert report["terminal_nav"] == 2002 and report["samples"] == 23
    assert report["whole_packet_qualified"] is False
    assert p.manifest["provenance"]["kind"] == "synthetic_test"


@pytest.mark.parametrize("field", ("nav", "wallet_counts", "clocks"))
def test_history_corruption_is_not_hidden_by_valid_boundary(tmp_path, field):
    p = packet(tmp_path)
    values = p.result.observation_history.buffers[field]
    changed = values.copy()
    changed.reshape(-1)[-1] += 1
    p.result.observation_history.buffers[field] = _frozen(changed, values.dtype,
        values.shape[1] if values.ndim == 2 else 1, matrix=values.ndim == 2)
    with pytest.raises(ValueError, match="history|closing"):
        check(p, requests.build("G03"))


def test_post_boundary_release_corruption_is_rejected(tmp_path):
    value = result()
    counts = value.native.posting_counts.copy()
    counts[-1] += 1
    value.native.posting_counts = _frozen(counts, "int64")
    p = packet(tmp_path, value)
    with pytest.raises(ValueError, match="reserve|wallet|principal|continuity"):
        check(p, requests.build("G03"))
