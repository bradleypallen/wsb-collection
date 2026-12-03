"""The site's icon: the face on the jacket of the first edition of The Job (New York: Grove Press, 1970).

    python -m publish.favicon [ROOT]

Cut from the thumbnail of the collection's signed copy (static/thumbnail/the-job-2.jpg), redrawn in two tones,
and written to static/favicon.ico (16, 32 and 48 pixels) and static/apple-touch-icon.png (180). Run by hand, and
only when the source, the crop or the redrawing changes: the two files are committed. It needs Pillow, which no
requirements file names, because nothing else here does.

The thumbnail is 67 by 100 pixels and the face about 27 across, so a plain enlargement to 180 pixels is soft.
The jacket's portrait is two-tone by design, light on dark, so it is drawn again in two tones: the square is
enlarged, smoothed, and each pixel made the light tone or the dark one by whether it is lighter than THRESHOLD;
and specks smaller than the smoothing are taken out. That stays sharp at every size. The two tones (LIGHT, DARK)
were chosen by eye, close to the jacket's cream and black: the averages of the photograph's own light and dark
parts (#bcb0a2 and #3c362f) were tried and are muddier than the jacket. It is a redrawing of the photograph of
the jacket, not the jacket's artwork: an edge can sit a pixel or two of the thumbnail from where the printed one
does.

Until 2 December 2026 the icon was the face on the jacket of the 1964 Calder edition of The Naked Lunch, cut
from static/thumbnail/the-naked-lunch-2.jpg at (13, 35, 59, 81) and only resized.

What a run did is written to ROOT/build/publish/favicon.json: the source and its SHA-256, the crop, the
threshold, the two tones, the share of the square that is light, and each file written with its sizes, bytes
and SHA-256.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

SOURCE = "static/thumbnail/the-job-2.jpg"
CROP = (27, 37, 61, 71)          # left, top, right, bottom in the source: the face, square, inside the jacket's border
THRESHOLD = 118                  # of 255, on the smoothed square: lighter than this is the face
LIGHT, DARK = "#e6e1d6", "#1d1b1c"
WORKING = 720                    # the size the square is redrawn at before it is brought down
ICO_SIZES = (48, 32, 16)
TOUCH_SIZE = 180


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def two_tone(face):
    """The square redrawn at WORKING pixels in two tones, and the share of it that is light."""
    from PIL import Image, ImageFilter

    big = face.resize((WORKING, WORKING), Image.BICUBIC).filter(ImageFilter.GaussianBlur(WORKING // 80))
    light = big.convert("L").point(lambda v: 255 if v > THRESHOLD else 0)
    light = light.filter(ImageFilter.MedianFilter(WORKING // 40 | 1))                 # no specks
    share = sum(1 for m in light.getdata() if m) / (WORKING * WORKING)
    edge = light.filter(ImageFilter.GaussianBlur(2))                                  # a soft edge, to bring down cleanly
    return Image.composite(Image.new("RGB", big.size, LIGHT), Image.new("RGB", big.size, DARK), edge), share


def run(root="."):
    from PIL import Image

    root = Path(root)
    source = root / SOURCE
    drawn, share = two_tone(Image.open(source).convert("RGB").crop(CROP))
    made = {size: drawn.resize((size, size), Image.LANCZOS) for size in ICO_SIZES + (TOUCH_SIZE,)}
    ico, touch = root / "static/favicon.ico", root / "static/apple-touch-icon.png"
    made[ICO_SIZES[0]].save(ico, sizes=[(s, s) for s in ICO_SIZES], append_images=[made[s] for s in ICO_SIZES[1:]])
    made[TOUCH_SIZE].save(touch, optimize=True)
    report = {"run": date.today().isoformat(), "source": SOURCE, "source_sha256": digest(source),
              "source_size": list(Image.open(source).size), "crop": list(CROP), "threshold": THRESHOLD,
              "working_size": WORKING, "tones": {"light": LIGHT, "dark": DARK},
              "share_light": round(share, 3),
              "written": {str(p.relative_to(root)): {"sizes": sizes, "bytes": p.stat().st_size, "sha256": digest(p)}
                          for p, sizes in ((ico, list(ICO_SIZES)), (touch, [TOUCH_SIZE]))}}
    log = root / "build/publish/favicon.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:2]), indent=1))
