"""Exercise the complete request path without a credential or network access."""

import base64
import io
import json
import os
import random
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from PIL import Image, PngImagePlugin

from src.creative_signal.contracts import ROOT, read, schemas
from src.creative_signal.embeddings import MAX_MEDIA_BYTES, _pixels, embed_unit
from src.creative_signal.review import cosine, validate


def still(color, fmt="PNG"):
    buffer = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "excluded")
    Image.new("RGB", (8, 6), color).save(buffer, fmt, pnginfo=info)
    return buffer.getvalue()


def response(values):
    return json.dumps({"embedding": {"values": values}}).encode()


class EmbeddingTests(TestCase):
    def setUp(self):
        transport = patch("src.creative_signal.embeddings.HTTPSConnection")
        self.connect = transport.start()
        self.addCleanup(transport.stop)
        env = patch.dict(os.environ, GEMINI_API_KEY="mock-only")
        env.start()
        self.addCleanup(env.stop)
        self.conn = self.connect.return_value
        self.reply = self.conn.getresponse.return_value
        self.reply.status = 200
        self.reply.read.return_value = response([3, 4] + [0] * 3070)
        self.batch = read(ROOT / "examples/driftloom.json")
        self.unit = self.batch["units"][0]
        self.bind(still("red"))

    def bind(self, *media):
        self.media = media
        self.unit["format"] = "static" if len(media) == 1 else "carousel"
        self.unit["parts"] = [
            dict(
                self.unit["parts"][0],
                width=8,
                height=6,
                part=i,
                sha256=sha256(raw).hexdigest(),
            )
            for i, raw in enumerate(media, 1)
        ]

    def run_embed(self, allowed=True):
        return embed_unit(
            unit=self.unit, media=self.media, processing_authorized=allowed
        )

    def test_still_requests_and_compatibility(self):
        vectors = self.run_embed()
        self.assertEqual(set(vectors), {"visual", "message", "joint"})
        self.assertEqual(len({v["space"] for v in vectors.values()}), 3)
        for vector in vectors.values():
            self.assertEqual(vector["values"], [0.6, 0.8] + [0.0] * 3070)
            self.assertAlmostEqual(cosine(vector, vector), 1)
        self.assertIsNone(cosine(vectors["visual"], vectors["joint"]))
        self.unit["vectors"] = vectors
        brand = read(ROOT / "config/brand.example.json")
        tax = read(ROOT / "config/taxonomy.json")
        validate(self.batch, schemas(brand, tax)["batch"])
        self.assertEqual(self.connect.call_count, 3)
        self.assertEqual(self.conn.close.call_count, 3)
        self.connect.assert_called_with("generativelanguage.googleapis.com", timeout=30)
        requests = []
        for call in self.conn.request.call_args_list:
            self.assertEqual(
                call.args, ("POST", "/v1beta/models/gemini-embedding-2:embedContent")
            )
            self.assertEqual(call.kwargs["headers"]["x-goog-api-key"], "mock-only")
            body = json.loads(call.kwargs["body"])
            self.assertEqual(set(body), {"model", "content"})
            self.assertEqual(body["model"], "models/gemini-embedding-2")
            self.assertEqual(set(body["content"]), {"parts"})
            requests.append(body["content"]["parts"])
        visual, message, joint = requests
        (image,) = visual
        self.assertEqual(set(image), {"inlineData"})
        self.assertEqual(image["inlineData"]["mimeType"], "image/png")
        png = base64.b64decode(image["inlineData"]["data"])
        self.assertNotIn(b"excluded", png)
        copy = "\n".join(self.unit["copy"][k] for k in ("primary", "headline", "cta"))
        self.assertEqual(
            message, [{"text": "task: sentence similarity | query: " + copy}]
        )
        self.assertEqual(joint, [{"text": copy}, image])

    def test_carousel_order_and_jpeg(self):
        self.bind(still("red"), still("blue", "JPEG"))
        self.run_embed()
        for i, offset in [(0, 0), (2, 1)]:
            body = json.loads(self.conn.request.call_args_list[i].kwargs["body"])
            colors = []
            for part in body["content"]["parts"][offset:]:
                png = base64.b64decode(part["inlineData"]["data"])
                with Image.open(io.BytesIO(png)) as image:
                    colors.append(image.getpixel((0, 0)))
            self.assertGreater(colors[0][0], 250)
            self.assertGreater(colors[1][2], 250)

    def test_large_jpeg_keeps_display_orientation_and_drops_metadata(self):
        w, h = 2200, 2190
        image = Image.frombytes("RGB", (w, h), random.Random(314).randbytes(3 * w * h))
        source = io.BytesIO()
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "private-comment"
        image.save(source, "JPEG", quality=85, exif=exif, icc_profile=b"omit-profile")
        self.assertLess(source.tell(), MAX_MEDIA_BYTES)
        mime, clean = _pixels(source.getvalue(), {"width": h, "height": w})
        self.assertEqual(mime, "image/jpeg")
        self.assertLessEqual(len(clean), MAX_MEDIA_BYTES)
        self.assertNotIn(b"private-comment", clean)
        self.assertNotIn(b"omit-profile", clean)
        with Image.open(io.BytesIO(clean)) as decoded:
            self.assertEqual(decoded.size, (h, w))
            self.assertFalse(decoded.getexif())
            self.assertEqual(decoded.mode, "RGB")
        with self.assertRaisesRegex(ValueError, "mismatched"):
            _pixels(source.getvalue(), {"width": w, "height": h})
        self.connect.assert_not_called()

    def test_webp_opaque_and_alpha_mime_match_actual_embedding_payload(self):
        img = Image.new("RGBA", (8, 6), (10, 20, 30, 128))
        img.putpixel((0, 0), (244, 233, 222, 0))
        raw = io.BytesIO()
        img.save(raw, "WEBP", lossless=True, exact=True, xmp=b"private-comment")
        self.bind(still("red", "WEBP"), raw.getvalue())
        vectors = self.run_embed()
        expected = {"visual": "v2", "message": "v1", "joint": "v2"}
        for view, v in vectors.items():
            self.assertEqual(
                v["space"], f"gemini-embedding-2-3072-l2-{view}-{expected[view]}"
            )
        old = dict(vectors["visual"], space="gemini-embedding-2-3072-l2-visual-v1")
        self.assertIsNone(cosine(old, vectors["visual"]))
        for i in [0, 2]:
            body = json.loads(self.conn.request.call_args_list[i].kwargs["body"])
            opaque, alpha = [
                p["inlineData"] for p in body["content"]["parts"] if "inlineData" in p
            ]
            self.assertEqual(opaque["mimeType"], "image/jpeg")
            self.assertEqual(alpha["mimeType"], "image/png")
            data = base64.b64decode(alpha["data"])
            self.assertNotIn(b"private-comment", data)
            with Image.open(io.BytesIO(data)) as out:
                self.assertEqual(out.getpixel((0, 0)), (0, 0, 0, 0))
                self.assertEqual(out.getpixel((1, 1)), (10, 20, 30, 128))

    def test_animation_and_converted_aggregate_overflow_stay_local(self):
        film = io.BytesIO()
        Image.new("RGB", (8, 6), "red").save(
            film,
            "WEBP",
            save_all=True,
            append_images=[Image.new("RGB", (8, 6), "green")],
            duration=500,
        )
        self.bind(film.getvalue())
        with self.assertRaisesRegex(ValueError, "WebP"):
            self.run_embed()
        tiny = still("blue", "WEBP")
        self.bind(tiny, tiny)
        with (
            patch("src.creative_signal.embeddings.MAX_MEDIA_BYTES", 900),
            self.assertRaisesRegex(ValueError, "Encoded media exceeds"),
        ):
            self.run_embed()
        self.connect.assert_not_called()

    def test_local_gates(self):
        with self.assertRaises(ValueError):
            embed_unit(unit=self.unit, media=self.media)
        with self.assertRaises(ValueError):
            self.run_embed(1)
        for rights, coverage in [
            ("unknown", "full"),
            ("restricted", "full"),
            ("documented", "partial"),
            ("documented", "dynamic_pool"),
        ]:
            self.unit["checks"]["rights"] = rights
            self.unit["completeness"] = coverage
            with self.assertRaises(ValueError):
                self.run_embed()
        self.unit["completeness"] = "full"
        del os.environ["GEMINI_API_KEY"]
        with self.assertRaises(ValueError):
            self.run_embed()
        self.connect.assert_not_called()

    def test_no_early_upload(self):
        self.bind(still("red"), still("blue"))
        self.media = self.media[::-1]
        with self.assertRaises(ValueError):
            self.run_embed()
        for invalid in [
            (still("red"), b"invalid"),
            (still("red"),) * 7,
            (still("blue", "GIF"),),
            (b"x" * (10 * 1024 * 1024 + 1),),
        ]:
            self.bind(*invalid)
            with self.assertRaises(ValueError):
                self.run_embed()
        self.bind(still("red"))
        self.unit["format"] = "video"
        with self.assertRaises(ValueError):
            self.run_embed()
        self.connect.assert_not_called()

    def test_no_redirect_retry_or_error_body(self):
        self.reply.status = 307
        with self.assertRaises(ValueError):
            self.run_embed()
        self.conn.request.assert_called_once()
        self.reply.read.assert_not_called()
        self.conn.request.side_effect = TimeoutError("mock-only")
        with self.assertRaisesRegex(ValueError, "^Gemini request failed") as caught:
            self.run_embed()
        self.assertNotIn("mock-only", str(caught.exception))
        self.assertEqual(self.conn.request.call_count, 2)
        self.assertEqual(self.conn.close.call_count, 2)

    def test_malformed_vectors(self):
        malformed = [b"mock-only", b"{}", response([1]), response([0] * 3072)]
        for bad in (True, "0", None, float("nan"), float("inf"), 10**500):
            malformed.append(response([bad] + [1] * 3071))
        for body in malformed:
            self.reply.read.return_value = body
            with self.assertRaisesRegex(
                ValueError, "^Invalid Gemini embedding response$"
            ):
                self.run_embed()
        self.assertEqual(self.conn.request.call_count, len(malformed))

    def test_late_failure_returns_no_partial_result(self):
        self.reply.read.side_effect = [self.reply.read.return_value, b"{}"]
        with self.assertRaises(ValueError):
            self.run_embed()
        self.assertEqual(self.conn.request.call_count, 2)

    def test_cli_only_modifies_selected_revision_in_new_output(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import kit

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            image = folder / "ad.png"
            image.write_bytes(self.media[0])
            source, output = folder / "batch.json", folder / "out.json"
            brief = read(ROOT / "examples/brief.json")
            brief["checks"]["rights"] = "documented"
            brand = read(ROOT / "config/brand.example.json")
            tax = read(ROOT / "config/taxonomy.json")
            batch = kit.prepare(brand, tax, brief, [image])
            batch = kit.prepare(
                brand, tax, dict(brief, revision_id="other"), [image], batch
            )
            source.write_text(json.dumps(batch))
            arguments = [
                "embed",
                str(source),
                "--revision",
                brief["revision_id"],
                "--media",
                str(image),
                "--output",
                str(output),
            ]
            with self.assertRaises(ValueError):
                kit.execute(kit.parser().parse_args(arguments))
            self.connect.assert_not_called()
            kit.execute(kit.parser().parse_args(arguments + ["--allow-upload"]))
            self.assertEqual(read(source), batch)
            saved = read(output)
            self.assertEqual(saved["units"][1], batch["units"][1])
            self.assertTrue(all(saved["units"][0]["vectors"].values()))
