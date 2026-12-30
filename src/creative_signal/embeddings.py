"""Opt-in Gemini Developer API embeddings for one validated creative revision."""

import base64
import io
import json
import math
import os
from hashlib import sha256
from http.client import HTTPException, HTTPSConnection

from PIL import Image, ImageOps

from .review import check
from .review_models import EMBED as MODEL

DIMENSIONS = 3072
MAX_MEDIA_BYTES = 10 * 1024 * 1024
_MAX_RESPONSE = 256 * 1024


class _TooLarge(ValueError):
    """An encoded image does not fit the local media limit."""


class _BoundedImage(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > MAX_MEDIA_BYTES:
            raise _TooLarge("Encoded image too large")
        return super().write(data)


def _pixels(raw, part):
    """Return a metadata-free MIME/bytes pair after orientation and validation."""
    try:
        with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as image:
            check(
                not getattr(image, "is_animated", False)
                and image.width * image.height <= 40_000_000,
                "Expected one bounded still image",
            )
            displayed = ImageOps.exif_transpose(image)
            check(displayed.size == (part["width"], part["height"]), "Size mismatch")
            alpha = displayed.has_transparency_data
            pixels = displayed.convert("RGBA" if alpha else "RGB")
            pixels.info.clear()
            if alpha:
                # Clear invisible RGB payloads without flattening transparent artwork.
                hidden = pixels.getchannel("A").point([255] + [0] * 255)
                pixels.paste((0, 0, 0, 0), mask=hidden)
            if alpha or image.format == "PNG":
                buf = _BoundedImage()
                pixels.save(buf, "PNG")
                return "image/png", buf.getvalue()
            # Re-encode opaque photographic inputs, retaining dimensions. A PNG
            # expansion can exceed the upload limit even for a modest JPEG.
            for quality in (92, 82, 72):
                try:
                    buf = _BoundedImage()
                    pixels.save(buf, "JPEG", quality=quality)
                    return "image/jpeg", buf.getvalue()
                except _TooLarge:
                    if quality == 72:
                        raise
    except (Image.DecompressionBombError, OSError, SyntaxError, ValueError, TypeError):
        raise ValueError(
            "Invalid, oversized or mismatched PNG, JPEG or WebP still"
        ) from None


def _images(unit, media):
    parts = unit["parts"]
    count = len(parts)
    check(
        (unit["format"] == "static" and count == 1)
        or (unit["format"] == "carousel" and 2 <= count <= 6),
        "Expected one still or a carousel of two to six stills",
    )
    check(
        len(media) == count
        and all(type(raw) is bytes and raw for raw in media)
        and sum(map(len, media)) <= MAX_MEDIA_BYTES,
        "Missing or oversized media",
    )
    for i, (part, raw) in enumerate(zip(parts, media, strict=True), 1):
        check(
            part["part"] == i
            and part["media"] == "image"
            and part["duration_ms"] is None
            and part["sha256"] == sha256(raw).hexdigest(),
            "Expected authorized stills in revision order",
        )

    total = 0
    images = []
    for part, raw in zip(parts, media, strict=True):
        mime, encoded = _pixels(raw, part)
        total += len(encoded)
        check(total <= MAX_MEDIA_BYTES, "Encoded media exceeds upload limit")
        data = base64.b64encode(encoded).decode("ascii")
        images.append({"inlineData": {"mimeType": mime, "data": data}})
    return images


def _request(parts, key):
    # A direct connection has no redirect handler, environment proxy or retries.
    body = json.dumps({"model": f"models/{MODEL}", "content": {"parts": parts}}).encode(
        "utf-8"
    )
    try:
        conn = HTTPSConnection("generativelanguage.googleapis.com", timeout=30)
        try:
            conn.request(
                "POST",
                f"/v1beta/models/{MODEL}:embedContent",
                body=body,
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
            )
            response = conn.getresponse()
            check(response.status == 200, "Gemini rejected the request")
            data = response.read(_MAX_RESPONSE + 1)
        finally:
            conn.close()
    except (OSError, HTTPException, ValueError):
        raise ValueError("Gemini request failed. No automatic retry.") from None

    try:
        check(len(data) <= _MAX_RESPONSE, "Response too large")
        values = json.loads(data)["embedding"]["values"]
        check(
            isinstance(values, list)
            and len(values) == DIMENSIONS
            and all(type(x) in (int, float) and math.isfinite(x) for x in values),
            "Invalid vector",
        )
        norm = math.hypot(*values)
        check(math.isfinite(norm) and norm > 0, "Invalid norm")
        return [x / norm for x in values]
    except (KeyError, ValueError, TypeError, OverflowError, RecursionError):
        raise ValueError("Invalid Gemini embedding response") from None


def embed_unit(*, unit, media: tuple[bytes, ...], processing_authorized=False) -> dict:
    """Upload only a caller-authorized, validated unit. Return its vectors field."""
    check(processing_authorized is True, "Google processing not authorized")
    check(unit["checks"]["rights"] == "documented", "Resolve rights first")
    check(unit["completeness"] == "full", "A complete revision is required")
    key = os.environ.get("GEMINI_API_KEY", "")
    check(key.isascii() and key.isprintable() and key.strip(), "Set GEMINI_API_KEY")

    fields = [unit["copy"][name] for name in ("primary", "headline", "cta")]
    check(all(isinstance(s, str) and s.strip() for s in fields), "Incomplete copy")
    text = "\n".join(fields)
    check(len(text.encode("utf-8")) <= 4096, "Copy exceeds the local byte limit")
    images = _images(unit, media)
    views = {
        "visual": images,
        "message": [{"text": "task: sentence similarity | query: " + text}],
        "joint": [{"text": text}, *images],
    }
    return {
        view: {
            "space": f"{MODEL}-{DIMENSIONS}-l2-{view}-v{1 if view == 'message' else 2}",
            "values": _request(parts, key),
        }
        for view, parts in views.items()
    }
