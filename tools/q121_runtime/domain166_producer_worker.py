"""Single action entry for the existing serial financial supervisor."""
import json
import sys

from .domain166_producer_runtime import worker

if __name__ == "__main__":
    print(json.dumps(worker(sys.argv[1]),sort_keys=True),flush=True)
