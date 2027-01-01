"""One choice at setup decides about Hermes. Old setups, plans and jobs keep their meaning."""

import json
from pathlib import Path
import os
from unittest.mock import patch

from src.creative_signal import adviser, hermes_bridge, studio_cloud, studio_run
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.operations import decode, digest, encode
from tests.fake_hermes import AdvancedCase
from tools import worker_service

PAIR_USD = 0.16


class Setup(AdvancedCase):
    def preview(self, *extra, intent="pair"):
        return self.cmd("preview", *self.pair(intent, *extra))

    def prefer(self, **values):
        path = self.ws / "workspace.json"
        path.write_text(json.dumps(dict(read(path), **values)))

    def test_new_setup_chooses_hermes_once_and_says_so(self):
        out = self.setup_advanced()
        self.assertEqual("every_advanced_job", out["adviser"]["default"])
        self.assertEqual(PAIR_USD, out["adviser"]["maximum_usd_per_job"])
        self.assertEqual(
            dict(version=1, choice="hermes"), self.log().profile["adviser"]
        )
        step = self.preview()["advice"]
        self.assertEqual(
            ("Hermes", "setup", PAIR_USD),
            (step["adviser"], step["chosen"], step["maximum_usd"]),
        )
        self.assertEqual("not_configured", step["state"])

    def test_the_preview_total_is_the_sum_of_its_two_parts(self):
        self.setup_advanced()
        whole, main = self.preview(), self.preview("--main-only")
        self.assertAlmostEqual(
            whole["limit_usd"], main["limit_usd"] + whole["advice"]["maximum_usd"]
        )
        self.assertAlmostEqual(whole["advice"]["main_review_usd"], main["limit_usd"])
        self.assertEqual(dict(adviser=None, maximum_usd=0), main["advice"])

    def test_main_review_only_at_setup_or_for_one_job(self):
        self.setup_advanced("--adviser", "none")
        self.assertIsNone(self.preview()["advice"]["adviser"])
        # One job can still ask for it.
        self.assertEqual("job", self.preview("--hermes")["advice"]["chosen"])
        with self.assertRaisesRegex(ValueError, "--main-only"):
            self.preview("--hermes", "--main-only")

    def test_local_reviews_never_get_the_step(self):
        self.setup_advanced()
        args = [a for a in self.pair("local") if a != "--advanced"]
        self.assertEqual(0, self.cmd("preview", *args)["maximum_calls"])
        run = self.cmd(
            "enqueue", *args, "--confirm", self.cmd("preview", *args)["confirm"]
        )["run"]
        self.assertEqual("awaiting_reading", self.cmd("worker")["state"])
        self.assertNotIn("advice", self.cmd("status", run))
        self.assertEqual([], self.sent)

    def test_easy_has_no_adviser_to_set(self):
        with self.assertRaisesRegex(ValueError, "Advanced"):
            self.cmd("init", "--adviser", "hermes")
        out = self.cmd("init")
        self.assertEqual("only_when_asked", out["adviser"]["default"])
        self.assertNotIn("adviser", self.log().profile)

    def test_a_preference_saved_before_the_choice_gains_no_paid_step(self):
        for level in ("advanced", "agentic"):
            with self.subTest(level):
                config = dict(review_level=level)
                self.assertIsNone(adviser.first_choice(None, config))
        self.prefer(review_level="agentic")
        out = self.setup_advanced()
        self.assertEqual("only_when_asked", out["adviser"]["default"])
        self.assertNotIn("adviser", self.log().profile)
        self.assertIsNone(self.preview()["advice"]["adviser"])

    def test_the_answer_from_onboarding_is_used(self):
        self.prefer(review_level="advanced", adviser="none")
        self.assertEqual(
            "main_review_only", self.setup_advanced()["adviser"]["default"]
        )
        self.assertEqual(adviser.NONE, adviser.first_choice("none", {})["choice"])
        self.assertEqual(
            adviser.HERMES,
            adviser.first_choice("hermes", dict(adviser="none"))["choice"],
        )

    def test_old_profile_plan_and_queue_keep_their_cost(self):
        """Exactly what an earlier version stored: no choice, no advice field in the plan."""
        self.prefer(review_level="advanced")
        self.setup_advanced()
        self.assertNotIn("adviser", self.log().profile)
        plain = self.preview()
        self.assertEqual(10, plain["maximum_calls"])
        run = self.approve("old")
        row = self.log().record(run)
        plan = decode(row["plan"])
        self.assertNotIn("advice", plan)
        self.assertFalse(plan["hermes"])
        with self.hermes():
            self.work()
            found = self.cmd("status", run)
        self.assertEqual("not_requested", found["advisory_status"])
        self.assertEqual(10, len(self.sent))
        # A job from back then that did ask for Hermes runs its two approved requests.
        asked = self.approve("old-asked", "--hermes")
        old = decode(self.log().record(asked)["plan"])
        old.pop("advice")
        with self.log().tx() as db:
            db.execute(
                "UPDATE tasks SET plan=?,digest=? WHERE run=?",
                (encode(old), digest(old), asked),
            )
        with self.hermes():
            self.work()
        self.assertEqual([1, 1], self.counts()[1:])
        self.assertEqual("attached", self.cmd("status", asked)["advisory_status"])

    def test_a_result_with_the_suggestion_inside_still_opens(self):
        """Earlier versions sealed the suggestion into the review itself."""
        self.setup_advanced()
        run = self.approve()
        with self.hermes():
            self.work()
        log = self.log()
        row = log.record(run)
        new = self.cmd("status", run)["result"]["coordinator"]
        result = dict(decode(row["result"]), coordinator=advice_answer(log, run))
        with log.tx() as db:
            body = encode(result)
            db.execute(
                "UPDATE tasks SET result=?,artifact=? WHERE run=?",
                (body, digest(body.encode()), run),
            )
            db.execute("DROP TABLE advice_runs")
        found = self.cmd("status", run)
        self.assertEqual("attached", found["advisory_status"])
        self.assertEqual(new, found["result"]["coordinator"])
        self.assertNotIn("advice", found)

    def test_an_unknown_version_of_the_field_is_refused(self):
        for bad in (
            dict(version=2, choice="hermes"),
            dict(version=1, choice="other"),
            dict(version=1),
            "hermes",
        ):
            with self.subTest(bad), self.assertRaises(ValueError):
                adviser.choice(bad)
        self.assertIsNone(adviser.choice(None))

    def test_readiness_tells_its_states_apart(self):
        self.setup_advanced()

        def state():
            return self.cmd("status")["adviser"]["state"]

        self.assertEqual("not_configured", state())
        with patch.dict(os.environ, CSK_HERMES_ROOT="/not/here"):
            self.assertEqual("unreachable", state())
        with self.hermes("broken"):
            self.assertEqual("not_checked", state())
            with self.assertRaises(ValueError):
                self.cmd("check-hermes")
            self.assertEqual("unreachable", state())
        with self.hermes():
            self.assertEqual("not_checked", state())  # Another Hermes, so not checked.
            self.assertEqual(0, self.cmd("check-hermes")["provider_calls"])
            self.assertEqual("ready", state())
            self.assertEqual("ready", self.cmd("health")["adviser"]["state"])
            page = Path(self.cmd("board")["file"]).read_text(encoding="utf8")
            self.assertIn("Adviser · Hermes · ready", page)
            self.cmd("close-cloud")
            self.assertEqual("not_permitted", state())
        self.assertEqual([], self.sent)

    def test_watcher_checks_hermes_once_when_the_setup_chose_it(self):
        self.setup_advanced()
        checks = []
        with (
            self.hermes(),
            patch.object(adviser, "check", side_effect=lambda log: checks.append(1)),
            patch.object(studio_run.time, "sleep", side_effect=[None, None, OSError]),
            self.assertRaises(OSError),
        ):
            self.cmd("worker", "--watch", "--allow-upload")
        self.assertEqual([1], checks)

    def test_service_gets_the_paths_without_another_switch(self):
        self.setup_advanced()
        with (
            patch.object(worker_service.shutil, "which", return_value="/opt/x/gcloud"),
            self.hermes(),
        ):
            with_it = worker_service.build(self.ws, "linux", upload=True)
            local = worker_service.build(self.ws, "linux")
        self.assertIn(b"CSK_HERMES_ROOT", with_it)
        self.assertNotIn(b"CSK_HERMES_ROOT", local)
        with patch.object(worker_service.shutil, "which", return_value="/opt/x/gcloud"):
            self.assertNotIn(
                b"CSK_HERMES", worker_service.build(self.ws, "linux", upload=True)
            )


def advice_answer(log, run):
    from src.creative_signal import advice_run

    return advice_run.answer(log, run)


class Onboarding(AdvancedCase):
    def make(self, **extra):
        home = self.base / ("b" + str(len(list(self.base.iterdir()))))
        answers = dict(read(ROOT / "examples/onboarding.json"), **extra)
        onboard(home, answers)
        return read(home / "workspace.json")

    def test_choice_is_written_only_for_advanced(self):
        self.assertNotIn("adviser", self.make(review_level="easy"))
        self.assertEqual("hermes", self.make(review_level="advanced")["adviser"])
        self.assertEqual("hermes", self.make(review_level="agentic")["adviser"])
        self.assertEqual(
            "none", self.make(review_level="advanced", adviser="none")["adviser"]
        )

    def test_choices_that_contradict_each_other(self):
        for extra in (
            dict(review_level="easy", adviser="hermes"),
            dict(review_level="agentic", adviser="none"),
            dict(review_level="advanced", adviser="other"),
        ):
            with self.subTest(extra), self.assertRaises(ValueError):
                self.make(**extra)

    def test_the_choice_changes_no_rule_that_a_review_was_bound_to(self):
        from src.creative_signal.studio_read import settings

        before = settings(self.ws)
        path = self.ws / "workspace.json"
        path.write_text(
            json.dumps(dict(read(path), review_level="advanced", adviser="none"))
        )
        self.assertEqual(before, settings(self.ws))


class Guard(AdvancedCase):
    """The separate process may talk to the gateway on this computer and to nobody else."""

    def test_only_loopback(self):
        from tools.hermes_reader import only_loopback

        for event, args in (
            ("socket.connect", (None, ("93.184.216.34", 443))),
            ("socket.connect", (None, ("169.254.169.254", 80))),
            ("socket.sendto", (None, ("8.8.8.8", 53))),
            ("socket.getaddrinfo", ("metadata.google.internal", 80, 0, 0, 0)),
            ("socket.connect", (None, "/var/run/agent.sock")),
        ):
            with self.subTest(event, args=args), self.assertRaises(PermissionError):
                only_loopback(event, args)
        for event, args in (
            ("socket.connect", (None, ("127.0.0.1", 8000))),
            ("socket.getaddrinfo", ("localhost", 80, 0, 0, 0)),
            ("open", ("/etc/hosts", "r", 0)),
        ):
            self.assertIsNone(only_loopback(event, args))

    def test_old_level_constants_are_still_there(self):
        from src.creative_signal.workspace import REVIEW_LEVELS

        self.assertEqual({"easy", "advanced", "agentic"}, set(REVIEW_LEVELS))
        self.assertTrue(studio_cloud.ALLOW["agent-request"])
        self.assertTrue(callable(hermes_bridge.self_test))
