"""Create or verify the local file manifest. Run from project root after the study."""

from pathlib import Path
from hashlib import sha256
import sys

root = Path(__file__).resolve().parent
manifest = root / "files.sha256"


def digest(p):
    h = sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def entries():
    for p in sorted(root.rglob("*")):
        if p == manifest or not p.is_file():
            continue
        if any(
            s.startswith(".") and s != ".gitignore" or s == "__pycache__"
            for s in p.relative_to(root).parts
        ):
            continue
        if p.name.endswith(("-wal", "-shm", ".tmp")):
            continue
        yield digest(p) + "  " + p.relative_to(root.parent).as_posix()


if __name__ == "__main__":
    lines = list(entries())
    if "--create" in sys.argv:
        with manifest.open("x") as f:
            f.write("\n".join(lines) + "\n")
    else:
        expected = manifest.read_text().splitlines()
        if expected != lines:
            print(sorted(set(expected).symmetric_difference(lines))[:10])
            raise SystemExit("Local evidence has changed")
    print(len(lines), digest(manifest))
