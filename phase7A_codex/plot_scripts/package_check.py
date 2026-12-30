"""Validate the standalone data pack in a clean temporary folder."""

from pathlib import Path
import hashlib, json, re, shutil, subprocess, sys, tempfile, zipfile
from PIL import Image

P = Path(__file__).resolve().parents[1]


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def main():
    files = sorted(
        p
        for p in P.rglob("*")
        if p.is_file()
        and not any(
            part.startswith(".") or part == "__pycache__"
            for part in p.relative_to(P).parts
        )
        and p.name != "SHA256SUMS"
    )
    assert len(list(P.glob("[0-9][0-9]_*.md"))) == 16
    links = 0
    for p in files:
        if p.suffix in (".png", ".gif", ".jpg"):
            with Image.open(p) as im:
                im.verify()
        if p.suffix == ".npz":
            assert (
                sha(p)
                == json.loads(
                    p.with_name(p.name.replace("end.npz", "m.json")).read_text()
                )["digest"]
            )
        if p.suffix == ".pdf":
            assert p.read_bytes().startswith(b"%PDF")
        if p.suffix == ".json":
            json.loads(p.read_text())
        if p.suffix == ".md":
            for link in re.findall(r"\]\(([^)\n]+)\)", p.read_text()):
                f = (p.parent / link.split("#")[0]).resolve()
                assert f.is_relative_to(P) and f.exists(), (p, link)
                links += 1
        if p.suffix in (".txt", ".py", ".csv", ".json", ".md"):
            assert not re.search(
                r"sk-[a-zA-Z0-9_-]{16,}|Bearer [a-zA-Z0-9_-]{16,}|/Users/[a-zA-Z0-9_-]+/",
                p.read_text(),
            ), p
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        shutil.copytree(P / "tables", d / "tables")
        shutil.copytree(P / "plot_scripts", d / "plot_scripts")
        shutil.copytree(P / "references", d / "references")
        for name in ["statistics7", "portable", "spectrum"]:
            subprocess.run(
                [sys.executable, "-B", "plot_scripts/" + name + ".py"],
                cwd=d,
                check=True,
                stdout=subprocess.DEVNULL,
            )
        for t in [
            "groups",
            "contrasts",
            "target_pairs",
            "prediction_metrics",
            "classification",
        ]:
            assert sha(d / "tables" / (t + ".csv")) == sha(
                P / "tables" / (t + ".csv")
            ), t
    print("portable OK", len(files), links)
    if "--bundle" in sys.argv:
        out = P / "SHA256SUMS"
        out.write_text("".join(f"{sha(p)}  {p.relative_to(P)}\n" for p in files))
        archive = P.with_suffix(".zip")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for p in files + [out]:
                z.write(p, p.relative_to(P.parent))
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
        print(archive.stat().st_size, sha(archive))


if __name__ == "__main__":
    main()
