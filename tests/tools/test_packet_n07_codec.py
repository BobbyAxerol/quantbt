"""Independent authored tables through the opt-in full transport, never native."""
import pytest

from tools.q121_runtime.packet_public import codec_v2, requests
from tools.q121_runtime.packet_public.n07_audit import audit
from tools.q121_runtime.packet_public.n07_facts import purposes
from tools.q121_runtime.packet_public.n07_getters import result


@pytest.mark.parametrize("case,variant,retention", tuple(
    (x["case"], x["variant"], x["retention"]) for x in purposes()))
def test_complete_authored_packet_roundtrip(tmp_path, case, variant, retention):
    request = requests.build(case, variant=variant, retention=retention)
    value = result(case, variant=variant, retention=retention)
    packet = codec_v2.write(tmp_path/"packet", value, case=case, request=request)
    report = audit(case, packet, variant=variant, retention=retention, request=request)
    assert report["status"] == "PASS_COMPLETE_AUTHORED_GETTER_TREE"
    assert report["whole_packet_native_qualified"] is False
    assert packet.manifest["payloads"]["header"]["raw_bytes"] <= 256*1024
    assert len(packet.manifest["arrays"]) <= 256
    assert sum(x["raw_bytes"] for x in packet.manifest["payloads"].values()) <= 4*1024**2
