"""Offline quota rejections, durable receipts and isolation across grants."""

import json
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from integrations.hosted import example, google, prepare
from src.creative_signal import studio_cloud as cloud
from src.creative_signal.contracts import ROOT
from src.creative_signal.operations import Ledger, digest


class Quota(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(
            patch.object(cloud, "now", return_value="2026-12-29T00:00:00+00:00")
        )
        self.enterContext(
            patch.object(cloud, "access", side_effect=AssertionError("network"))
        )
        self.site = example.site(self.base)
        self.api = self.site.api
        self.worker = self.site.worker
        self.clock = self.enterContext(
            patch(
                "src.creative_signal.operations.time.time", return_value=1_800_000_000
            )
        )
        self.transport = self.enterContext(
            patch.object(cloud.http.client, "HTTPSConnection")
        )
        self.response = self.transport.return_value.getresponse.return_value
        self.response.status = 429
        self.response.getheader.return_value = "15"
        self.response.read.return_value = (
            b'{"error":{"code":429,"status":"RESOURCE_EXHAUSTED"}}'
        )

    def submit(self, key, identical=False):
        files = prepare.pair(
            ROOT / "examples/pair",
            "warm.png",
            "dry.png",
            key,
            self.site.binding,
            evidence_first=True,
        )
        if identical:
            grant = json.loads(files["grants/" + key + ".json"])
            files["pairs/" + key + "/right.png"] = files["pairs/" + key + "/left.png"]
            csv_key = "pairs/" + key + "/copy.csv"
            header, left, _ = files[csv_key].decode().splitlines()
            files[csv_key] = (
                header
                + "\n"
                + left
                + "\n"
                + left.replace("left.png", "right.png")
                + "\n"
            ).encode()
            for name in ("right.png", "copy.csv"):
                grant["files"][name] = digest(files["pairs/" + key + "/" + name])
            files["grants/" + key + ".json"] = json.dumps(grant).encode()
        for name, value in files.items():
            self.site.store.write(name, value)
        pin = self.api.preview(key)["confirm"]
        return self.api.submit(key, pin, True)["run"], pin

    def test_explicit_resume_same_run_reuses_verified_reads(self):
        run, old = self.submit("a")
        self.submit("b")
        post = self.site.fake_post

        def quota(*args):
            response = post(*args)
            if len(self.site.posts) == 5:
                raise cloud.RateLimited(15)
            return response

        self.site.fake_post = quota
        self.assertEqual(self.worker.process("a")["state"], "failed")
        before = self.api.status("a")
        self.assertEqual(before["rate_limit"]["step"], "label-right")
        self.assertEqual(before["rate_limit"]["retry_after"], 15)
        self.assertEqual(len(before["steps"]), 4)
        self.assertFalse(before["manual_resume"])
        self.assertEqual(self.worker.process("a")["state"], "failed")
        self.assertEqual(len(self.site.posts), 5)
        token = before["rate_limit"]["confirm"]
        with self.assertRaises(ValueError):
            self.api.resume("a", token, True)
        self.assertEqual(self.worker.process("b")["state"], "completed")
        self.clock.return_value += 15
        for bad, consent in ((old, True), (token, False)):
            with self.assertRaises(ValueError):
                self.api.resume("a", bad, consent)
        self.assertEqual(self.api.resume("a", token, True)["run"], run)
        with self.assertRaises(ValueError):
            self.api.resume("a", token, True)
        self.assertEqual(self.worker.process("a")["state"], "completed")
        self.assertEqual(len(self.site.posts), 25)
        self.assertEqual(self.site.posts[4], self.site.posts[17])
        self.assertEqual(self.site.posts[:4], self.site.posts[5:9])
        self.assertEqual(len(self.api.status("a")["steps"]), 12)
        self.assertNotIn("rate_limit", self.api.status("a"))

    def test_local_rejection_binds_receipt_and_cooldown(self):
        job = dict(intent="test", advanced=True, limits=dict(first=40, last=60))
        log = Ledger(self.base / "fiction", {"cap": 100})
        run = log.enqueue(job, digest(job))
        lease = log.claim(run)
        no = lambda: None
        log.effect(run, lease, "first", {}, lambda: 42, before=no)
        with self.assertRaises(cloud.RateLimited):
            log.effect(
                run,
                lease,
                "last",
                {},
                Mock(side_effect=cloud.RateLimited(9)),
                before=no,
            )
        self.assertFalse(log.pending()[0])
        with self.assertRaises(ValueError):
            log.claim(run, recover=True)
        self.clock.return_value += 9
        lease = log.claim(run, recover=True)
        self.assertEqual(
            log.effect(run, lease, "first", {}, lambda: self.fail(), before=no), 42
        )
        with self.assertRaises(ValueError):
            log.effect(
                run, lease, "last", {"different": True}, lambda: self.fail(), before=no
            )
        self.assertEqual(log.effect(run, lease, "last", {}, lambda: 1, before=no), 1)

    def test_same_job_only(self):
        for k in ("first", "second"):
            self.submit(k, True)
            self.assertEqual(self.worker.process(k)["state"], "completed")
            self.assertEqual(len(self.api.status(k)["steps"]), 10)
        self.assertEqual(len(self.site.posts), 20)

    def test_explicit_provider_quota_and_retry_after(self):
        for header, seconds in (
            ("15", 15),
            (None, 0),
            (
                format_datetime(
                    datetime.fromtimestamp(
                        self.clock.return_value + 60, tz=timezone.utc
                    ),
                    usegmt=True,
                ),
                60,
            ),
        ):
            self.response.getheader.return_value = header
            with self.assertRaises(cloud.RateLimited) as error:
                cloud.post(cloud.VERTEX, "/v1/test", {}, b"fiction", "test")
            self.assertEqual(error.exception.retry_after, seconds)

    def test_ambiguous_quota_envelopes_remain_on_hold(self):
        for change in [
            {"code": 429.0},
            {"message": {"usageMetadata": {"promptTokenCount": 20}}},
            {"details": [{"metadata": {"usage_metadata": {}}}]},
            {"details": [{"embeddings": []}]},
            {"details": [{"response": {"totalTokenCount": 26}}]},
        ]:
            with self.subTest(change=change):
                error = {"code": 429, "status": "RESOURCE_EXHAUSTED", **change}
                self.assertIsNone(
                    cloud._quota_delay(json.dumps(dict(error=error)).encode(), "6")
                )

    def test_usage_and_other_errors_are_not_a_rejection(self):
        for status, body in (
            (500, self.response.read.return_value),
            (
                429,
                b'{"error":{"code":429,"status":"RESOURCE_EXHAUSTED"},"usageMetadata":{}}',
            ),
            (429, b"bad"),
        ):
            self.response.status = status
            self.response.read.return_value = body
            with self.assertRaises(ValueError) as caught:
                cloud.post(cloud.VERTEX, "/v1/test", {}, b"fiction", "test")
            self.assertNotIsInstance(caught.exception, cloud.RateLimited)

    def test_storage_capacity_retry_never_drops_generation(self):
        request = Mock(
            side_effect=[
                SimpleNamespace(status_code=429),
                SimpleNamespace(status_code=200, json=lambda: {"generation": "7"}),
            ]
        )
        with patch.object(google.time, "sleep"):
            self.assertEqual(
                google.CloudObjects(request, "sample-bucket").cas(
                    "account.json", b"{}", 6
                ),
                7,
            )
        self.assertEqual(
            [c.kwargs["params"]["ifGenerationMatch"] for c in request.call_args_list],
            [6, 6],
        )

    def test_checkpoint_codec_limits_integrity_and_legacy_read(self):
        raw = b"SQLite format 3\0" + b"A" * 100000
        packed = google.pack("jobs/pottery.sqlite", raw)
        self.assertLess(len(packed), len(raw) // 4)
        self.assertEqual(google.unpack("jobs/pottery.sqlite", raw, len(raw)), raw)
        self.assertEqual(google.unpack("jobs/pottery.sqlite", packed, len(raw)), raw)
        self.assertEqual(google.pack("account.json", raw), raw)
        for bad, n in [
            (packed[:-1], len(raw)),
            (packed + b"junk", len(raw)),
            (packed, len(raw) - 1),
            (packed[:25] + b"x" + packed[26:], len(raw)),
            (b"bad", len(raw)),
        ]:
            with self.assertRaises(ValueError):
                google.unpack("jobs/pottery.sqlite", bad, n)

    def test_checkpoint_count_keeps_every_financial_boundary(self):
        writes = []
        original = self.site.store.cas

        def measured(k, b, g):
            if k.startswith("jobs/"):
                writes.append(len(b))
            return original(k, b, g)

        self.site.store.cas = measured
        self.submit("one")
        self.assertEqual(self.worker.process("one")["state"], "completed")
        self.assertEqual(len(writes), 2 * 12 + 2)

    def test_same_job_repeated_refusal_needs_a_new_confirmation(self):
        self.submit("limited")
        self.site.fake_post = Mock(side_effect=cloud.RateLimited())
        self.assertEqual(self.worker.process("limited")["state"], "failed")
        code = self.api.status("limited")["rate_limit"]["confirm"]
        self.api.resume("limited", code, True)
        self.assertEqual(self.worker.process("limited")["state"], "failed")
        with self.assertRaises(ValueError):
            self.api.resume("limited", code, True)
        self.assertNotEqual(code, self.api.status("limited")["rate_limit"]["confirm"])
        self.assertEqual(self.site.fake_post.call_count, 2)

    def test_retry_info_cannot_be_skipped(self):
        self.response.getheader.return_value = "2"
        error = {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.RetryInfo",
                    "retryDelay": "5.125s",
                }
            ],
        }
        self.response.read.return_value = json.dumps(dict(error=error)).encode()
        with self.assertRaises(cloud.RateLimited) as failure:
            cloud.post(cloud.VERTEX, "/v1/test", {}, b"fiction", "test")
        self.assertEqual(failure.exception.retry_after, 6)
        error["details"].append({"usageMetadata": {"promptTokenCount": 51}})
        self.response.read.return_value = json.dumps(dict(error=error)).encode()
        with self.assertRaises(ValueError) as failure:
            cloud.post(cloud.VERTEX, "/v1/test", {}, b"fiction", "test")
        self.assertNotIsInstance(failure.exception, cloud.RateLimited)
