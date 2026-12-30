import json
import shutil

from PIL import Image

from patternagent.evidence import checksum
from phase3.live import ROOT

if __name__ == "__main__":
    mapping = {}
    for name, index in [("k7", 0), ("m2", 4), ("f8", 7)]:
        path = ROOT / "truth" / str(index)
        dst = ROOT / "targets" / (name + ".png")
        assert not dst.exists()
        shutil.copyfile(path / "blind.png", dst)
        with Image.open(dst) as im:
            assert not im.info
        mapping[name] = dict(
            index=index,
            sha=checksum(dst),
            config=json.loads((path / "result.json").read_text())["config"],
        )
    (ROOT / "truth" / "key.json").write_text(json.dumps(mapping, indent=2))
