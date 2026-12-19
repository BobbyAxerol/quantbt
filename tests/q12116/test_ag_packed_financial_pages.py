"""AG91. Check packed data against the original paged owner."""

from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_packed_archive as packed
from tests.q12116.test_hedge_order_lifecycle import hedge_case, run_hedge


def test_hedge_audit_retained_with_every_row_and_identity(tmp_path):
    live = run_hedge(hedge_case())
    header = live.financial_audit_metadata()
    assert header["sections"]["account.fees"] == 2
    out = tmp_path / "cold"
    wrapper = SimpleNamespace(native=live.native, metadata={}, observation_history=None)
    manifest = packed.write_output(
        out,
        wrapper,
        binding={"case": "hedge"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"]
    saved = packed.read_output(
        out, manifest_sha256=manifest["manifest_sha256"]
    ).result.native
    assert saved.financial_audit_metadata_v1 == header
    pages = saved.financial_audit_page_v1
    assert set(pages) == set(header["sections"])
    for section, count in header["sections"].items():
        assert pages[section] == [
            live.financial_audit_page(section, start, limit=1)
            for start in range(max(count, 1))
        ]


@pytest.mark.parametrize("mutation", ["owner", "truncate", "oversize", "partial"])
def test_invalid_page_never_qualifies(mutation):
    live = run_hedge(hedge_case())
    header = live.financial_audit_metadata()
    if mutation == "oversize":
        header["sections"]["account.fees"] = 4097
    if mutation == "partial":
        header["capture_status"] = "PARTIAL"

    def read(*args):
        assert mutation in ("owner", "truncate")
        page = live.financial_audit_page(*args)
        if mutation == "owner":
            page["account_owner"] += 1
        else:
            page["rows"] = []
        return page

    with pytest.raises(ValueError, match="financial"):
        packed._retained_pages(read, header)
