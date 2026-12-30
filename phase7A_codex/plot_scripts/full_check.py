"""Execute historical read-only inspections, redirect all writes to Phase 7A."""

from pathlib import Path
import sys, hashlib, csv, json

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P.parent))
from phase6 import check, old, density


def save(name, value):
    (P / "tables" / name).write_text(old.dump(value))


def table(name, rows):
    with (P / "tables" / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    check.save = old.save = density.save = save
    old.table = density.table = table
    check.main()
    old.main()
    density.process()
    with (P / "tables/file_index.csv").open("w") as out:
        w = csv.writer(out)
        w.writerow(["path", "bytes", "sha256"])
        for base in [
            "patternagent",
            "acceptance_v1",
            "acceptance_v2",
            "phase3",
            "phase4",
            "phase5",
            "phase6",
            "tests",
            ".",
        ]:
            d = P.parent / base
            for p in sorted(d.glob("*") if base == "." else d.rglob("*")):
                if not p.is_file() or any(
                    t.startswith(".") or t == "__pycache__"
                    for t in p.relative_to(P.parent).parts
                ):
                    continue
                w.writerow([p.relative_to(P.parent), p.stat().st_size, old.sha(p)])
