"""Made-up videos and cards for tests. They need neither ffmpeg nor ffprobe.

Each video is the example's own one with a box at the end that says what it shows. The
stand-ins read that box. test_in_order.RealTools checks the real tools.
"""

import json
from hashlib import sha256
from io import BytesIO
from random import Random
from unittest.mock import patch

import pottery
from PIL import Image, ImageDraw
from src.creative_signal import film

VIDEO = pottery.EXAMPLE / "my-ads/media/wheel.mp4"


def scene(name, size=(432, 540)):
    """A picture of its own for each name. “black” is an empty one."""
    if name == "black":
        return Image.new("RGB", size, "#000000")
    some = Random(name)
    color = lambda: tuple(some.randrange(256) for _ in range(3))
    image = Image.new("RGB", size, color())
    pen = ImageDraw.Draw(image)
    for _ in range(9):
        x, y = some.randrange(size[0] - 60), some.randrange(size[1] - 60)
        wide, high = some.randrange(60, 260), some.randrange(60, 260)
        pen.rectangle((x, y, x + wide, y + high), fill=color())
    return image


def card(folder, name, **options):
    path = folder / f"{name}.png"
    scene(name, **options).save(path)
    return path


def video(folder, name, *scenes, ms=6000, sound=True):
    """A video with these scenes, each as when it starts and what it shows."""
    said = json.dumps(dict(ms=ms, sound=sound, scenes=scenes, name=name)).encode()
    box = (len(said) + 8).to_bytes(4, "big") + b"free" + said
    path = folder / f"{name}.mp4"
    path.write_bytes(VIDEO.read_bytes() + box)
    return path


def _said(path):
    """What the box at the end says, or None for the example's own video."""
    tail = path.read_bytes()[VIDEO.stat().st_size + 8 :]  # Empty for SAVED_AGAIN.
    return json.loads(tail) if tail else None


def probe(path):
    if said := _said(path):
        digest = sha256(path.read_bytes()).hexdigest()
        return pottery.FILM | dict(sha256=digest, duration_ms=said["ms"])
    return pottery.film(path)


def grab(path, ms):
    said = _said(path) or dict(ms=12000, scenes=[[0, "wheel"]])
    if ms >= said["ms"]:
        return b""
    shown = [name for start, name in said["scenes"] if start <= ms][-1]
    out = BytesIO()
    scene(shown).save(out, "PNG")
    return out.getvalue()


def stand_in(case, *, ffmpeg=True):
    """The kit reads these videos in this test, with or without ffmpeg."""
    for patched in (
        patch("src.creative_signal.ad_store.mp4", probe),
        patch.object(film, "grab", grab),
        patch.object(film, "can_grab", lambda: ffmpeg),
        patch.object(film, "has_sound", lambda path: (_said(path) or {}).get("sound")),
    ):
        patched.start()
        case.addCleanup(patched.stop)
