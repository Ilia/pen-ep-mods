"""#113 camera test: how strong the vignette is in each JPEG of a flat, evenly lit wall.

    cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pillow \
        python -I "../research_notes/E-P1 art vignette/vig_measure.py" FILE.JPG ...

Per file: corner / centre luma (mean of the four 5 % corner patches over the 5 % centre patch) and the largest |R-G|, |G-B|
of the centre patch means (0 = black and white). Compare a file with a vignette look against the same slot without one:
Q = ratio with / ratio without (the lens falloff cancels). The stock Pin Hole table gives about 0.05-0.1 on the photo.
"""
import sys

from PIL import Image, ImageStat


def measure(img: Image.Image) -> tuple[float, int]:
    """(corner / centre luma, colour spread of the centre)."""
    w, h = img.size
    pw, ph = max(1, w // 20), max(1, h // 20)
    box = lambda x, y: (x, y, x + pw, y + ph)
    luma = img.convert("L")
    mean = lambda b: ImageStat.Stat(luma.crop(b)).mean[0]
    corners = [mean(box(x, y)) for x in (0, w - pw) for y in (0, h - ph)]
    centre = box((w - pw) // 2, (h - ph) // 2)
    r, g, b = ImageStat.Stat(img.convert("RGB").crop(centre)).mean
    return sum(corners) / 4 / max(mean(centre), 1e-9), round(max(abs(r - g), abs(g - b)))


if __name__ == "__main__":
    for path in sys.argv[1:]:
        ratio, spread = measure(Image.open(path))
        print(f"{path}: corner / centre {ratio:.3f}, colour spread {spread}")
