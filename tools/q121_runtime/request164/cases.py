"""Small prepared-case owner; expected JSON never comes from a native run."""
from dataclasses import dataclass
import json
import re


@dataclass(frozen=True)
class PreparedCase:
    key: str
    tuple_id: str
    request: object
    expected_json: str
    contract_refs: tuple[str, ...]
    comparison: str = "EXACT_COUNTS_LOTS_IDS_CLOCKS_RISK_SUPPORT_ABS_1E_8_REL_1E_12"
    expected_outcome: str = "COMPLETE"

    def __post_init__(self):
        if (self.tuple_id not in {"U04", "U05", "U06", "U07"}
                or not re.fullmatch(self.tuple_id + r"-[a-z0-9-]{1,64}", self.key)
                or type(self.contract_refs) is not tuple or not self.contract_refs):
            raise ValueError("numbered supported case and exact contract references required")
        if type(json.loads(self.expected_json)) is not dict:
            raise ValueError("literal structured expected trace required")
        if self.expected_outcome not in {"COMPLETE", "NATIVE_ERROR", "RISK_UNAVAILABLE"}:
            raise ValueError("explicit future native outcome required")

    @property
    def expected(self):
        return json.loads(self.expected_json)


def expected(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
