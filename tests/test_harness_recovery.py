"""Checks for explicit, budget-preserving local recovery. All effects are fictional."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from src.creative_signal.operations import Ledger, digest


class Recovery(TestCase):
    def setUp(self):
        self.ws = Path(self.enterContext(TemporaryDirectory()))
        self.log = Ledger(self.ws, {"cap": 100})

    def task(self, name="test", **limits):
        plan = dict(intent=name, limits=limits or {"a": 40, "b": 60})
        return self.log.enqueue(plan, digest(plan))

    def test_cancel_before_any_request(self):
        run = self.task()
        self.log.cancel(run)
        self.assertEqual(self.log.status()["reserved_usd"], 0)
        self.assertNotEqual(run, self.task("another"))

    def test_cancel_after_one_request(self):
        run = self.task()
        lease = self.log.claim(run)
        self.log.effect(run, lease, "a", {}, lambda: {"ok": True}, before=lambda: None)
        self.log.cancel(run)
        self.assertEqual(self.log.status()["reserved_usd"], 0.00004)
        with self.assertRaises(ValueError):
            self.task("large", q=61)
        self.task("fits", q=60)

    def test_explicit_only_cached_recovery(self):
        run = self.task()
        lease = self.log.claim(run)
        self.log.effect(
            run, lease, "a", {}, lambda: {"version": 1}, before=lambda: None
        )
        self.log.advance(run, lease, "failed", "Local disk problem")
        log = Ledger(self.ws)
        self.assertEqual(log.status(run)["reserved_usd"], 0.00004)
        self.assertFalse(log.status(run)["may_resume"])
        with self.assertRaises(ValueError):
            log.claim(run)
        new = log.claim(run, recover=True)
        self.assertEqual(log.status(run)["reserved_usd"], 0.0001)
        r = log.effect(
            run,
            new,
            "a",
            {},
            lambda: self.fail("repeated"),
            before=lambda: self.fail("repeated"),
        )
        self.assertEqual(r, {"version": 1})
        with self.assertRaises(ValueError):
            log.effect(
                run,
                new,
                "a",
                {"changed": 1},
                lambda: self.fail("changed repeat"),
                before=lambda: None,
            )
        self.assertTrue(
            log.effect(run, new, "b", {"new": 1}, lambda: True, before=lambda: None)
        )
        log.advance(run, new, "completed", artifact=digest(r), result=r)
        self.assertEqual(log.status(run)["state"], "completed")

    def test_resume_needs_remaining_funds(self):
        run = self.task()
        lease = self.log.claim(run)
        self.log.advance(run, lease, "failed")
        self.task("another", a=5)
        with self.assertRaises(ValueError):
            self.log.claim(run, recover=True)
        self.assertEqual(self.log.status(run)["state"], "failed")

    def test_uncertain_replies_never_released(self):
        run = self.task()
        lease = self.log.claim(run)

        def fail():
            raise TimeoutError()

        with self.assertRaises(TimeoutError):
            self.log.effect(run, lease, "a", {}, fail, before=lambda: None)
        self.log.advance(run, lease, "failed")
        self.assertEqual(self.log.status(run)["state"], "reconcile")
        with self.assertRaises(ValueError):
            self.log.claim(run, recover=True)
        self.log.cancel(run)
        self.assertEqual(self.log.status(run)["reserved_usd"], 0.0001)
