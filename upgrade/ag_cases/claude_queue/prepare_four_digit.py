"""Prepare the four-digit review queue without touching active three-digit jobs.

Run from the integration worktree. Both queues use the same lane and ID locks.
The reviewer's existing seal helper is a pinned local input, outside Git.
"""
import hashlib
from pathlib import Path

QUEUE = Path("upgrade/ag_cases/claude_queue")
REVIEW = Path(".maturin/claude-review-01")
OUTPUT = REVIEW / "four_digit"
PINS = {
    QUEUE / "claude_next.sh": "0e346210038875d0e45b950dd681fa93f672e3410f3a8fe97fb3ceb1b405ac31",
    QUEUE / "claude_installed_roles.sh": "3cd61b52b4b247d440f113712e9ae8ef6a2ab1850425f3f5dc5771ed23905ca2",
    REVIEW / "seal4.py": "1d866b5015ab4bfd99887a9031fb960d13880228ca0de4c68bf7eb65cda44401",
}


def render(source: Path, digest: str) -> str:
    data = source.read_bytes()
    if source.is_symlink() or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Review the changed input {source} before generating a new queue")
    text = data.decode()
    if source.suffix == ".sh":
        return text.replace("Three-digit", "Four-digit").replace(
            "CL(1[4-9][0-9]|[2-9][0-9]{2})", "CL[1-9][0-9]{3}"
        )
    # Keep all attempt and receipt paths relative to the original review root.
    return (
        text.replace("three-digit", "four-digit")
        .replace("CL140", "CL1000")
        .replace(str(QUEUE), str(OUTPUT))
        .replace("D = Path(__file__).resolve().parent", "D = Path(__file__).resolve().parent.parent")
        .replace("import hashlib,", "import re, hashlib,")
        .replace(
            'r = D / "receipts" / name',
            'if not re.fullmatch(r"CL[1-9][0-9]{3}-(?:0[1-9]|[1-9][0-9])", name):\n'
            '    raise ValueError("Invalid attempt ID")\nr = D / "receipts" / name',
        )
    )


def main() -> None:
    if REVIEW.is_symlink() or OUTPUT.is_symlink():
        raise ValueError("Unexpected review path")
    outputs = {OUTPUT / src.name: render(src, pin) for src, pin in PINS.items()}
    OUTPUT.mkdir(exist_ok=True)
    for target, text in outputs.items():
        if target.is_symlink():
            raise ValueError(target)
        if not target.exists():
            with target.open("x") as stream:
                stream.write(text)
        if target.read_bytes() != text.encode():
            raise ValueError(f"Refusing to replace existing file {target}")
        print(hashlib.sha256(text.encode()).hexdigest(), target, sep="  ")


if __name__ == "__main__":
    main()
