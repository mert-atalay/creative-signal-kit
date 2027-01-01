"""All fixtures are local and fictional. No real provider transport."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import kit
from integrations.hosted.example import synthetic
from src.creative_signal import (
    operations,
    studio_cloud,
    studio_read,
    creative_pair,
    workspace,
)
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.fact_store import FactStore, single
from src.creative_signal.operations import digest


class Storage(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.d / "store"
        self.key = digest("fictional sample")
        self.store = FactStore(self.path)

    def test_reopen_conflict_and_bad_input(self):
        data = {"tags": ["flask"], "score": 0.8}
        self.assertIsNone(self.store.get(self.key))
        self.assertTrue(self.store.put(self.key, data))
        self.assertFalse(self.store.put(self.key, data))
        with self.assertRaises(ValueError):
            self.store.put(self.key, {"tags": ["bottle"]})
        with self.assertRaises(ValueError):
            self.store.get("../other")
        self.assertEqual(FactStore(self.path).get(self.key), data)
        self.assertIsNone(FactStore(self.d / "other").get(self.key))

    @unittest.skipUnless(sys.platform == "darwin", "macOS temporary directories")
    def test_mac_temporary_aliases_share_one_store(self):
        for base in ("/tmp", "/var/tmp"):
            with self.subTest(base=base), tempfile.TemporaryDirectory(dir=base) as d:
                root = Path(base) / Path(d).name / "store"
                store = FactStore(root)
                store.put(self.key, ["sample"])
                canonical = FactStore(root.resolve())
                self.assertEqual(store.path, canonical.path)
                self.assertEqual(store.binding, canonical.binding)
                self.assertEqual(canonical.get(self.key), ["sample"])
                self.assertFalse(FactStore(root).put(self.key, ["sample"]))

    def test_links_cannot_redirect_creation_or_reads(self):
        alias = self.d / "shortcut"
        other = self.d / "other"
        other.mkdir(mode=0o700)
        try:
            alias.symlink_to(self.path, target_is_directory=True)
            (other / "facts.sqlite").symlink_to(self.store.path)
        except OSError:
            self.skipTest("Cannot create symbolic links.")
        self.store.put(self.key, ["original"])
        for place in (alias, alias / "child", other):
            with self.subTest(place=place), self.assertRaises(ValueError):
                FactStore(place)
        self.assertFalse((self.path / "child").exists())
        self.assertEqual(self.store.get(self.key), ["original"])

    def test_two_writers(self):
        with ThreadPoolExecutor(4) as pool:
            entries = list(
                pool.map(
                    lambda _: FactStore(self.path).put(self.key, ["opaque"]), range(4)
                )
            )
        self.assertEqual(sum(entries), 1)

    def test_copy_and_corruption(self):
        self.store.put(self.key, {"a": 1})
        other = self.d / "copy"
        shutil.copytree(self.path, other)
        with self.assertRaises(ValueError):
            FactStore(other).get(self.key)
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("UPDATE facts SET payload='{}'")
        with self.assertRaises(ValueError):
            self.store.get(self.key)
        with self.assertRaises(ValueError):
            self.store.put(self.key, {"a": 1})


class LedgerCache(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.src = self.tmp / "fiction"
        shutil.copytree(ROOT / "examples/pair", self.src)
        self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T01:00:00+00:00")
        )
        self.enterContext(patch.object(studio_cloud, "access", return_value=b"fiction"))
        self.post = self.enterContext(
            patch.object(studio_cloud, "post", side_effect=synthetic)
        )
        self.new_workspace("example")

    def new_workspace(self, name, metering="ceiling"):
        self.w = self.tmp / name
        onboard(self.w, read(ROOT / "examples/onboarding.json"))
        self.call(
            "init",
            "--adviser",
            "none",
            "--project",
            "studio-example",
            "--configuration",
            "fiction",
            "--service-account",
            "review-worker",
            "--limit-usd",
            "10",
            "--metering",
            metering,
        )
        self.log = operations.Ledger(self.w)

    def args(self, *args):
        return kit.parser().parse_args(["--workspace", str(self.w), "harness", *args])

    def call(self, *args):
        return kit.execute(self.args(*args))

    def options(self, intent, reverse=False):
        names = ["warm.png", "dry.png"]
        return [
            str(self.src),
            *(names[::-1] if reverse else names),
            "--intent",
            intent,
            "--permission",
            "yes",
            "--advanced",
        ]

    def start(self, intent, reverse=False):
        plan = studio_read.plan_for(
            self.log, self.args("preview", *self.options(intent, reverse))
        )
        run = self.log.enqueue(plan, digest(plan))
        lease = self.log.claim(run)

        def before():
            return studio_read.scope_view(self.log, plan)

        job, rows = before()
        cloud = studio_cloud.Cloud(self.log, run, lease, before)
        side = "right" if reverse else "left"
        part = creative_pair.request(plan["folder"], job, rows, "gemini", None)[
            "contents"
        ][0]["parts"]
        tax = workspace.load_workspace(self.w)[1]
        body = studio_read.label_body(tax, part[2:] if reverse else part[:2])
        return cloud, side, body

    def finish(self, call):
        value = single(*call)
        cloud = call[0]
        self.log.advance(
            cloud.r, cloud.lease, "completed", artifact=digest(value), result=value
        )
        return value

    def test_reverse_reuse_and_billing(self):
        first = self.start("winter")
        value = self.finish(first)
        charged = self.log.status()["reserved_usd"]
        self.assertGreater(charged, 0)
        second = self.start("spring", True)
        self.assertEqual(single(*second), value)
        self.assertEqual(self.finish(second), value)
        self.assertEqual(self.log.status()["reserved_usd"], charged)
        self.assertEqual(self.post.call_count, 1)
        with self.log.tx() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM effects").fetchone()[0], 1
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM single_facts").fetchone()[0], 2
            )

    def test_own_retry_preserves_receipt_and_pinned_hit_respects_revocation(self):
        first = self.start("one")
        value = single(*first)
        self.assertEqual(self.finish(first), value)
        second = self.start("two")
        self.assertEqual(single(*second), value)
        self.log.revoke(first[0].r)
        with self.assertRaises(ValueError):
            single(*second)
        self.assertEqual(self.post.call_count, 1)
        self.finish(self.start("three"))
        self.assertEqual(self.post.call_count, 2)

    def test_policy_copy_revision_model_and_workspace(self):
        self.finish(self.start("one"))
        call = self.start("two")
        call[2]["systemInstruction"]["parts"][0]["text"] += " New vocabulary."
        self.finish(call)
        self.new_workspace("separate")
        self.finish(self.start("three"))
        initial = self.start("four")
        path = self.src / "copy.csv"
        path.write_text(path.read_text().replace("Still hot", "Very hot"))
        with self.assertRaises(ValueError):
            single(*initial)
        self.finish(self.start("five"))
        self.assertEqual(self.post.call_count, 4)

    def test_tampered_single_receipt(self):
        self.finish(self.start("one"))
        with self.log.tx() as db:
            db.execute("UPDATE effects SET response='{}'")
        with self.assertRaisesRegex(ValueError, "receipt"):
            single(*self.start("two"))
        self.assertEqual(self.post.call_count, 1)

    def test_real_label_and_ordinary_harness(self):
        for n in ("first", "next"):
            args = self.options(n, n == "next")
            p = self.call("preview", *args)
            job = self.call(
                "enqueue", *args, "--confirm", p["confirm"], "--allow-upload"
            )
            result = self.call("resume", job["run"], "--allow-upload")
            self.assertEqual(result["state"], "completed")
        with self.log.tx() as db:
            effects = [
                r["step"]
                for r in db.execute("SELECT * FROM effects WHERE run=?", (job["run"],))
            ]
            self.assertIn("reading", effects)
            self.assertIn("opening", effects)
            self.assertNotIn("label-left", effects)
            self.assertNotIn("label-right", effects)

    def test_active_read_does_not_spend_twice(self):
        first = self.start("one")
        second = self.start("two")
        single(*first)
        with self.assertRaisesRegex(ValueError, "Another task"):
            single(*second)
        self.finish(first)
        self.finish(second)
        self.assertEqual(self.post.call_count, 1)

    def test_missing_permission_row_blocks_reuse(self):
        self.finish(self.start("original"))
        pending = self.start("repeat")
        path = self.src / "copy.csv"
        header, first, second = path.read_text().splitlines()
        path.write_text(
            "\n".join([header + ",permission", first + ",no", second + ",yes"])
        )
        with self.assertRaises(ValueError):
            single(*pending)
        self.assertEqual(self.post.call_count, 1)

    def test_unverified_anchor_is_not_promoted_and_replay_is_metered(self):
        tax_path = self.w / "taxonomy.json"
        tax = read(tax_path)
        for name in studio_read.AXES:
            tax["axes"].setdefault(name, ["example"])
        tax_path.write_text(operations.encode(tax))
        for n in ("one", "two"):
            args = self.options(n, n == "two") + ["--evidence-first"]
            p = self.call("preview", *args)
            self.assertTrue(p["evidence_first"])
            self.assertEqual(p["maximum_calls"], 12)
            job = self.call(
                "enqueue", *args, "--confirm", p["confirm"], "--allow-upload"
            )
            result = self.call("resume", job["run"], "--allow-upload")
            self.assertEqual(result["state"], "completed")
            self.assertEqual(result["result"]["assessment"]["promise"], "unclear")
            self.assertEqual(len(result["result"]["labels"]["left"]["tags"]), 12)
            self.assertFalse(result["result"]["labels"]["left"]["source_matched"])
            self.assertEqual(len(result["steps"]), 12 if n == "one" else 8)
            if n == "two":
                self.assertEqual(
                    {
                        e["what"]
                        for e in result["events"]
                        if e["what"].startswith("reused ")
                    },
                    {
                        "reused first-left",
                        "reused first-right",
                        "reused label-left",
                        "reused label-right",
                    },
                )
        self.assertEqual(self.post.call_count, 20)
        seen = self.post.call_args_list
        for i in (0, 1):
            self.assertEqual(len(seen[i].args[2]["contents"][0]["parts"]), 1)
            self.assertEqual(
                set(seen[i].args[2]["contents"][0]["parts"][0]), {"inlineData"}
            )
        self.assertNotIn("Still hot", str(seen[2].args[2]["contents"]))
        self.assertNotIn("Keep the map", str(seen[2].args[2]["contents"]))

    def test_hosted_evidence_first_isolated_per_grant(self):
        from integrations.hosted import example, prepare

        site = example.site(self.tmp / "hosted", metering="verified")
        for count, intent in enumerate(("a", "b"), 1):
            files = prepare.pair(
                self.src,
                "warm.png",
                "dry.png",
                intent,
                site.binding,
                evidence_first=True,
            )
            for name, content in files.items():
                site.store.write(name, content)
            preview = site.api.preview(intent)
            self.assertTrue(preview["evidence_first"])
            self.assertEqual(preview["maximum_calls"], 12)
            site.api.submit(intent, preview["confirm"], True)
            first = site.worker.process(intent)
            self.assertEqual(first["state"], "completed")
            self.assertEqual(site.worker.process(intent), first)
            self.assertEqual(len(site.posts), 12 * count)
            self.assertEqual(
                site.api.status(intent)["result"]["assessment"]["promise"], "unclear"
            )
        self.post.assert_not_called()

    def test_verified_label_replay_keeps_opening_and_invoice_separate(self):
        self.new_workspace("metered", "verified")

        def anchored(*args):
            reply = synthetic(*args)
            body = args[2]
            props = (
                body.get("generationConfig", {})
                .get("responseJsonSchema", {})
                .get("properties", {})
            )
            if "source" in props:
                prefix, copy = body["contents"][0]["parts"][0]["text"].split(" ", 1)
                self.assertEqual(prefix, "ad")
                line = operations.decode(copy)["headline"]
                answer = studio_cloud.json_answer(reply)
                answer.update(source="headline", quote=line, gain=line)
                reply["candidates"][0]["content"]["parts"] = [
                    {"text": operations.encode(answer)}
                ]
            return reply

        self.post.side_effect = anchored
        bills = []
        for n in ("one", "two"):
            args = self.options(n, n == "two") + ["--evidence-first"]
            preview = self.call("preview", *args)
            run = self.call(
                "enqueue", *args, "--confirm", preview["confirm"], "--allow-upload"
            )["run"]
            result = self.call("resume", run, "--allow-upload")["result"]
            self.assertEqual(result["assessment"]["promise"], "different")
            self.assertEqual(result["diversity"]["overall_diversity"], "visual_refresh")
            self.assertTrue(all(v["source_matched"] for v in result["labels"].values()))
            bill = self.call("budget", run)
            self.assertEqual(bill["held_usd"], 0)
            self.assertEqual(bill["confirmed_usd"], 0)
            self.assertEqual(bill["estimated_usd"], bill["reserved_usd"])
            bills.append(bill)
        self.assertLess(bills[1]["estimated_usd"], bills[0]["estimated_usd"])
        self.assertEqual(self.post.call_count, 20)

    def test_role_swap_has_no_effect_on_original_receipt(self):
        first = self.start("winter")
        self.finish(first)
        second = self.start("spring", True)
        self.finish(second)
        with self.log.tx() as db:
            source = db.execute(
                "SELECT origin,source FROM single_facts WHERE run=?", (second[0].r,)
            ).fetchone()
            self.assertEqual(tuple(source), (first[0].r, "label-left"))
            db.execute("UPDATE single_facts SET seal='wrong' WHERE origin=run")
        with self.assertRaisesRegex(ValueError, "reference"):
            single(*self.start("summer"))
        self.assertEqual(self.post.call_count, 1)

    def _enrolled(self, name, scope="unknown"):
        args = self.options(name) + ["--scope", scope, "--evidence-first"]
        p = self.call("preview", *args)
        return self.call("enqueue", *args, "--confirm", p["confirm"], "--allow-upload")[
            "run"
        ]

    def _done(self, name, scope="unknown"):
        run = self._enrolled(name, scope)
        result = self.call("resume", run, "--allow-upload")
        self.assertEqual(result["state"], "completed")
        return run

    def test_revoke_origin_hides_consumers_and_board_after_reopen(self):
        a = self._done("origin")
        b = self._done("consumer")
        self.assertEqual(self.post.call_count, 20)
        self.assertIn("result", self.call("status", b))
        page = Path(self.call("board")["file"])
        self.assertIn("data:image/png", page.read_text())
        self.call("revoke", a)
        self.assertFalse(page.exists())
        view = self.call("status", b)
        self.assertEqual(view["state"], "stale")
        self.assertNotIn("result", view)
        self.assertEqual(
            set(j["state"] for j in self.call("status")["jobs"]), {"stale"}
        )
        self.call("board")
        self.assertNotIn("data:image/png", page.read_text())
        self.assertEqual(self.post.call_count, 20)

    def test_origin_changes_after_reuse_in_another_folder(self):
        self._done("origin")
        orig = self.src
        self.src = shutil.copytree(orig, self.tmp / "next")
        b = self._done("consumer")
        self.assertEqual(self.post.call_count, 20)
        (orig / "warm.png").unlink()
        self.assertEqual(self.call("status", b)["state"], "stale")
        self.assertNotIn("result", self.call("status", b))

    def test_revocation_at_completion_holds_consumer(self):
        a = self._done("origin")
        b = self._enrolled("consumer")
        advance = operations.Ledger.advance

        def revoke(log, r, lease, state, *args, **kwargs):
            if r == b and state == "completed":
                log.revoke(a)
            return advance(log, r, lease, state, *args, **kwargs)

        with (
            patch.object(operations.Ledger, "advance", revoke),
            self.assertRaises(ValueError),
        ):
            self.call("resume", b, "--allow-upload")
        self.assertNotEqual(self.log.record(b)["state"], "completed")
        self.assertIsNone(self.log.record(b)["result"])
        self.assertNotIn("result", self.call("status", b))

    def _copy_pair(self, name, changes):
        self.src = shutil.copytree(self.src, self.tmp / name)
        path = self.src / "copy.csv"
        text = path.read_text()
        for old, new in changes:
            self.assertIn(old, text)
            text = text.replace(old, new)
        path.write_text(text)

    def test_transitive_fact_withdrawal_and_new_grant(self):
        a = self._done("one")
        self._copy_pair("two", [("Keep the map dry", "Keep the case dry")])
        b = self._done("two")
        self._copy_pair("three", [("Still hot", "Still warm")])
        c = self._done("three")
        self.assertEqual(self.post.call_count, 12 + 10 + 10)
        self.assertIn("result", self.call("status", c))
        self.call("revoke", a)
        for run in (b, c):
            view = self.call("status", run)
            self.assertEqual(view["state"], "stale")
            self.assertNotIn("result", view)
        d = self._done("four")
        self.assertEqual(self.post.call_count, 12 + 10 + 10 + 12)
        self.assertIn("result", self.call("status", d))

    def test_reused_evidence_blocks_existing_peer_and_future_selection(self):
        a = self._done("one", "overlap")
        b = self._done("two", "overlap")
        self._copy_pair(
            "three",
            [("Keep the map dry", "Keep the case dry"), ("Still hot", "Still warm")],
        )
        c = self._done("three", "overlap")
        old = operations.decode(self.log.record(c)["plan"])
        self.assertEqual({ref["run"] for ref in old["history"]}, {b})
        self.call("revoke", a)
        with self.assertRaises(ValueError):
            studio_read.past_vectors(self.log, old)
        self.assertEqual(self.call("status", c)["state"], "stale")
        self._copy_pair("four", [("Still warm", "Drink warm tea")])
        d = self._done("four", "overlap")
        self.assertEqual(operations.decode(self.log.record(d)["plan"])["history"], [])

    def test_missing_link_cannot_silently_unpin_a_completed_task(self):
        self._done("one")
        b = self._done("two")
        with self.log.tx() as db:
            db.execute(
                "DELETE FROM single_facts WHERE run=? AND step='label-right'", (b,)
            )
        self.assertEqual(self.call("status", b)["state"], "stale")
        self.assertNotIn("result", self.call("status", b))

    def test_changed_source_right_before_commit_is_held(self):
        self._done("one")
        source = self.src
        self._copy_pair("two", [])
        b = self._enrolled("two")
        advance = operations.Ledger.advance

        def change(log, r, lease, state, *args, **kwargs):
            if state == "completed":
                (source / "warm.png").unlink()
            return advance(log, r, lease, state, *args, **kwargs)

        with (
            patch.object(operations.Ledger, "advance", change),
            self.assertRaises(ValueError),
        ):
            self.call("resume", b, "--allow-upload")
        self.assertIsNone(self.log.record(b)["result"])
        self.assertNotIn("result", self.call("status", b))
