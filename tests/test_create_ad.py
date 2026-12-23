"""Exercise the real editor handoff, with synthetic network fixtures only."""

import base64
import io
import json
import os
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src.creative_signal import gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.create_ad import create_ad
from src.creative_signal.design import apply_design, editor_config, handoff

EXAMPLES = ROOT / "examples"
PHOTO = EXAMPLES / "board/art/frame-4.webp"


def reply(part):
    return json.dumps(
        {"candidates": [{"finishReason": "STOP", "content": {"parts": [part]}}]}
    ).encode()


def background():
    buf = io.BytesIO()
    Image.new("RGB", (120, 90), "olive").save(buf, "PNG")
    return reply(
        {
            "inlineData": {
                "data": base64.b64encode(buf.getvalue()).decode(),
                "mimeType": "image/png",
            }
        }
    )


class CreateAdTests(TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory()))
        self.target = self.temp / "design.json"
        self.brand = read(ROOT / "config/brand.example.json")
        self.brand["claims"]["pull"]["expires"] = "2099-01-01"
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(EXAMPLES / "board/batch.json")
        self.spec = read(EXAMPLES / "creation/local.json")
        self.ai = read(EXAMPLES / "creation/gemini.json")
        self.models = {"copy_model": "fixture-copy", "image_model": "fixture-image"}
        self.tls = self.enterContext(
            patch.object(gemini.http.client, "HTTPSConnection")
        )
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fixture-secret"}))
        self.reply = self.tls.return_value.getresponse.return_value
        self.reply.status = 200
        self.reply.getheader.side_effect = {"Content-Type": "application/json"}.get

    def create(self, spec, **options):
        return create_ad(
            self.brand, self.tax, self.batch, "detail", spec, self.target, **options
        )

    def paid_fixture(self):
        plan = self.create(self.ai, **self.models)
        return self.create(
            self.ai, **self.models, allow_upload=True, confirm=plan["confirmation"]
        )

    def test_local_roundtrip_resets_results_permissions_and_vision(self):
        before = deepcopy(self.batch)
        info = self.create(self.spec, photo=PHOTO, photo_rights=True)
        self.assertFalse(info["approval"])
        self.assertEqual(info["requests_sent"], 0)
        self.tls.assert_not_called()
        payload = handoff(self.target)
        d = payload["drafts"][0]
        self.assertEqual(d["revision"], "detail-v2")
        self.assertIsNone(d["logo"])
        self.assertEqual(d["host"], "northport.example")
        self.assertTrue(d["images"][0].startswith("data:image/jpeg;base64,"))
        Image.new("RGB", (1080, 1350), "green").save(self.temp / "detail-v2-1.png")
        after = apply_design(self.brand, self.tax, self.batch, payload, self.temp)[
            "units"
        ][-1]
        self.assertEqual(self.batch, before)
        self.assertEqual(after["parent_revision_id"], "detail")
        self.assertEqual(after["checks"]["rights"], "unknown")
        self.assertEqual(after["checks"]["claim_review"], "needs_review")
        self.assertEqual(after["status"], "draft")
        self.assertIsNone(after["last_delivery"])
        self.assertIsNone(after["vision"])
        self.assertEqual(set(after["vectors"].values()), {None})
        with self.assertRaisesRegex(ValueError, "fresh output"):
            self.create(self.spec, photo=PHOTO, photo_rights=True)

    def test_a_brand_without_colours_yet_gets_black_and_white(self):
        self.brand["palette"] = []
        self.create(self.spec, photo=PHOTO, photo_rights=True)
        design = read(self.target)
        self.assertEqual(design["palette"], ["#FFFFFF", "#222222", "#222222"])
        shown = {"detail": {}}
        editor = editor_config(self.brand, {"northport"}, self.batch, shown)
        self.assertEqual(editor["palette"], design["palette"])
        self.assertEqual(handoff(self.target), design)

    def test_no_photo_for_type_and_collision_safe(self):
        existing = deepcopy(self.batch["units"][0])
        existing["revision_id"] = "detail-v2"
        self.batch["units"].append(existing)
        self.create(dict(self.spec, layout="type"))
        d = handoff(self.target)["drafts"][0]
        self.assertEqual(d["revision"], "detail-v3")
        self.assertEqual(d["images"], [None])

    def test_local_input_fails_closed(self):
        for spec, opts in [
            (self.spec, {"photo": PHOTO}),
            (dict(self.spec, cta="Invented"), {}),
            (dict(self.spec, host="wrong.example"), {}),
            (
                dict(
                    self.spec,
                    layout="type",
                    copy=dict(self.spec["copy"], headline="Indestructible"),
                ),
                {},
            ),
            (
                dict(
                    self.spec,
                    layout="type",
                    copy=dict(self.spec["copy"], headline="x" * 181),
                ),
                {},
            ),
            (
                dict(
                    self.spec,
                    layout="type",
                    copy=dict(self.spec["copy"], cta="See the part"),
                ),
                {},
            ),
            (self.ai, dict(self.models, photo=PHOTO, photo_rights=True)),
            (self.ai, dict(self.models, image_model="not/a/model")),
            (dict(self.ai, direction="https://example.org"), self.models),
        ]:
            with self.subTest(options=opts), self.assertRaises(ValueError):
                self.create(spec, **opts)
        self.assertFalse(self.target.exists())
        self.tls.assert_not_called()

    def test_restricted_known_asset_never_embedded(self):
        reuse = next(u for u in self.batch["units"] if u["revision_id"] == "pull")
        reuse["checks"]["rights"] = "restricted"
        with self.assertRaisesRegex(ValueError, "Restricted"):
            self.create(self.spec, photo=PHOTO, photo_rights=True)

    def test_confirm_binds_both_requests(self):
        plan = self.create(self.ai, **self.models)
        self.assertEqual(plan["planned_requests"], 2)
        self.assertEqual(plan["requests_sent"], 0)
        self.assertFalse(self.target.exists())
        for kw in [
            {"confirm": plan["confirmation"]},
            {"allow_upload": True},
            {"allow_upload": True, "confirm": "invalid"},
        ]:
            with self.assertRaisesRegex(ValueError, "Preview"):
                self.create(self.ai, **self.models, **kw)
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.create(
                dict(self.ai, background="A different bag."),
                **self.models,
                allow_upload=True,
                confirm=plan["confirmation"],
            )
        self.tls.assert_not_called()
        self.reply.read.side_effect = [
            reply({"text": json.dumps(self.spec["copy"])}),
            background(),
        ]
        result = self.paid_fixture()
        self.assertEqual(result["requests_sent"], 2)
        self.assertEqual(self.tls.call_count, 2)
        for call, request in zip(
            self.tls.return_value.request.call_args_list, plan["requests"], strict=True
        ):
            self.assertEqual(
                call.args[1], f"/v1beta/models/{request['model']}:generateContent"
            )
            self.assertEqual(json.loads(call.kwargs["body"]), request["body"])
        image = plan["requests"][1]["body"]
        self.assertEqual(image["generationConfig"]["responseModalities"], ["IMAGE"])
        self.assertEqual(image["generationConfig"]["imageConfig"]["aspectRatio"], "4:3")
        self.assertNotIn("fixture-secret", json.dumps(plan))
        self.assertNotIn("Driftloom", json.dumps(plan))
        self.assertNotIn("northport.example", json.dumps(plan))
        self.assertNotIn("inlineData", json.dumps(plan))
        self.assertIsNone(handoff(self.target)["drafts"][0]["logo"])

    def test_each_provider_path_independent(self):
        spec = {k: v for k, v in self.ai.items() if k != "background"}
        plan = self.create(spec, copy_model="fixture", photo=PHOTO, photo_rights=True)
        self.assertEqual(plan["planned_requests"], 1)
        self.assertNotIn("base64", json.dumps(plan))
        self.assertNotIn("frame-4", json.dumps(plan))
        spec = dict(self.spec, background="An unmarked bag")
        plan = self.create(spec, image_model="fixture")
        self.assertEqual(plan["planned_requests"], 1)
        self.assertNotIn("Swap the pull.", json.dumps(plan))
        self.reply.read.return_value = background()
        self.create(
            spec, image_model="fixture", allow_upload=True, confirm=plan["confirmation"]
        )
        self.assertEqual(self.tls.call_count, 1)

    def test_expired_or_wrong_market(self):
        for change in [{"expires": "2020-01-01"}, {"locations": ["lakeside"]}]:
            self.brand["claims"]["pull"].update(change)
            with self.assertRaisesRegex(ValueError, "claim"):
                self.create(self.ai, **self.models)
            self.brand["claims"]["pull"]["expires"] = "2099-01-01"
        self.tls.assert_not_called()

    def test_rejected_copy_stops_before_image(self):
        self.reply.read.return_value = reply(
            {"text": json.dumps({"headline": "Indestructible", "primary": "Test"})}
        )
        with self.assertRaisesRegex(ValueError, "disallowed"):
            self.paid_fixture()
        self.assertEqual(self.tls.call_count, 1)
        self.assertFalse(self.target.exists())

    def test_rejected_image_no_retry_or_partial_write(self):
        self.reply.read.side_effect = [
            reply({"text": json.dumps(self.spec["copy"])}),
            reply({"inlineData": {"mimeType": "image/png", "data": "not-a-photo"}}),
        ]
        with self.assertRaisesRegex(ValueError, "background"):
            self.paid_fixture()
        self.assertEqual(self.tls.call_count, 2)
        self.assertFalse(self.target.exists())

    def test_bounded_transport(self):
        with self.assertRaisesRegex(ValueError, "response limit"):
            gemini._post("test", b"{}", max_response=16777217)
        self.tls.assert_not_called()
