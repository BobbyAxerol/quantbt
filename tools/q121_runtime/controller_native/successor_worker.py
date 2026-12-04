"""Fresh staging of the retained wheel and zero-account bootstrap checks."""
import json
import sys

from ..dust164_candidate import stage
from ..packet_native.worker import pure
from .cleanup import cleanup
from .successor import Context, resources, spent, verify
from .worker import candidate, surface


def main():
    context = Context()
    verify(context)
    name = sys.argv[1]
    if name == "pure":
        return pure(context)
    if name == "stage":
        stage(context.prior / "commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="RETAINED_CONTROLLER_WHEEL_ZERO_ACCOUNT_SUCCESSOR")
        candidate(context)
        return 0
    if name == "surface":
        return surface(context)
    if name == "cleanup":
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
        print(json.dumps(value, sort_keys=True))
        return int(value["status"] != "PASS_HOST_VERIFIED_CLEANUP")
    raise ValueError("unregistered successor worker")


if __name__ == "__main__":
    raise SystemExit(main())
