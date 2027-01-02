"""The queue-woken worker with advice. Fictional storage, provider and Hermes stand-in."""

from io import BytesIO, StringIO
import contextlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from integrations.hosted import app, example, prepare
from src.creative_signal import adviser, hermes_bridge, studio_cloud
from src.creative_signal import studio_run
from src.creative_signal.contracts import ROOT
from tests.fake_hermes import sdk
from tests.test_advice_step import Killed

LATER = 9_999_999_999


class HostedAdvice(unittest.TestCase):
    advice = "hermes"

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.now = self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T19:00:00+00:00")
        )
        for name in ("post", "access"):
            self.enterContext(
                patch.object(studio_cloud, name, side_effect=AssertionError("network"))
            )
        self.enterContext(patch.dict(os.environ, example.stand_in()))
        self.site = example.site(self.base, advice=self.advice)
        self.store = self.site.store

    def account(self):
        return json.loads(self.store.contents["account.json"][0])

    def grant(self, name="pottery"):
        return json.loads(self.store.contents["grants/" + name + ".json"][0])

    def change_grant(self, **values):
        grant = self.grant()
        for key, value in values.items():
            grant.pop(key, None)
            if value is not None:
                grant[key] = value
        self.store.write("grants/pottery.json", json.dumps(grant).encode())

    def add(self, name, advice="hermes"):
        files = prepare.pair(
            *(ROOT / "examples/pair", "warm.png", "dry.png", name, self.site.binding),
            advice=advice,
        )
        for key, value in files.items():
            self.store.write(key, value)
        return self.submit(name)

    def submit(self, name="pottery"):
        code = self.site.api.preview(name)["confirm"]
        return self.site.api.submit(name, code, True)

    def process(self, name="pottery"):
        return self.site.worker.process(name)

    def status(self, name="pottery"):
        return self.site.api.status(name)

    def without_hermes(self):
        return patch.dict(os.environ, CSK_HERMES_ROOT="", CSK_HERMES_PYTHON="")

    def test_one_delivery_reviews_then_advises(self):
        preview = self.site.api.preview("pottery")
        self.assertEqual("agentic", preview["level"])
        self.assertEqual(0.16, preview["advice"]["maximum_usd"])
        self.assertEqual("checked_by_worker", preview["advice"]["state"])
        self.submit()
        done = self.process()
        self.assertEqual(("completed", "attached"), (done["state"], done["advice"]))
        self.assertEqual(12, len(self.site.posts))
        self.assertEqual(done, self.process())
        self.assertEqual(12, len(self.site.posts))
        self.assertNotIn("active", self.account())
        self.assertEqual("attached", self.status()["advisory_status"])

    def test_offline_example_counts(self):
        plain, full = example.rehearse(), example.rehearse("hermes")
        self.assertEqual((10, 0), counts(plain))
        self.assertEqual((12, 0), counts(full))
        self.assertEqual("attached", full["advice"])
        self.assertEqual(plain["decision"], full["decision"])

    def test_grant_without_the_field_keeps_its_old_meaning_and_ceiling(self):
        whole = self.site.api.preview("pottery")["limit_usd"]
        self.change_grant(advice=None)
        # Even in a bucket whose setup prefers Hermes.
        self.assertEqual("hermes", self.account()["profile"]["adviser"]["choice"])
        preview = self.site.api.preview("pottery")
        self.assertEqual("advanced", preview["level"])
        self.assertAlmostEqual(whole - 0.16, preview["limit_usd"])
        self.assertIsNone(preview["advice"]["adviser"])
        self.submit()
        done = self.process()
        self.assertEqual("completed", done["state"])
        self.assertNotIn("advice", done)
        self.assertEqual(10, len(self.site.posts))

    def test_grant_says_no(self):
        self.change_grant(advice=prepare.permission("none"))
        self.assertEqual("advanced", self.site.api.preview("pottery")["level"])

    def test_unclear_permission_is_refused(self):
        good = prepare.permission("hermes")
        for bad in (
            dict(good, version=2),
            dict(good, adviser="other"),
            dict(good, maximum_microusd=159_999),
            dict(good, maximum_microusd=True),
            dict(good, extra=1),
            "hermes",
        ):
            with self.subTest(bad):
                self.change_grant(advice=bad)
                with self.assertRaises(ValueError):
                    self.site.api.preview("pottery")
        self.assertEqual({}, self.account()["jobs"])

    def test_image_without_hermes_still_reviews_and_frees_the_queue(self):
        self.submit()
        self.add("second")
        with self.without_hermes():
            done = self.process()
            self.assertEqual(
                ("completed", "not_configured"), (done["state"], done["advice"])
            )
            self.assertNotIn("active", self.account())
            self.assertEqual("completed", self.process("second")["state"])
        self.assertEqual(20, len(self.site.posts))
        self.assertEqual("completed", self.status()["state"])

    def test_repeat_only_the_advice_after_an_update(self):
        self.submit()
        with self.without_hermes():
            self.process()
        released = self.account()["jobs"]["pottery"]["held"]
        code = self.status()["advice"]["confirm"]
        woken = len(self.site.outbox)
        for bad in ((code, False), ("0" * 64, True)):
            with self.assertRaises(ValueError):
                self.site.api.resume("pottery", *bad)
        self.assertEqual(
            "completed", self.site.api.resume("pottery", code, True)["state"]
        )
        self.assertEqual(woken + 1, len(self.site.outbox))
        again = self.account()["jobs"]["pottery"]
        self.assertEqual(released + 160_000, again["held"])
        self.assertLessEqual(again["held"], again["maximum"])
        self.assertEqual("attached", self.process()["advice"])
        self.assertEqual(12, len(self.site.posts))
        with self.assertRaises(ValueError):
            self.site.api.resume("pottery", code, True)

    def test_an_unclear_advice_receipt_does_not_block_the_next_review(self):
        self.submit()
        self.add("second")
        self.site.fail_after = 11
        done = self.process()
        self.assertEqual(("completed", "reconcile"), (done["state"], done["advice"]))
        self.assertEqual(done, self.process())
        self.assertEqual(11, len(self.site.posts))
        self.assertGreaterEqual(self.account()["jobs"]["pottery"]["held"], 80_000)
        self.assertEqual("completed", self.process("second")["state"])
        self.assertEqual(23, len(self.site.posts))

    def test_an_unclear_review_receipt_still_blocks_everything(self):
        self.submit()
        self.add("second")
        self.site.fail_after = 3
        self.assertEqual("reconcile", self.process()["state"])
        with self.assertRaises(app.Retry):
            self.process("second")
        self.assertEqual(3, len(self.site.posts))

    def test_cold_start_between_the_review_and_the_advice(self):
        self.submit()
        with (
            patch.object(studio_run, "advise", side_effect=Killed),
            self.assertRaises(Killed),
        ):
            self.process()
        self.assertEqual(10, len(self.site.posts))
        self.assertTrue(self.account()["active"])
        found = self.status()
        self.assertEqual(
            ("completed", "waiting"), (found["state"], found["advisory_status"])
        )
        self.assertEqual("attached", self.process()["advice"])
        self.assertEqual(12, len(self.site.posts))
        self.assertNotIn("active", self.account())

    def test_killed_after_the_advice_request_left(self):
        self.submit()
        real = self.site.fake_post

        def die(*args):
            if len(self.site.posts) == 10:
                self.site.posts.append("sent")
                raise Killed
            return real(*args)

        self.site.fake_post = die
        # The gateway thread reports the end of its process as a lost request.
        with contextlib.redirect_stderr(StringIO()), contextlib.suppress(Killed):
            self.process()
        self.site.fake_post = real
        with patch("src.creative_signal.operations.time.time", return_value=LATER):
            self.assertEqual("reconcile", self.process()["advice"])
        self.assertEqual(11, len(self.site.posts))

    def test_second_delivery_during_the_advice_waits(self):
        self.submit()
        seen = []
        real = studio_run._ask

        def meanwhile(*args):
            with self.assertRaises(app.Retry):
                self.process()
            seen.append(len(self.site.posts))
            return real(*args)

        with patch.object(studio_run, "_ask", side_effect=meanwhile):
            self.assertEqual("attached", self.process()["advice"])
        self.assertEqual([10], seen)
        self.assertEqual(12, len(self.site.posts))

    def test_grant_withdrawn_after_the_review(self):
        self.submit()
        real = studio_run.advise

        def late(*args, **kwargs):
            self.store.write("grants/pottery.json", b"{}")
            return real(*args, **kwargs)

        with (
            patch.object(studio_run, "advise", side_effect=late),
            contextlib.suppress(ValueError, app.Retry),
        ):
            self.process()
        self.assertEqual(10, len(self.site.posts))
        with self.assertRaises(ValueError):
            self.status()

    def test_expiry_between_the_review_and_the_advice(self):
        self.submit()
        real = studio_run.advise

        def late(*args, **kwargs):
            self.now.return_value = self.account()["profile"]["expires"]
            return real(*args, **kwargs)

        with (
            patch.object(studio_run, "advise", side_effect=late),
            contextlib.suppress(ValueError, app.Retry),
        ):
            self.process()
        self.assertEqual(10, len(self.site.posts))

    def test_stop_for_everybody_also_stops_advice(self):
        self.submit()
        with self.without_hermes():
            self.process()
        code = self.status()["advice"]["confirm"]
        self.store.write("stop.json", b"{}")
        with self.assertRaises(ValueError):
            self.site.api.resume("pottery", code, True)
        self.assertEqual(10, len(self.site.posts))

    def test_another_brand_cannot_open_or_pay_here(self):
        other = example.site(self.base / "other", advice="none")
        self.assertNotEqual(other.binding, self.site.binding)
        self.submit()
        desk = app.Desk(
            self.base / "scratch",
            self.store,
            other.binding,
            access=lambda *_: b"fiction",
        )
        for call in (desk.process, desk.status, desk.cancel):
            with self.subTest(call.__name__), self.assertRaises(ValueError):
                call("pottery")
        with self.assertRaises(ValueError):
            desk.health()
        for key in ("grants/pottery.json", "pairs/pottery/left.png"):
            self.store.write(key, other.store.contents[key][0])
        with self.assertRaises(ValueError):
            self.process()
        self.assertEqual([], self.site.posts)

    def test_cancel(self):
        self.submit()
        with self.without_hermes():
            self.process()
        done = self.site.api.cancel("pottery")
        self.assertEqual(("completed", "cancelled"), (done["state"], done["advice"]))
        self.assertEqual("cancelled", self.process()["advice"])
        self.assertEqual(10, len(self.site.posts))
        self.add("waiting")
        self.assertEqual("cancelled", self.site.api.cancel("waiting")["state"])
        self.assertEqual(0, self.account()["jobs"]["waiting"]["held"])
        self.assertEqual("cancelled", self.process("waiting")["state"])
        self.assertEqual(10, len(self.site.posts))

    def test_health_reads_the_index_and_wakes_nobody(self):
        self.submit()
        self.process()
        before, woken = len(self.site.posts), list(self.site.outbox)
        versions = {k: v[1] for k, v in self.store.contents.items()}
        found = self.site.api.health()
        self.assertEqual("hermes", found["adviser"])
        self.assertEqual("attached", found["last_advice"]["state"])
        self.assertTrue(found["last_completed"]["at"])
        self.assertIsNone(found["active"])
        self.assertEqual((before, woken), (len(self.site.posts), self.site.outbox))
        self.assertEqual(versions, {k: v[1] for k, v in self.store.contents.items()})

    def test_routes(self):
        self.submit()

        def ask(path, body, role="api"):
            raw = json.dumps(body).encode()
            head = []
            desk = self.site.api if role == "api" else self.site.worker
            answer = app.endpoint(role, desk, lambda h: h == role)(
                {
                    "REQUEST_METHOD": "POST",
                    "PATH_INFO": path,
                    "HTTP_AUTHORIZATION": role,
                    "CONTENT_TYPE": "application/json",
                    "CONTENT_LENGTH": str(len(raw)),
                    "wsgi.input": BytesIO(raw),
                },
                lambda status, headers: head.append(status),
            )
            return int(head[0].split()[0]), json.loads(b"".join(answer))

        self.assertEqual(200, ask("/health", {})[0])
        self.assertEqual(400, ask("/health", {"intent": "pottery"})[0])
        self.assertEqual(404, ask("/health", {}, role="worker")[0])
        self.assertEqual("cancelled", ask("/cancel", {"intent": "pottery"})[1]["state"])

    def test_broken_and_outside_answers(self):
        for fault, state in (("broken", "unreachable"), ("raises", "failed")):
            with self.subTest(fault):
                name = "with-" + fault
                home = sdk(self.base / "sdk", fault)
                self.add(name)
                before = len(self.site.posts)
                with patch.dict(os.environ, CSK_HERMES_ROOT=str(home)):
                    done = self.process(name)
                self.assertEqual(("completed", state), (done["state"], done["advice"]))
                self.assertEqual(before + 10, len(self.site.posts))

    def test_money_stays_inside_the_approved_maximum(self):
        whole = self.site.api.preview("pottery")["limit_usd"]
        self.submit()
        job = self.account()["jobs"]["pottery"]
        self.assertAlmostEqual(whole, job["maximum"] / 1e6)
        self.process()
        job = self.account()["jobs"]["pottery"]
        self.assertLessEqual(job["held"], job["maximum"])
        self.assertEqual(self.status()["reserved_microusd"], job["held"])


def counts(result):
    return result["simulated_requests"], result["extra_requests_on_repeat"]


class Prepare(unittest.TestCase):
    """What the operator stages. The command never signs in."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T19:00:00+00:00")
        )
        example.onboard.onboard(
            self.base / "brand",
            json.loads((ROOT / "examples/onboarding.json").read_bytes()),
        )

    def stage(self, name, *extra):
        out = self.base / name
        words = [
            *("prepare", str(self.base / "brand"), str(ROOT / "examples/pair")),
            *("--left", "warm.png", "--right", "dry.png", "--intent", name),
            *("--project", "studio-example", "--service-account", "review-worker"),
            *("--limit-usd", "2", "--approved-us-processing"),
            *("--output", str(out), *extra),
        ]
        said = StringIO()
        with patch("sys.argv", words), contextlib.redirect_stdout(said):
            prepare.main()
        files = {
            p.relative_to(out).as_posix(): p.read_bytes()
            for p in out.rglob("*")
            if p.is_file()
        }
        return files, said.getvalue()

    def test_new_bucket_permits_hermes_and_names_the_price(self):
        files, said = self.stage("first")
        self.assertEqual(
            dict(version=1, adviser="hermes", maximum_microusd=160_000),
            json.loads(files["grants/first.json"])["advice"],
        )
        self.assertIn("USD 0.16", said)
        files, said = self.stage("second", "--adviser", "none")
        self.assertEqual(
            "none", json.loads(files["grants/second.json"])["advice"]["adviser"]
        )
        self.assertIn("Main review only", said)

    def test_python_callers_from_before_get_the_old_files(self):
        files = prepare.bootstrap(
            self.base / "brand", "studio-example", "review-worker", "1"
        )
        self.assertNotIn("adviser", json.loads(files["account.json"])["profile"])
        pair = prepare.pair(
            ROOT / "examples/pair", "warm.png", "dry.png", "x", "0" * 64
        )
        self.assertNotIn("advice", json.loads(pair["grants/x.json"]))

    def test_adding_a_pair_never_replaces_the_running_account(self):
        from src.creative_signal.operations import digest

        first, _ = self.stage("first")
        binding = digest(json.loads(first["account.json"])["profile"])
        more, _ = self.stage("more", "--existing", binding)
        self.assertNotIn("account.json", more)
        self.assertEqual(binding, json.loads(more["grants/more.json"])["profile"])
        with (
            contextlib.redirect_stderr(StringIO()),
            self.assertRaises((SystemExit, ValueError)),
        ):
            self.stage("wrong", "--existing", "0" * 64)

    def test_one_price_everywhere(self):
        self.assertEqual(0.16, adviser.maximum_usd())
        self.assertEqual(160_000, prepare.permission("hermes")["maximum_microusd"])
        self.assertTrue(hermes_bridge.GUIDE)
