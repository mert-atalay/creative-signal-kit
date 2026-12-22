"""Offline presentation and import tests with generated pixels and fake responses."""

import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image
import unittest

try:
    from pptx import Presentation
except ImportError as exc:
    raise unittest.SkipTest("Optional slides require requirements-design.txt") from exc
from pptx.enum.shapes import MSO_SHAPE_TYPE

from tools import canva_import as canva

TOKEN = "mock-only-credential"
FLAGS = ["--allow-upload", "--confirm-rights"]
PENDING = {"id": "job-example", "status": "in_progress"}
EDITOR = "https://www.canva.com/api/design/demo/edit"
DESIGN = {"id": "example", "urls": {"edit_url": EDITOR, "view_url": TOKEN}}
SUCCESS = dict(PENDING, status="success", result={"designs": [DESIGN]})


def image(fmt):
    buffer = io.BytesIO()
    Image.new("RGB", (24, 12), "green").save(buffer, fmt)
    return (
        f"data:image/{fmt.lower()};base64,"
        + base64.b64encode(buffer.getvalue()).decode()
    )


def reply(job, status=200):
    response = Mock(status=status)
    response.read.return_value = (
        job if isinstance(job, bytes) else json.dumps({"job": job}).encode()
    )
    return response


class CanvaTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.source = folder / "draft.json"
        self.deck = folder / "ads.pptx"
        self.receipt = folder / "receipt.json"
        self.argv = [str(self.source), "--output", str(self.deck)]
        self.enterContext(patch.dict(os.environ, {"CANVA_ACCESS_TOKEN": TOKEN}))
        self.https = self.enterContext(
            patch.object(canva.http.client, "HTTPSConnection")
        )
        self.sleep = self.enterContext(patch.object(canva.time, "sleep"))
        self.conn = self.https.return_value
        draft = dict(
            source="control",
            revision="control-v2",
            headline="Your new bag",
            primary="One.\nTwo.",
            cta="See the bag",
            location="northport",
            placement="portrait",
            host="northport.example",
            width=1080,
            height=1350,
            layout="split",
            images=[image("JPEG"), None],
            logo=None,
        )
        self.packet = dict(
            schema="creative-signal/design-v1",
            brand="Driftloom",
            palette=["#173A39", "#FAF7EF", "#C1F175"],
            drafts=[
                draft,
                dict(
                    draft,
                    revision="overlay",
                    layout="overlay",
                    images=[image("JPEG")],
                    logo=image("PNG"),
                ),
                dict(draft, revision="type", layout="type", images=[None]),
            ],
        )
        self.source.write_text(json.dumps(self.packet))

    def run_cli(self, *responses, flags=FLAGS, status=2):
        self.https.reset_mock()
        self.conn.getresponse.side_effect = responses
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            self.assertEqual(canva.main(self.argv + flags), status)
        for private in (TOKEN, EDITOR, "job-example", str(self.source)):
            self.assertNotIn(private, log.getvalue())
        return log.getvalue()

    def test_offline_order_notes_native_layers_and_reuse(self):
        self.run_cli(flags=[], status=0)
        self.https.assert_not_called()
        deck = Presentation(self.deck)
        self.assertEqual(len(deck.slides), 4)
        self.assertEqual(deck.slide_width * 5, deck.slide_height * 4)
        first, blank, overlay, typography = [
            {s.name: s for s in slide.shapes} for slide in deck.slides
        ]
        self.assertEqual(first["Photo"].shape_type, MSO_SHAPE_TYPE.PICTURE)
        self.assertGreater(first["Photo"].crop_left, 0)
        self.assertEqual(first["Headline"].text, "Your new bag")
        self.assertEqual(first["CTA"].text, "See the bag")
        self.assertEqual(first["Brand"].text, "Driftloom")
        self.assertIn("Photo placeholder", blank)
        self.assertIn(
            "control-v2 · 2/2\n\nOne.\nTwo.",
            deck.slides[1].notes_slide.notes_text_frame.text,
        )
        self.assertEqual(overlay["Logo"].shape_type, MSO_SHAPE_TYPE.PICTURE)
        self.assertIn("Tint", overlay)
        self.assertNotIn("Photo", typography)
        with ZipFile(self.deck) as archive:
            for name in archive.namelist():
                if name.endswith(".rels"):
                    self.assertNotIn(b'TargetMode="External"', archive.read(name))
        previous = self.deck.read_bytes()
        self.run_cli()
        self.https.assert_not_called()
        self.assertEqual(previous, self.deck.read_bytes())

    def test_requirements_before_network(self):
        for flags in (FLAGS[:1], FLAGS[1:], ["--receipt", str(self.receipt)]):
            self.run_cli(flags=flags)
            self.https.assert_not_called()
        for token in ("", "demo\r\nextra"):
            with patch.dict(os.environ, {"CANVA_ACCESS_TOKEN": token}):
                self.run_cli()
                self.https.assert_not_called()
        self.receipt.write_text("keep")
        self.run_cli(flags=[*FLAGS, "--receipt", str(self.receipt)])
        self.https.assert_not_called()
        self.assertEqual(self.receipt.read_text(), "keep")
        self.assertFalse(self.deck.exists())

    def test_mixed_sizes_remote_or_invalid_image_missing_file(self):
        draft = self.packet["drafts"][0]
        for change in (
            dict(width=320),
            dict(images=["https://example.com/image"]),
            dict(images=["data:image/jpeg;base64,YQ=="]),
        ):
            self.source.write_text(
                json.dumps(
                    {
                        **self.packet,
                        "drafts": [draft | change, *self.packet["drafts"][1:]],
                    }
                )
            )
            self.run_cli()
            self.https.assert_not_called()
            self.assertFalse(self.deck.exists())
        self.source.unlink()
        self.run_cli()
        self.https.assert_not_called()

    def test_one_post_then_bounded_get_and_private_receipt(self):
        self.run_cli(
            reply(PENDING),
            reply(SUCCESS),
            flags=[*FLAGS, "--receipt", str(self.receipt)],
            status=0,
        )
        self.assertEqual(json.loads(self.receipt.read_text()), {"edit_urls": [EDITOR]})
        self.assertEqual(self.conn.close.call_count, 2)
        for call in self.https.call_args_list:
            self.assertEqual(call.args, ("api.canva.com",))
        post, poll = self.conn.request.call_args_list
        self.assertEqual(post.args, ("POST", "/rest/v1/imports"))
        self.assertEqual(post.kwargs["body"], self.deck.read_bytes())
        headers = post.kwargs["headers"]
        self.assertEqual(headers["Authorization"], "Bearer " + TOKEN)
        self.assertEqual(headers["Content-Type"], "application/octet-stream")
        self.assertEqual(
            json.loads(headers["Import-Metadata"])["mime_type"], canva.PPTX
        )
        self.assertEqual(poll.args, ("GET", "/rest/v1/imports/job-example"))
        self.assertIsNone(poll.kwargs["body"])

    def test_no_retries_redirects_or_provider_text(self):
        for response in (
            reply({}, 302),
            reply({}, 429),
            reply(dict(PENDING, id="../elsewhere")),
            reply({"status": "failed", "error": TOKEN}),
            reply(TOKEN.encode()),
            reply(b"x" * (canva.MAX_RESPONSE + 1)),
            reply(dict(SUCCESS, result={"designs": []})),
            OSError(TOKEN),
        ):
            self.run_cli(response)
            self.assertEqual(self.conn.request.call_count, 1)
            self.deck.unlink()
        self.run_cli(reply(PENDING), reply(dict(SUCCESS, id="different")))
        self.assertEqual(self.conn.request.call_count, 2)

    def test_pending_import_stops(self):
        self.run_cli(*[reply(PENDING)] * (canva.MAX_POLLS + 1))
        methods = [call.args[0] for call in self.conn.request.call_args_list]
        self.assertEqual(methods, ["POST"] + ["GET"] * canva.MAX_POLLS)
        self.assertTrue(self.deck.exists())

    def test_untrusted_receipt_url_rejected(self):
        for link in (
            "https://www.canva.com.evil.example/design/test",
            EDITOR + "?q=" + TOKEN,
        ):
            job = dict(
                SUCCESS, result={"designs": [dict(DESIGN, urls={"edit_url": link})]}
            )
            self.run_cli(reply(job), flags=[*FLAGS, "--receipt", str(self.receipt)])
            self.assertFalse(self.receipt.exists())
            self.deck.unlink()
