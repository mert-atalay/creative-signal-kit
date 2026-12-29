"""Offline fixtures. Never use a credential or a reachable transport."""

import base64
import io
import json
import os
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src.creative_signal import gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.provider import annotate_unit


def image(fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (8, 6), "navy").save(buffer, format=fmt)
    return buffer.getvalue()


def message(text, reason="STOP"):
    candidate = {"finishReason": reason, "content": {"parts": [{"text": text}]}}
    return json.dumps({"candidates": [candidate]}).encode()


def wire_reply(unit):
    def rows(tags):
        return [dict(name=key, **tag) for key, tag in tags.items()]

    vision = unit["vision"]
    segments = [dict(s, tags=rows(s["tags"])) for s in vision["segments"]]
    found = dict(
        evidence=vision["evidence"], segments=segments, axes=rows(vision["axes"])
    )
    if "inspection" in vision:
        found["inspection"] = vision["inspection"]
    return found


class GeminiTests(TestCase):
    def setUp(self):
        self.tls = self.enterContext(
            patch.object(gemini.http.client, "HTTPSConnection")
        )
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}))
        self.connection = self.tls.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.headers = {"Content-Type": "application/json; charset=UTF-8"}
        self.response.getheader.side_effect = self.headers.get
        self.observer = gemini.GeminiObserver(model="gemini-test.0")
        self.units = read(ROOT / "examples/driftloom.json")["units"]

    def tag(self, media, fmt="static", result=None):
        unit = deepcopy(next(u for u in self.units if u["format"] == fmt))
        for part, raw in zip(unit["parts"], media):
            part.update(sha256=sha256(raw).hexdigest(), width=8, height=6)
        if result is None:
            result = wire_reply(unit)
        self.response.read.return_value = message(json.dumps(result))
        return annotate_unit(
            unit=unit,
            brand=read(ROOT / "config/brand.example.json"),
            taxonomy=read(ROOT / "config/taxonomy.json"),
            media=media,
            observer=self.observer,
            model_ref="model-test",
            prompt_version="test-v1",
            locale="en",
            observed_at="2026-04-03T10:00:00Z",
            processing_authorized=True,
        )

    def write(self):
        return self.observer.write(instructions="Draft a brief", brief="Draft input")

    def test_still_with_auth_header_only(self):
        result = self.tag((image(),))
        self.assertEqual(result["axes"], self.units[0]["vision"]["axes"])
        self.assertEqual(result["source"], "model")
        self.tls.assert_called_once_with(
            "generativelanguage.googleapis.com", timeout=120
        )
        request = self.connection.request.call_args
        self.assertEqual(
            request.args, ("POST", "/v1beta/models/gemini-test.0:generateContent")
        )
        self.assertEqual(request.kwargs["headers"]["x-goog-api-key"], "test-only")
        self.assertNotIn(b"test-only", request.kwargs["body"])
        payload = json.loads(request.kwargs["body"])
        config = payload["generationConfig"]
        self.assertEqual(config["responseMimeType"], "application/json")
        self.assertNotIn("$defs", config["responseJsonSchema"])
        self.assertNotIn("tools", payload)
        parts = payload["contents"][0]["parts"]
        self.assertEqual(parts[0]["inlineData"]["mimeType"], "image/png")
        self.assertEqual(
            set(json.loads(parts[-1]["text"])),
            {"headline", "primary", "cta", "locale", "parts", "format", "completeness"},
        )
        self.connection.close.assert_called_once()

    def test_ordered_carousel(self):
        media = (image("JPEG"), image("WEBP"))
        self.tag(media, "carousel")
        body = json.loads(self.connection.request.call_args.kwargs["body"])
        blobs = [p["inlineData"] for p in body["contents"][0]["parts"][:-1]]
        self.assertEqual([b["mimeType"] for b in blobs], ["image/jpeg", "image/webp"])
        self.assertEqual(tuple(base64.b64decode(b["data"]) for b in blobs), media)

    def test_clip_header_and_timing(self):
        header = b"\x00\x00\x00\x14ftypisom\x00\x00\x00\x00mp42"
        result = self.tag((header + b"fixture",), "video")
        self.assertIn(b"video/mp4", self.connection.request.call_args.kwargs["body"])
        self.assertEqual(result["segments"][0]["start_ms"], 0)

    def test_unsupported_media_or_request_size_stay_local(self):
        invalid = [
            (image(), "video"),
            (b"not-image", "static"),
            (image("GIF"), "static"),
        ]
        for raw, fmt in invalid:
            with self.subTest(fmt=fmt), self.assertRaises(ValueError):
                self.tag((raw,), fmt)
        with patch.object(gemini, "_MAX_REQUEST", 500), self.assertRaises(ValueError):
            self.tag((image(),))
        self.tls.assert_not_called()

    def test_local_tag_omissions_and_invalid_values_preserve_valid_peers(self):
        for problem in ("scope", "duplicate", "missing", "enum", "evidence"):
            result = wire_reply(deepcopy(self.units[0]))
            if problem == "scope":
                result["workspace_id"] = "other"
            if problem == "duplicate":
                result["axes"].append(result["axes"][0])
            if problem == "missing":
                result["axes"].pop()
            if problem == "enum":
                result["axes"][0]["value"] = "other-value"
            if problem == "evidence":
                result["axes"][0]["evidence_ids"] = ["unknown"]
            with self.subTest(problem=problem):
                if problem in ("enum", "missing"):
                    saved = self.tag((image(),), result=result)
                    expected = deepcopy(self.units[0]["vision"]["axes"])
                    name = list(expected)[0 if problem == "enum" else -1]
                    expected[name] = dict(
                        value="unclear", confidence=None, evidence_ids=[]
                    )
                    self.assertEqual(saved["axes"], expected)
                    self.assertEqual(
                        saved["segments"], self.units[0]["vision"]["segments"]
                    )
                else:
                    with self.assertRaises(ValueError):
                        self.tag((image(),), result=result)

    def test_draft_is_text_only(self):
        self.response.read.return_value = message("Draft output")
        self.assertEqual(self.write(), "Draft output")
        body = json.loads(self.connection.request.call_args.kwargs["body"])
        self.assertEqual(
            body["contents"], [{"role": "user", "parts": [{"text": "Draft input"}]}]
        )
        self.assertEqual(
            body["systemInstruction"]["parts"], [{"text": "Draft a brief"}]
        )
        self.assertNotIn("generationConfig", body)

    def test_invalid_credential_model_and_blank_assignment_stay_local(self):
        for model in ("", "../bad", "models/test", "host?key=key", "m\n", "a" * 101):
            with self.subTest(model=model), self.assertRaises(ValueError):
                gemini.GeminiObserver(model)
        with self.assertRaises(ValueError):
            self.observer.write(instructions="x", brief=" ")
        for key in ("", "a\r\nb", "x" * 513):
            with (
                patch.dict(os.environ, {"GEMINI_API_KEY": key}),
                self.assertRaises(ValueError),
            ):
                self.write()
        self.tls.assert_not_called()

    def test_redirect_and_errors_never_retry_or_read_error_body(self):
        for code in (307, 401, 429, 503):
            self.response.status = code
            self.connection.reset_mock()
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, str(code)):
                self.write()
            self.connection.request.assert_called_once()
            self.response.read.assert_not_called()
            self.connection.close.assert_called_once()

    def test_timeout_does_not_echo_provider_or_request_data(self):
        self.connection.request.side_effect = TimeoutError("test-only Draft input")
        with self.assertRaises(ValueError) as error:
            self.write()
        self.assertNotIn("test-only", str(error.exception))
        self.assertNotIn("Draft input", str(error.exception))
        self.connection.request.assert_called_once()
        self.connection.close.assert_called_once()

    def test_bounded_response_length_and_mime(self):
        self.response.read.return_value = message("text")
        for size in ("-1", "invalid", "42", str(gemini._MAX_RESPONSE + 1)):
            self.headers["Content-Length"] = size
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.write()
        self.headers.pop("Content-Length")
        with patch.object(gemini, "_MAX_RESPONSE", 16), self.assertRaises(ValueError):
            self.write()
        self.response.read.assert_called_with(17)
        self.headers["Content-Type"] = "text/html"
        with self.assertRaises(ValueError):
            self.write()

    def test_require_complete_valid_result(self):
        valid = message("sensitive")
        for payload in (
            message("sensitive", "MAX_TOKENS"),
            message("sensitive", "SAFETY"),
            message("  "),
            b'{"candidates":[],' + valid[1:],
            b'{"count": 1e9999,' + valid[1:],
            b'{"count": NaN,' + valid[1:],
            b'{"promptFeedback":{"blockReason":"SAFETY"}}',
            b"not JSON",
        ):
            self.response.read.return_value = payload
            with self.assertRaises(ValueError) as error:
                self.write()
            self.assertNotIn("sensitive", str(error.exception))
