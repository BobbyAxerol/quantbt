"""Read exact synthetic custody members after scratch cleanup; never extract."""
import json
from pathlib import PurePosixPath
import tarfile

from .night_control import ROOT, q, read


def size_records(home):
    wanted = home/"N07/round-02/scratch-custody.tar.gz"
    custody = read(home/"N09/cleanup.json")["custody"]
    rows = [row for row in custody if ROOT/row["path"] == wanted]
    if len(rows) != 1 or wanted.is_symlink() or q.digest(wanted) != rows[0]["sha256"]:
        raise ValueError("synthetic custody archive identity/hash")
    facts, packets, seen = [], [], set()
    with tarfile.open(wanted, "r:gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or member.name in seen:
                raise ValueError("unsafe or duplicate synthetic custody member")
            seen.add(member.name)
            kind = ("facts" if len(path.parts) == 3 and path.parts[0] == "pytest" and path.name == "facts.json"
                    else "packet" if len(path.parts) == 4 and path.parts[0] == "pytest"
                    and path.parts[-2:] == ("packet", "limited-output.json") else None)
            if kind is None:
                continue
            if not member.isfile() or member.size > 2*1024**2:
                raise ValueError("invalid synthetic custody JSON member")
            with archive.extractfile(member) as stream:
                row = json.loads(stream.read())
            (facts if kind == "facts" else packets).append(row)
    if len(facts) != 15 or len(packets) != 15:
        raise ValueError("full fifteen synthetic custody members required")
    return facts, packets
