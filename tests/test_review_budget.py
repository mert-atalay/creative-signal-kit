"""Single-worker budget, evidence and interruption scenarios, with fictional amounts."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal import operations as op, studio_cloud as cloud


def usage(prompt=100, candidates=40, thoughts=10):
    return {
        "modelVersion": cloud.MODEL,
        "usageMetadata": {
            "promptTokenCount": prompt,
            "totalTokenCount": prompt + candidates + thoughts,
            "candidatesTokenCount": candidates,
            "thoughtsTokenCount": thoughts,
        },
    }


class Store:
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.clock = self.enterContext(
            patch.object(cloud, "now", return_value="2026-12-28T00:00:00+00:00")
        )
        self.settings = dict(
            project="sample-store",
            service_account="store-review",
            configuration="demo",
            region="us",
            dataset="sample",
            warehouse_configuration="demo",
            expires=cloud.VALID_UNTIL,
            cap=25000000,
            workspace="fictional",
        )

    def setup_store(self, policy=None):
        if policy:
            self.settings["metering"] = policy
        self.log = op.Ledger(self.home, self.settings)

    def enqueue(self, name="trial", limits=None):
        plan = dict(
            intent=name,
            advanced=True,
            limits=limits or {"opening": 55000, "reading": 55000},
        )
        return self.log.enqueue(plan, op.digest(plan))

    def attempt(self, run, lease, step="opening", response=None, model=cloud.MODEL):
        return self.log.effect(
            run,
            lease,
            step,
            {"request": step},
            lambda: response or usage(),
            before=lambda: None,
            meter_model=model,
        )

    def complete(self, run, lease):
        result = {"draft": True}
        self.log.advance(
            run, lease, "completed", artifact=op.digest(result), result=result
        )

    def budget(self, run=None):
        from src.creative_signal import settlement

        return settlement.summary(self.log, run)


class Core(Store, TestCase):
    def setUp(self):
        super().setUp()
        self.setup_store()
        self.r = self.enqueue()
        self.lease = self.log.claim(self.r)
        self.data = {
            "diversity": {"overall_diversity": "close_variation"},
            "ready": True,
        }

    def test_sealed_core_preserves_lock_and_survives_late_failure(self):
        self.assertIsNone(self.log.core(self.r))
        self.log.save_core(self.r, self.lease, self.data)
        self.log.save_core(self.r, self.lease, self.data)
        row = self.log.record(self.r)
        self.assertEqual("running", row["state"])
        self.assertEqual(self.lease, row["lease"])
        self.assertIsNone(row["result"])
        self.log.advance(self.r, self.lease, "failed")
        restored = op.Ledger(self.home)
        self.assertEqual(self.data, restored.core(self.r))
        owner = restored.claim(self.r, recover=True)
        self.assertEqual(self.data, restored.core(self.r))
        with self.assertRaises(ValueError):
            restored.save_core(self.r, self.lease, self.data)
        self.complete(self.r, owner)
        self.assertIsNone(restored.core(self.r))

    def test_withdrawn_core_never_returns(self):
        self.log.save_core(self.r, self.lease, self.data)
        self.log.revoke(self.r)
        self.assertIsNone(self.log.core(self.r))
        with self.assertRaises(ValueError):
            self.log.save_core(self.r, self.lease, self.data)
        self.assertIsNone(op.Ledger(self.home).core(self.r))

    def test_cancel_discards_pending_core(self):
        self.log.save_core(self.r, self.lease, self.data)
        self.log.cancel(self.r)
        self.assertIsNone(self.log.core(self.r))

    def test_invalid_lease_and_changed_result(self):
        with self.assertRaises(ValueError):
            self.log.save_core(self.r, "expired", self.data)
        self.log.save_core(self.r, self.lease, self.data)
        with self.assertRaises(ValueError):
            self.log.save_core(self.r, self.lease, dict(self.data, ready=False))
        self.assertEqual(self.data, self.log.core(self.r))

    def test_core_follows_uncertainty_without_reopening(self):
        self.log.save_core(self.r, self.lease, self.data)
        with self.assertRaises(TimeoutError):
            self.log.effect(
                self.r,
                self.lease,
                "reading",
                {},
                lambda: (_ for _ in ()).throw(TimeoutError()),
                before=lambda: None,
            )
        self.log.advance(self.r, self.lease, "failed")
        self.assertEqual("reconcile", self.log.status(self.r)["state"])
        self.assertEqual(self.data, self.log.core(self.r))
        self.assertFalse(self.log.pending()[0])


class Meter(Store, TestCase):
    def test_conservative_default_is_unchanged(self):
        self.setup_store()
        run = self.enqueue()
        lease = self.log.claim(run)
        self.attempt(run, lease)
        self.log.advance(run, lease, "failed")
        self.assertEqual(0.055, self.log.status(run)["reserved_usd"])
        self.assertEqual("ceiling", self.log.status()["metering"])

    def test_verified_meter_rounds_up_and_persists_through_revocation(self):
        self.setup_store("verified")
        run = self.enqueue()
        lease = self.log.claim(run)
        self.attempt(run, lease)
        self.log.advance(run, lease, "failed")
        # 100 * 1.65 + 50 * 8.25 = 577.5 micro-USD, never round down.
        self.assertEqual(0.000578, self.log.status(run)["reserved_usd"])
        self.log.revoke(run)
        self.assertEqual(0.000578, op.Ledger(self.home).status(run)["reserved_usd"])
        self.assertEqual(0.000578, self.budget()["estimated_usd"])

    def test_missing_invalid_or_incomplete_usage_stays_at_ceiling(self):
        self.setup_store("verified")
        for i, reply in enumerate(
            [
                {"other": True},
                {"usageMetadata": {}},
                usage() | {"modelVersion": "different"},
                usage() | {"usageMetadata": {"totalTokenCount": 20}},
                usage()
                | {"usageMetadata": {"totalTokenCount": 20, "promptTokenCount": True}},
                usage()
                | {
                    "usageMetadata": {
                        "totalTokenCount": 20,
                        "promptTokenCount": 10,
                        "candidatesTokenCount": 11,
                    }
                },
            ]
        ):
            r = self.enqueue("incomplete-" + str(i))
            lease = self.log.claim(r)
            self.attempt(r, lease, response=reply)
            self.log.advance(r, lease, "failed")
            self.assertEqual(0.055, self.log.status(r)["reserved_usd"])

    def test_full_agentic_plan_wont_exhaust_at_sixty_jobs_when_metered(self):
        self.setup_store("verified")
        limits = cloud.limits(self.settings, True, True, True)
        self.assertEqual(sum(limits.values()), 411000)
        for i in range(62):
            run = self.enqueue(f"review-{i}", limits)
            lease = self.log.claim(run)
            for name in limits:
                response, model = usage(), cloud.MODEL
                if name == "warehouse":
                    response, model = {"totalBytesBilled": "0"}, "warehouse"
                if name == "opinion":
                    response, model = {"usage": {"total_tokens": 500}}, cloud.DECISION
                if name.startswith(("left-", "right-")):
                    response, model = (
                        {"usageMetadata": {"totalTokenCount": 240}},
                        cloud.EMBED,
                    )
                self.attempt(run, lease, name, response, model)
            self.complete(run, lease)
        self.assertEqual(62, self.log.status()["count"])
        self.assertLess(self.log.status()["reserved_usd"], 2)
        self.assertEqual("verified", self.budget()["metering"])

    def test_validated_provider_receipt_reaches_budget(self):
        self.setup_store("verified")
        run = self.enqueue()
        lease = self.log.claim(run)
        if_not_cached = lambda: None
        transport = cloud.Cloud(self.log, run, lease, if_not_cached)
        with (
            patch.object(cloud, "post", return_value=usage()) as call,
            patch.object(cloud, "access", return_value=b"fiction"),
        ):
            transport.dispatch(
                "opening", {"generationConfig": {"maxOutputTokens": 50}}, cloud.MODEL
            )
            transport.dispatch(
                "opening", {"generationConfig": {"maxOutputTokens": 50}}, cloud.MODEL
            )
        call.assert_called_once()
        self.log.advance(run, lease, "failed")
        self.assertEqual(0.000578, self.log.status()["reserved_usd"])

    def test_competing_claims_cannot_spend_the_same_headroom(self):
        self.settings["cap"] = 110000
        self.setup_store("verified")

        def schedule(i):
            try:
                return bool(self.enqueue("job-" + str(i)))
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(1, sum(pool.map(schedule, [1, 2])))
        self.assertEqual(0, self.budget()["available_usd"])


class Reconciliation(Store, TestCase):
    def setUp(self):
        super().setUp()
        self.setup_store("verified")
        self.r = self.enqueue()
        self.lease = self.log.claim(self.r)
        self.request = {"call": "reader"}
        self.evidence = dict(
            run=self.r,
            step="opening",
            request=op.digest(self.request),
            source="provider_invoice",
            entry_sha256=op.digest("fictional receipt line"),
            currency="USD",
            outcome="billed",
            amount_microusd=901,
        )

    def unknown(self, close=True):
        with self.assertRaises(TimeoutError):
            self.log.effect(
                self.r,
                self.lease,
                "opening",
                self.request,
                lambda: (_ for _ in ()).throw(TimeoutError()),
                before=lambda: None,
            )
        if close:
            self.log.advance(self.r, self.lease, "failed")

    def settlement(self, evidence=None, confirm=None):
        from src.creative_signal import settlement

        return settlement.reconcile(
            self.log, self.r, evidence or self.evidence, confirm
        )

    def test_preview_confirmation_and_replay(self):
        self.unknown()
        budget = self.budget(self.r)
        self.assertEqual(budget["steps"][0]["request"], self.evidence["request"])
        pre = self.settlement()
        self.assertFalse(pre["saved"])
        self.assertEqual(0.11, self.budget()["reserved_usd"])
        with self.assertRaises(ValueError):
            self.settlement(dict(self.evidence, amount_microusd=902), pre["confirm"])
        hold = self.settlement(confirm=pre["confirm"])
        self.assertTrue(hold["saved"])
        self.assertEqual("reconciled", self.log.status(self.r)["state"])
        self.assertIsNone(self.log.record(self.r)["result"])
        with self.assertRaises(ValueError):
            self.log.claim(self.r, recover=True)
        self.assertNotIn(self.r, self.log.pending()[0])
        self.assertEqual(0.000901, self.budget()["confirmed_usd"])
        self.assertFalse(self.settlement(confirm=pre["confirm"])["saved"])
        with self.assertRaises(ValueError):
            self.settlement(dict(self.evidence, amount_microusd=902))

    def test_zero_requires_separate_outcome_and_scoped_source(self):
        self.unknown()
        for bad in [
            {"run": "job-elsewhere"},
            {"amount_microusd": -5},
            {"amount_microusd": 0},
            {"amount_microusd": False},
            {"amount_microusd": 1.0},
            {"currency": "CAD"},
            {"request": op.digest("unrelated")},
            {"step": "reading"},
            {"source": "guess"},
            {"outcome": "not_billed"},
            {"entry_sha256": " "},
            {"comments": "unreviewed"},
        ]:
            with self.assertRaises(ValueError):
                self.settlement(dict(self.evidence, **bad))
        zero = dict(self.evidence, outcome="not_billed", amount_microusd=0)
        self.settlement(zero, self.settlement(zero)["confirm"])
        self.assertEqual(0, self.budget()["reserved_usd"])
        self.assertFalse(self.log.status(self.r)["manual_resume"])

    def test_no_live_lease_or_stale_confirmation(self):
        self.unknown(close=False)
        with self.assertRaises(ValueError):
            self.settlement()
        with self.log.tx() as db:
            db.execute("UPDATE tasks SET until=0 WHERE run=?", (self.r,))
        conf = self.settlement()["confirm"]
        self.log.revoke(self.r)
        with self.assertRaises(ValueError):
            self.settlement(confirm=conf)
        self.settlement(confirm=self.settlement()["confirm"])
        self.assertEqual("stale", self.log.status(self.r)["state"])
        self.assertIn("withdrawn", self.log.status(self.r)["reason"])
        self.assertIsNone(self.log.core(self.r))

    def test_closed_stays_closed(self):
        self.unknown()
        self.log.close_cloud()
        self.settlement(confirm=self.settlement()["confirm"])
        self.assertTrue(self.log.status()["cloud_closed"])
        self.assertEqual(0, self.budget()["available_usd"])
        with self.assertRaises(ValueError):
            self.enqueue("another")

    def test_concurrent_confirmation_and_double_use(self):
        self.unknown()
        conf = self.settlement()["confirm"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(
                1,
                sum(pool.map(lambda _: self.settlement(confirm=conf)["saved"], [1, 2])),
            )
        self.r = self.enqueue("another")
        self.lease = self.log.claim(self.r)
        self.unknown()
        with self.assertRaises(ValueError):
            self.settlement(dict(self.evidence, run=self.r))

    def test_overage_is_retained_and_freezes_work(self):
        self.unknown()
        evidence = dict(self.evidence, amount_microusd=100000)
        pre = self.settlement(evidence)
        self.assertTrue(pre["closes_cloud"])
        self.settlement(evidence, pre["confirm"])
        self.assertEqual(0.1, self.budget()["reserved_usd"])
        self.assertTrue(self.log.status()["cloud_closed"])

    def test_receipt_cannot_be_reused_after_cancelled_late_response(self):
        def send():
            self.log.cancel(self.r)
            return usage()

        with self.assertRaises(ValueError):
            self.log.effect(
                self.r,
                self.lease,
                "opening",
                self.request,
                send,
                before=lambda: None,
                meter_model=cloud.MODEL,
            )
        with self.log.tx() as db:
            row = db.execute(
                "SELECT response,receipt FROM effects WHERE run=?", (self.r,)
            ).fetchone()
            self.assertIsNone(row["response"])
            self.assertIsNotNone(row["receipt"])
        self.assertEqual(0.000578, self.budget()["reserved_usd"])
        self.settlement(confirm=self.settlement()["confirm"])
        self.assertEqual("cancelled", self.log.status(self.r)["state"])
        self.assertEqual(0.000901, self.budget()["reserved_usd"])

    def test_settlement_that_overshoots_available_headroom_freezes(self):
        self.attempt(self.r, self.lease)
        self.log.advance(self.r, self.lease, "failed")
        self.enqueue("rest-of-cap", {"reading": self.settings["cap"] - 578})
        data = dict(
            self.evidence,
            request=op.digest({"request": "opening"}),
            amount_microusd=700,
        )
        proposal = self.settlement(data)
        self.assertTrue(proposal["closes_cloud"])
        self.settlement(data, proposal["confirm"])
        self.assertTrue(self.log.status()["cloud_closed"])

    def test_recovery_does_not_pay_again_for_a_verified_step(self):
        self.attempt(self.r, self.lease)
        self.log.advance(self.r, self.lease, "failed")
        self.enqueue("new-demand", {"reading": self.settings["cap"] - 55578})
        lease = self.log.claim(self.r, recover=True)
        self.assertTrue(lease)
        self.assertEqual(55578, self.log.status(self.r)["reserved_microusd"])

    def test_late_receipt_after_settlement_withdraws_headroom(self):
        def resolve_before_response():
            self.log.revoke(self.r)
            zero = dict(self.evidence, amount_microusd=0, outcome="not_billed")
            self.settlement(zero, self.settlement(zero)["confirm"])
            return usage()

        with self.assertRaises(ValueError):
            self.log.effect(
                self.r,
                self.lease,
                "opening",
                self.request,
                resolve_before_response,
                before=lambda: None,
            )
        budget = self.budget(self.r)
        self.assertTrue(budget["cloud_closed"])
        self.assertEqual("late_review", budget["steps"][0]["status"])
        self.assertEqual(0.055, budget["reserved_usd"])
        self.assertEqual("stale", self.log.status(self.r)["state"])
        with self.log.tx() as db:
            self.assertIsNone(db.execute("SELECT response FROM effects").fetchone()[0])

    def test_statement_is_bound_to_frozen_signed_core(self):
        data = {"review": "new trial"}
        self.log.save_core(self.r, self.lease, data)
        self.unknown()
        proposal = self.settlement()
        self.settlement(confirm=proposal["confirm"])
        self.assertEqual(data, self.log.core(self.r))
        with self.log.tx() as db:
            db.execute("UPDATE review_cores SET body=?", ('{"review":"altered"}',))
        with self.assertRaises(ValueError):
            self.log.core(self.r)

    def test_cli_reads_step_preview_and_receipt_after_revoke(self):
        import kit

        self.unknown()

        def ask(*args):
            return kit.execute(
                kit.parser().parse_args(
                    ["--workspace", str(self.home), "harness", *args]
                )
            )

        self.assertEqual(
            self.evidence["request"], ask("budget", self.r)["steps"][0]["request"]
        )
        path = self.home / "sample-line.json"
        path.write_text(op.encode(self.evidence))
        args = ["reconcile", self.r, "--evidence", str(path)]
        proposal = ask(*args)
        self.assertFalse(proposal["network"])
        applied = ask(*args, "--confirm", proposal["confirm"])
        self.assertTrue(applied["saved"])
        self.log.revoke(self.r)
        step = ask("budget", self.r)["steps"][0]
        self.assertEqual(applied["receipt"], step["billing_receipt"])
        self.assertEqual(self.evidence["entry_sha256"], step["entry_sha256"])
        self.assertEqual(0.000901, ask("budget")["reserved_usd"])

    def test_advice_cleanup(self):
        with self.log.tx() as db:
            db.execute(
                "CREATE TABLE advice_selections (run TEXT PRIMARY KEY,answer TEXT)"
            )
            db.execute("INSERT INTO advice_selections VALUES(?,?)", (self.r, "fiction"))
        self.log.revoke(self.r)
        with self.log.tx() as db:
            self.assertEqual(
                0, db.execute("SELECT count(*) FROM advice_selections").fetchone()[0]
            )

    def test_unknown_reply_keeps_every_step_until_evidence(self):
        self.attempt(self.r, self.lease, "reading")
        self.unknown()
        self.assertEqual(0.11, self.budget()["reserved_usd"])
        self.assertEqual(1, self.budget()["unresolved"])
        self.settlement(confirm=self.settlement()["confirm"])
        charge = self.budget()
        self.assertEqual(0, charge["unresolved"])
        self.assertEqual(0.001479, charge["reserved_usd"])

    def test_cli_policy_is_explicit(self):
        import kit
        from src.creative_signal.onboard import onboard
        from src.creative_signal.contracts import ROOT, read

        where = self.home / "fresh"
        onboard(where, read(ROOT / "examples/onboarding.json"))

        def ask(*args):
            return kit.execute(
                kit.parser().parse_args(["--workspace", str(where), "harness", *args])
            )

        with self.assertRaises(ValueError):
            ask("init", "--metering", "verified")
        answer = ask(
            "init",
            "--metering",
            "verified",
            "--project",
            "fictional-review",
            "--service-account",
            "sample-reader",
            "--configuration",
            "fictional",
            "--limit-usd",
            "1",
        )
        self.assertEqual("verified", answer["metering"])
        self.assertEqual("verified", ask("budget")["metering"])
