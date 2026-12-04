"""Cold actor-relative cancel-clock proof, no replay of the completed owner."""
import json

from tools.q121_runtime.final164 import control as c
from tools.q121_runtime.pilot164.packet import read_packet
import test_runtime_ownership as ownership


def test_saved_cancel_money_and_exchange_versus_client_clocks():
    intent=json.loads((c.LANE/"native-session-intents/045.json").read_text())
    assert intent["binding"]["key"] == "u09-financial-order-cancel"
    assert intent["binding"]["entry_sha256"] == "e34c49bdc3652ff5a92f7bcb571b8a87d32305f9c61662645f358dc9f957efb5"
    result=read_packet(c.ROOT/intent["output"],store_root=c.LANE/"blobs",binding=intent["binding"])
    ownership._partial(result.native,canceled=True)
    ownership._cancel_clocks(result.native)
