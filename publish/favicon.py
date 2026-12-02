"""The site's icon: the face on the jacket of the 1964 Calder edition of The Naked Lunch.

    python -m publish.favicon [ROOT]

Cut from the thumbnail of the collection's copy (static/thumbnail/the-naked-lunch-2.jpg) and written to
static/favicon.ico (16, 32 and 48 pixels) and static/apple-touch-icon.png (180). Run by hand, and only when
the source or the crop changes: the two files are committed. It needs Pillow, which no requirements file
names, because nothing else here does.

The thumbnail is 67 by 100 pixels and the face about 46 across, so the three small sizes are close to the
source and the large one is an enlargement, and soft. A larger photograph of the jacket would mend that: put
its path and the square to cut in SOURCE and CROP.

What a run did is written to ROOT/build/publish/favicon.json: the source and its SHA-256, the crop, and each
file written with its sizes, bytes and SHA-256.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

SOURCE = "static/thumbnail/the-naked-lunch-2.jpg"
CROP = (13, 35, 59, 81)          # left, top, right, bottom in the source: the face, square
ICO_SIZES = (48, 32, 16)
TOUCH_SIZE = 180


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(root="."):
    from PIL import Image

    root = Path(root)
    source = root / SOURCE
    face = Image.open(source).convert("RGB").crop(CROP)
    made = {size: face.resize((size, size), Image.LANCZOS) for size in ICO_SIZES + (TOUCH_SIZE,)}
    ico, touch = root / "static/favicon.ico", root / "static/apple-touch-icon.png"
    made[ICO_SIZES[0]].save(ico, sizes=[(s, s) for s in ICO_SIZES], append_images=[made[s] for s in ICO_SIZES[1:]])
    made[TOUCH_SIZE].save(touch, optimize=True)
    report = {"run": date.today().isoformat(), "source": SOURCE, "source_sha256": digest(source),
              "source_size": list(Image.open(source).size), "crop": list(CROP),
              "written": {str(p.relative_to(root)): {"sizes": sizes, "bytes": p.stat().st_size, "sha256": digest(p)}
                          for p, sizes in ((ico, list(ICO_SIZES)), (touch, [TOUCH_SIZE]))}}
    log = root / "build/publish/favicon.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:2]), indent=1))
