"""Fictional cold-container and transport tests. No cloud or workstation credentials."""

from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
from io import BytesIO
from integrations.hosted import app, example
from src.creative_signal import studio_cloud


class Hosted(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T19:00:00+00:00")
        )
        self.post = self.enterContext(
            patch.object(studio_cloud, "post", side_effect=AssertionError("network"))
        )
        self.enterContext(
            patch.object(studio_cloud, "access", side_effect=AssertionError("identity"))
        )
        self.site = example.site(self.base)
        self.api = self.site.api
        self.worker = self.site.worker
        self.store = self.site.store
        self.intent = "pottery"
        self.claim = self.api.preview(self.intent)["confirm"]

    def submit(self):
        return self.api.submit(self.intent, self.claim, True)

    def test_preview_never_starts_a_task(self):
        self.assertEqual(self.site.outbox, [])
        self.assertEqual(self.site.posts, [])
        for digest, ok in [(self.claim, False), ("0" * 64, True)]:
            with self.assertRaises(ValueError):
                self.api.submit(self.intent, digest, ok)
        self.assertFalse(self.site.outbox)
        self.assertFalse(self.site.posts)

    def test_duplicate_submission_and_delivery(self):
        queued = self.submit()
        self.assertEqual("queued", queued["state"])
        self.assertEqual(queued["run"], self.submit()["run"])
        self.assertEqual(self.site.outbox, [self.intent] * 2)
        self.assertFalse(self.site.posts)
        first = self.worker.process(self.intent)
        self.assertEqual(first["state"], "completed")
        count = len(self.site.posts)
        self.assertEqual(count, 10)
        self.assertEqual(first["run"], self.worker.process(self.intent)["run"])
        self.assertEqual(
            self.api.status(self.intent)["result"]["diversity"]["overall_diversity"],
            "distinct_concept",
        )
        self.assertEqual(count, len(self.site.posts))
        self.assertNotIn("vectors", self.api.status(self.intent)["result"])
        self.assertFalse(self.api.status(self.intent)["result"]["commercial_approval"])

    def test_changed_source_or_grant_blocks_delivery(self):
        self.submit()
        self.store.write("pairs/pottery/left.png", b"changed")
        with self.assertRaises(ValueError):
            self.worker.process(self.intent)
        self.assertFalse(self.site.posts)

    def test_revoked_after_completion(self):
        self.submit()
        self.worker.process(self.intent)
        self.store.write("grants/pottery.json", b"{}")
        with self.assertRaises(ValueError):
            self.api.status(self.intent)

    def test_provider_timeout_not_repeated(self):
        self.submit()
        self.site.fail_after = 1
        self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertEqual(len(self.site.posts), 1)

    def test_no_submitted_task_on_index_conflict(self):
        self.store.fail = "account.json"
        with self.assertRaises(app.Retry):
            self.submit()
        self.assertFalse(self.site.outbox)
        self.assertFalse(self.site.posts)
        self.store.fail = None
        self.assertEqual(self.submit()["state"], "queued")

    def test_no_execution_before_reservation_saved(self):
        self.submit()
        self.store.fail = "jobs/pottery.sqlite"
        with self.assertRaises(app.Retry):
            self.worker.process(self.intent)
        self.assertFalse(self.site.posts)
        self.store.fail = None
        self.assertEqual(self.worker.process(self.intent)["state"], "completed")

    def test_outbox_failure_resubmission(self):
        self.site.fail_tasks = True
        with self.assertRaises(app.Retry):
            self.submit()
        self.site.fail_tasks = False
        previous = self.api.status(self.intent)
        self.assertEqual(self.submit()["run"], previous["run"])
        self.assertEqual(self.site.outbox, ["pottery"])

    def register(self, name):
        from integrations.hosted import prepare
        from src.creative_signal.contracts import ROOT

        files = prepare.pair(
            ROOT / "examples/pair", "warm.png", "dry.png", name, self.site.binding
        )
        for key, value in files.items():
            self.store.write(key, value)
        preview = self.api.preview(name)
        self.api.submit(name, preview["confirm"], True)

    def test_concurrent_reservation_while_overrun(self):
        self.submit()
        self.register("second")
        response = self.site.fake_post

        def concurrent(*args):
            reply = response(*args)
            self.store.write("account.json", self.store.contents["account.json"][0])
            reply["usageMetadata"]["totalTokenCount"] = 5000000
            return reply

        self.site.fake_post = concurrent
        self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertTrue(json.loads(self.store.contents["account.json"][0])["closed"])
        self.assertTrue(self.store.version("stop.json"))
        self.site.fake_post = response
        with self.assertRaises(ValueError):
            self.worker.process("second")
        self.assertEqual(len(self.site.posts), 1)

    def test_stop_marker_write_failure_still_freezes_other_work(self):
        self.submit()
        self.register("second")
        response = self.site.fake_post

        def overrun(*args):
            reply = response(*args)
            reply["usageMetadata"]["totalTokenCount"] = 5000000
            return reply

        self.store.fail = "stop.json"
        self.site.fake_post = overrun
        self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertTrue(json.loads(self.store.contents["account.json"][0])["closed"])
        self.assertEqual(self.store.version("stop.json"), 0)
        self.store.fail = None
        self.site.fake_post = response
        with self.assertRaises(ValueError):
            self.worker.process("second")
        self.assertEqual(len(self.site.posts), 1)

    def test_stop_index_write_failure_still_freezes_other_work(self):
        self.submit()
        self.register("second")
        response = self.site.fake_post

        def overrun(*args):
            reply = response(*args)
            reply["usageMetadata"]["totalTokenCount"] = 5000000
            self.store.fail = "account.json"
            return reply

        self.site.fake_post = overrun
        self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertTrue(self.store.version("stop.json"))
        self.store.fail = None
        self.site.fake_post = response
        with self.assertRaises(ValueError):
            self.worker.process("second")
        self.assertEqual(len(self.site.posts), 1)

    def test_all_writes_fail_after_dispatch_cannot_release_another_job(self):
        self.submit()
        self.register("second")
        response = self.site.fake_post

        def overrun(*args):
            reply = response(*args)
            reply["usageMetadata"]["totalTokenCount"] = 5000000
            self.store.cas = lambda *a: (_ for _ in ()).throw(
                app.Retry("no durable write")
            )
            return reply

        original = self.store.cas
        self.site.fake_post = overrun
        with self.assertRaises(app.Retry):
            self.worker.process(self.intent)
        self.site.fake_post = response
        self.store.cas = original
        with self.assertRaises((app.Retry, ValueError)):
            self.worker.process("second")
        with patch("src.creative_signal.operations.time.time", return_value=9999999999):
            self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
            with self.assertRaises((app.Retry, ValueError)):
                self.worker.process("second")
        self.assertEqual(len(self.site.posts), 1)

    def test_completed_redelivery_does_not_affect_next_job(self):
        self.submit()
        self.register("second")
        self.worker.process(self.intent)
        self.worker.process(self.intent)
        self.worker.process("second")
        self.assertEqual(len(self.site.posts), 20)
        self.assertEqual(self.api.status("second")["state"], "completed")
        self.assertFalse(
            json.loads(self.store.contents["account.json"][0]).get("active")
        )

    def test_emergency_stop_alone_blocks_execution(self):
        self.submit()
        self.store.write("stop.json", b"{}")
        with self.assertRaises(ValueError):
            self.worker.process("pottery")
        self.assertFalse(self.site.posts)

    def test_stale_unstarted_releases_reservation(self):
        from src.creative_signal import studio_read

        self.submit()
        with patch.object(studio_read, "recipe", return_value="new"):
            self.assertEqual(self.worker.process(self.intent)["state"], "stale")
        state = json.loads(self.store.contents["account.json"][0])
        self.assertEqual(state["jobs"][self.intent]["held"], 0)
        self.assertFalse(self.site.posts)

    def test_partial_intent_cannot_expand_after_price_change(self):
        self.store.fail = "jobs/pottery.sqlite"
        with self.assertRaises(app.Retry):
            self.submit()
        self.store.fail = None
        for extra in ["second", "third", "fourth"]:
            self.register(extra)
        with patch.dict(studio_cloud.ALLOW, opening=165000):
            with self.assertRaises(ValueError):
                self.api.preview(self.intent)
        self.assertEqual(self.submit()["state"], "queued")
        state = json.loads(self.store.contents["account.json"][0])
        self.assertLessEqual(
            sum(x["held"] for x in state["jobs"].values()), state["profile"]["cap"]
        )

    def test_verified_reserve_released_only_after_completion(self):
        site = example.site(self.base / "separate", metering="verified")
        code = site.api.preview(self.intent)["confirm"]
        site.api.submit(self.intent, code, True)

        def held():
            return json.loads(site.store.contents["account.json"][0])["jobs"][
                self.intent
            ]["held"]

        maximum = held()
        self.assertEqual(site.worker.process(self.intent)["state"], "completed")
        final = site.api.status(self.intent)
        self.assertEqual(held(), final["reserved_microusd"])
        self.assertLess(held(), maximum)
        self.assertGreater(held(), 0)

    def test_acl_and_worker_routing(self):
        def ask(role, identity, payload, path="/work"):
            raw = json.dumps(payload).encode()
            e = {
                "REQUEST_METHOD": "POST",
                "PATH_INFO": path,
                "HTTP_AUTHORIZATION": identity,
                "CONTENT_TYPE": "application/json",
                "CONTENT_LENGTH": str(len(raw)),
                "wsgi.input": BytesIO(raw),
            }
            statuses = []
            server = app.endpoint(
                role, self.worker if role == "worker" else self.api, lambda h: h == role
            )
            reply = b"".join(server(e, lambda result, headers: statuses.append(result)))
            self.assertNotIn(str(self.base).encode(), reply)
            return int(statuses[0].split()[0])

        self.submit()
        self.assertEqual(ask("worker", "", {"intent": self.intent}), 403)
        self.assertEqual(ask("worker", "api", {"intent": self.intent}), 403)
        self.assertEqual(ask("worker", "worker", {"intent": "../outside"}), 400)
        self.assertEqual(
            ask("worker", "worker", {"intent": self.intent, "extra": 1}), 400
        )
        self.assertEqual(ask("api", "api", {"intent": self.intent}), 404)
        self.assertEqual(
            ask("worker", "worker", {"intent": self.intent}, "/submit"), 404
        )
        self.assertEqual(ask("api", "api", {"intent": self.intent}, "/preview"), 200)
        self.assertFalse(self.site.posts)
        self.assertEqual(ask("worker", "worker", {"intent": self.intent}), 200)
        self.assertEqual(len(self.site.posts), 10)

    def test_cold_worker_uses_loaded_state_and_approved_identity(self):
        self.submit()
        worker = app.Desk(
            self.base / "scratch",
            self.store,
            self.site.binding,
            access=lambda p, warehouse: b"fiction" if not warehouse else self.fail(),
        )
        with patch.object(studio_cloud, "post", side_effect=self.site.fake_post):
            self.assertEqual(worker.process(self.intent)["state"], "completed")
        self.assertFalse((self.base / "scratch" / "workspace").exists())
        fresh = app.Desk(
            self.base / "scratch",
            self.store,
            self.site.binding,
            access=lambda *_: self.fail("repeated authentication"),
        )
        self.assertEqual(fresh.process(self.intent)["state"], "completed")
        self.assertEqual(len(self.site.posts), 10)

    def test_unknown_delivery_if_receipt_save_lost(self):
        self.submit()
        first = self.site.fake_post

        def interrupt(*a):
            response = first(*a)
            self.store.fail = "jobs/pottery.sqlite"
            return response

        self.site.fake_post = interrupt
        with self.assertRaises(app.Retry):
            self.worker.process(self.intent)
        self.store.fail = None
        with patch("src.creative_signal.operations.time.time", return_value=9999999999):
            self.assertEqual(self.worker.process(self.intent)["state"], "reconcile")
        self.assertEqual(len(self.site.posts), 1)

    def test_grant_change_mid_run_stops_new_calls(self):
        self.submit()
        first = self.site.fake_post

        def revoke(*a):
            answer = first(*a)
            self.store.write("grants/pottery.json", b"{}")
            return answer

        self.site.fake_post = revoke
        self.assertNotEqual(self.worker.process(self.intent)["state"], "completed")
        self.assertEqual(len(self.site.posts), 1)
        with self.assertRaises(ValueError):
            self.api.status(self.intent)

    def test_same_cap_for_independent_pair_ledgers(self):
        import copy
        from integrations.hosted import prepare
        from src.creative_signal.contracts import ROOT

        self.submit()
        raw = json.loads(self.store.contents["account.json"][0])
        second = copy.deepcopy(raw["jobs"][self.intent])
        second["held"] = raw["profile"]["cap"] - second["held"]
        raw["jobs"]["full"] = second
        self.store.write("account.json", json.dumps(raw).encode())
        files = prepare.pair(
            ROOT / "examples/pair", "warm.png", "dry.png", "second", self.site.binding
        )
        for key, value in files.items():
            self.store.write(key, value)
        with self.assertRaisesRegex(ValueError, "Admission"):
            self.api.preview("second")
        self.assertEqual(len(self.site.posts), 0)

    def test_initialized_job_loss_does_not_auto_restart(self):
        self.submit()
        self.store.contents.pop("jobs/pottery.sqlite")
        with self.assertRaises((ValueError, KeyError)):
            self.submit()
        self.assertEqual(self.site.posts, [])


class CloudTransport(unittest.TestCase):
    def test_identity_checks(self):
        from integrations.hosted.google import authenticate

        values = dict(
            email="service",
            aud="worker",
            iss="accounts.google.com",
            email_verified=True,
        )

        def verify(token, aud):
            self.assertEqual((token, aud), ("sample", "worker"))
            return values

        def check():
            return authenticate("Bearer sample", verify, "worker", "service")

        self.assertTrue(check())
        for key, value in [
            ("iss", "other"),
            ("aud", "app"),
            ("email", "browser"),
            ("email_verified", False),
        ]:
            with patch.dict(values, {key: value}):
                self.assertFalse(check())
        self.assertFalse(authenticate("", verify, "worker", "service"))

    def test_task_payload_is_only_the_intent(self):
        from integrations.hosted.google import queue
        from types import SimpleNamespace
        from unittest.mock import Mock
        import base64

        request = Mock(return_value=SimpleNamespace(status_code=200))
        queue(request, "project", "work", "https://worker.run.app", "delivery")(
            "sample"
        )
        job = request.call_args.kwargs["json"]["task"]["httpRequest"]
        self.assertEqual("https://worker.run.app/work", job["url"])
        self.assertEqual(
            {"intent": "sample"}, json.loads(base64.b64decode(job["body"]))
        )
        self.assertEqual(
            {"serviceAccountEmail": "delivery", "audience": "https://worker.run.app"},
            job["oidcToken"],
        )

    def test_objects_pin_current_generation(self):
        from integrations.hosted.google import CloudObjects
        from types import SimpleNamespace
        from unittest.mock import Mock

        meta = SimpleNamespace(
            status_code=200, json=lambda: {"size": "3", "generation": "32"}
        )
        request = Mock(
            side_effect=[
                meta,
                SimpleNamespace(status_code=200, content=b"abc"),
                SimpleNamespace(status_code=412),
            ]
        )
        bucket = CloudObjects(request, "sample-bucket")
        self.assertEqual(bucket.read("dir/item", 10), (b"abc", 32))
        self.assertEqual(request.call_args.kwargs["params"]["ifGenerationMatch"], 32)
        self.assertTrue(request.call_args.args[1].endswith("/dir%2Fitem"))
        with self.assertRaises(app.Retry):
            bucket.cas("dir/item", b"new", 32)
        self.assertEqual(request.call_args.kwargs["params"]["ifGenerationMatch"], 32)

    def test_credential_scope_and_roles(self):
        from integrations.hosted import google
        from types import SimpleNamespace as NS
        from unittest.mock import Mock
        import sys, os

        service = "@" + "example-studio" + ".iam.gserviceaccount.com"
        cfg = dict(
            CSK_ROLE="worker",
            K_SERVICE="worker",
            CSK_PROJECT="example-studio",
            CSK_API_CALLER="dashboard" + service,
            CSK_TASK_CALLER="task-set" + service,
            CSK_WORKER_URL="https://worker.run.app",
            CSK_AUDIENCE="https://worker.run.app",
            CSK_BUCKET="example-studio",
            CSK_BINDING="1" * 64,
            CSK_ALLOW_UPLOAD="yes",
        )
        cred = NS(
            service_account_email="allowed-sa" + service, token="fixture", valid=True
        )
        fake = NS(Credentials=Mock(return_value=cred))
        auth = NS(compute_engine=fake)
        libs = {
            "google": NS(auth=auth),
            "google.auth": auth,
            "google.auth.transport": NS(),
            "google.auth.transport.requests": NS(Request=Mock()),
            "google.oauth2": NS(id_token=Mock()),
            "requests": NS(Session=Mock()),
        }
        with (
            patch.dict(os.environ, cfg, clear=True),
            patch.dict(sys.modules, libs),
            patch.object(google, "endpoint", side_effect=lambda role, d, fn: d),
        ):
            worker = google.application()
            profile = {"project": "example-studio", "service_account": "allowed-sa"}
            self.assertEqual(worker.access(profile, False), b"fixture")
            with self.assertRaises(ValueError):
                worker.access(profile, True)
            with self.assertRaises(ValueError):
                worker.access(dict(profile, project="different"), False)
            with self.assertRaises(ValueError):
                worker.access(dict(profile, service_account="someone"), False)
            with patch.dict(os.environ, CSK_API_CALLER=cfg["CSK_TASK_CALLER"]):
                with self.assertRaises(ValueError):
                    google.application()
            with patch.dict(os.environ, CSK_ALLOW_UPLOAD="no"):
                with self.assertRaises(ValueError):
                    google.application()
