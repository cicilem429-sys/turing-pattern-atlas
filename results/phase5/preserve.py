"""Checksums only; does not modify evidence."""

import sys
from phase5.core import R, sha, save


def prior():
    paths = [
        *sorted(R.parent.glob("acceptance_v*/*.sha256")),
        R.parent / "phase3/checks/files.sha256",
        R.parent / "phase4/archive/files.sha256",
    ]
    summary = {}
    for p in paths:
        ls = p.read_text().splitlines()
        bad = []
        for line in ls:
            h, fn = line.split(maxsplit=1)
            x = R.parent / fn
            if not x.exists() or sha(x) != h:
                bad.append(fn)
        summary[str(p.relative_to(R.parent))] = dict(records=len(ls), mismatch=bad)
    print(summary)
    save("archive/preserved.json", summary)


def seal():
    assert (R / "qc.json").exists()
    target = R / "archive/files.sha256"
    with target.open("w") as fp:
        for p in sorted(R.rglob("*")):
            if (
                p.is_file()
                and p != target
                and not set(p.parts).intersection(
                    {".mpl", "__pycache__", ".DS_Store", ".preview.png"}
                )
                and not p.name.endswith(("-wal", "-shm", ".tmp"))
            ):
                fp.write(sha(p) + "  " + str(p.relative_to(R.parent)) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["seal"]:
        seal()
    else:
        prior()
