"""Acceptance of the private cloud worker, with storage, queue, identity and model all fictional.

Each test is a timeline over one bucket: deliveries, crashes and changes in the order in
which a real queue could produce them. What only a real deployment can show isn't here.
"""

from contextlib import contextmanager, redirect_stderr
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from threading import Lock
import time
import unittest
from unittest.mock import patch

from integrations.hosted import app, example, prepare
from integrations.hosted.google import authenticate
from src.creative_signal import (
    adviser,
    hermes_bridge,
    operations,
    studio_cloud,
    studio_read,
)
from src.creative_signal.contracts import ROOT

EVERY_WRITE = bool(os.environ.get("CSK_EVERY_LINE"))
MAIN_USD, BOTH_USD = 0.244, 0.404


class Gone(BaseException):
    """The container disappears. Nothing that handles ordinary errors may see it."""


class Objects(example.MemoryObjects):
    """A bucket that can lose one write, or save it and lose the reply."""

    writes = 0
    lose = None
    gone = False

    def cas(self, key, data, expected):
        if self.gone:  # A dead container writes nothing, in none of its threads.
            raise Gone
        self.writes += 1
        if self.lose and self.lose[0] == self.writes:
            if self.lose[1] == "after":
                super().cas(key, data, expected)
            if self.lose[2] == "gone":
                self.gone = True
                raise Gone
            raise app.Retry("Storage did not answer.")
        return super().cas(key, data, expected)


class Bucket(unittest.TestCase):
    advice = "hermes"
    metering = "ceiling"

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
        self.ahead, clock = 0, time.time
        self.enterContext(
            patch.object(time, "time", side_effect=lambda: clock() + self.ahead)
        )
        self.count = 0
        self.open()

    def open(self):
        """A new bucket with one approved pair."""
        self.count += 1
        place = self.base / str(self.count)
        place.mkdir()
        with patch.object(example, "MemoryObjects", Objects):
            self.site = example.site(place, advice=self.advice, metering=self.metering)
        self.store = self.site.store
        self.sent, self.during = [], {}
        self.site.fake_post = self.provider

    def provider(self, host, path, body, token, project):
        self.sent.append(
            dict(
                key=operations.digest([path, body]),
                advice=body.get("systemInstruction", {})
                .get("parts", [{}])[0]
                .get("text")
                == hermes_bridge.GUIDE,
            )
        )
        answer = example.synthetic(host, path, body, token, project)
        change = self.during.get(len(self.sent))
        return (change() if change else None) or answer

    def sent_once(self):
        keys = [x["key"] for x in self.sent]
        self.assertEqual(len(keys), len(set(keys)), "A request was sent twice.")
        return len(keys)

    def account(self):
        return json.loads(self.store.contents["account.json"][0])

    def held(self, name="pottery"):
        return self.account()["jobs"][name]["held"] / 1e6

    def add(self, name):
        """Another pair with words of its own, approved and waiting in the queue."""
        files = prepare.pair(
            *(ROOT / "examples/pair", "warm.png", "dry.png", name, self.site.binding),
            advice=self.advice,
        )
        for key, value in files.items():
            self.store.write(key, value)
        self.submit(name)

    def submit(self, name="pottery"):
        code = self.site.api.preview(name)["confirm"]
        return self.site.api.submit(name, code, True)

    def deliver(self, name="pottery"):
        """What the queue sees: an answer, or an error after which it comes back."""
        try:
            # A dead container can also show up as a broken local connection.
            with redirect_stderr(StringIO()):
                return self.site.worker.process(name)
        except (ValueError, app.Retry, Gone) as exc:
            return dict(state="retry", why=f"{type(exc).__name__}: {exc}")
        finally:
            self.store.gone = False

    def die(self):
        self.store.gone = True
        raise Gone

    def status(self, name="pottery"):
        return self.site.api.status(name)

    @contextmanager
    def other_container(self):
        """Its own lock and its own disk, over the same bucket.

        Every container uses the same path, so this one's files move aside meanwhile.
        """
        place = self.site.api.root
        aside = place.with_name("aside")
        place.rename(aside)
        try:
            with patch.object(app, "LOCAL", Lock()):
                yield
        finally:
            shutil.rmtree(place, ignore_errors=True)
            aside.rename(place)

    def stored(self, name="pottery"):
        """The finished review as the bucket holds it, read without the product."""
        place = self.base / "look.sqlite"
        place.write_bytes(self.store.contents[f"jobs/{name}.sqlite"][0])
        db = sqlite3.connect(place)
        try:
            return db.execute("SELECT state,artifact,result FROM tasks").fetchone()
        finally:
            db.close()
            place.unlink()


class Deliveries(Bucket):
    def test_the_same_message_twenty_times(self):
        self.assertEqual("retry", self.deliver()["state"])  # Before any approval.
        self.assertEqual([], self.sent)
        self.submit()
        first = self.deliver()
        self.assertEqual(("completed", "attached"), (first["state"], first["advice"]))
        kept = {k: v[1] for k, v in self.store.contents.items()}
        for turn in range(19):
            if turn % 2:
                self.assertEqual(first, self.deliver())
            else:
                with self.other_container():
                    self.assertEqual(first, self.deliver())
        self.assertEqual(12, self.sent_once())
        self.assertEqual(kept, {k: v[1] for k, v in self.store.contents.items()})

    def test_a_second_container_at_each_request(self):
        for n in (1, 5, 10, 11, 12):
            with self.subTest(request=n):
                self.open()
                self.submit()
                seen = []

                def twin():
                    with self.other_container():
                        seen.append(self.deliver()["state"])

                self.during = {n: twin}
                self.assertEqual("attached", self.deliver()["advice"])
                self.assertEqual(["retry"], seen)
                self.assertEqual(12, self.sent_once())

    def test_approved_twice_is_one_review(self):
        one = self.submit()
        self.assertEqual(one["run"], self.submit()["run"])
        self.assertEqual(2, len(self.site.outbox))
        for name in self.site.outbox:
            self.deliver(name)
        self.assertEqual(12, self.sent_once())
        self.assertAlmostEqual(BOTH_USD, self.held())


class Storage(Bucket):
    """The container or its storage fails at a write. Money and review must still agree."""

    def sweep(self, kind, how):
        self.open()
        self.submit()
        start = self.store.writes
        self.deliver()
        whole, review = self.store.writes - start, self.stored()[2]
        review = json.loads(review)["diversity"]
        picked = (
            range(1, whole + 1)
            if EVERY_WRITE
            else (1, 2, 3, 4, whole - 8, whole - 7, whole - 5, whole - 3, whole)
        )
        for k in picked:
            with self.subTest(write=k, kind=kind, reply=how):
                self.open()
                self.submit()
                self.add("next")
                self.store.lose = (self.store.writes + k, how, kind)
                self.deliver()
                self.store.lose = None
                self.ahead += operations.LEASE + 5
                last = [self.deliver() for _ in range(3)][-1]
                n = self.sent_once()
                self.assertLessEqual(n, 12)
                shown = self.status()
                ledger = {s["step"]: s["status"] for s in shown["steps"]}
                unclear = [s for s, v in ledger.items() if v == "in_doubt"]
                self.assertGreaterEqual(round(self.held(), 6), self.charged(ledger))
                # A review that isn't unclear itself is there, whatever the advice did.
                if not [s for s in unclear if not s.startswith("agent")]:
                    self.assertEqual("completed", last["state"])
                    self.assertEqual(review, shown["result"]["diversity"])
                    if not unclear:
                        self.assertEqual("attached", last["advice"])
                        self.assertEqual(12, n)
                    self.sent.clear()
                    self.assertEqual("completed", self.deliver("next")["state"])
                else:
                    self.assertEqual("reconcile", shown["state"])
                    self.assertEqual("retry", self.deliver("next")["state"])

    def charged(self, ledger):
        """The ceilings of everything that may have left, from the price file."""
        prices = json.loads((ROOT / "config/review-prices.json").read_text("utf8"))
        each = prices["ceilings_micro_usd"]
        return sum(each.get(s, each["embedding"]) for s in ledger) / 1e6

    def test_a_write_that_never_arrived(self):
        self.sweep("error", "before")

    def test_a_write_that_was_saved_without_an_answer(self):
        self.sweep("error", "after")

    def test_the_container_ends_right_after_a_write(self):
        self.sweep("gone", "after")


class Permission(Bucket):
    def test_who_may_call(self):
        api, worker = (
            ("dash@p.iam.gserviceaccount.com", "https://api.run.app"),
            (
                "task@p.iam.gserviceaccount.com",
                "https://worker.run.app",
            ),
        )
        good = dict(
            email=api[0],
            email_verified=True,
            aud=api[1],
            iss="https://accounts.google.com",
        )
        cases = {
            "right": (good, True),
            "the other service": (dict(good, email=worker[0]), False),
            "for the other address": (dict(good, aud=worker[1]), False),
            "not verified": (dict(good, email_verified="true"), False),
            "another issuer": (dict(good, iss="https://accounts.example"), False),
            "nobody": ({}, False),
        }
        for name, (claims, allowed) in cases.items():
            with self.subTest(name):
                seen = self.call(
                    "api",
                    self.site.api,
                    lambda raw: authenticate(raw, lambda *_: claims, api[1], api[0]),
                    "/health",
                    {},
                )
                self.assertEqual("200" if allowed else "403", seen[0][:3])
        for path in ("/work", "/", "/preview/", "/admin"):
            seen = self.call("api", self.site.api, lambda _: True, path, {})
            self.assertEqual("404", seen[0][:3])
        for path in ("/submit", "/resume", "/status", "/cancel", "/health"):
            seen = self.call("worker", self.site.worker, lambda _: True, path, {})
            self.assertEqual("404", seen[0][:3])
        self.assertEqual([], self.sent)

    def call(self, role, desk, allowed, path, body):
        raw, seen = json.dumps(body).encode(), []
        env = dict(
            REQUEST_METHOD="POST",
            PATH_INFO=path,
            CONTENT_TYPE="application/json",
            CONTENT_LENGTH=str(len(raw)),
            HTTP_AUTHORIZATION="Bearer x",
        )
        env["wsgi.input"] = BytesIO(raw)
        out = b"".join(
            app.endpoint(role, desk, allowed)(env, lambda s, h: seen.append(s))
        )
        return seen[0], out.decode()

    def test_errors_tell_nothing_private(self):
        self.submit()
        grant = json.loads(self.store.contents["grants/pottery.json"][0])
        self.store.write(
            "grants/pottery.json", json.dumps(dict(grant, files={})).encode()
        )
        for path, body in (
            ("/status", dict(intent="pottery")),
            ("/status", dict(intent="../account")),
            ("/preview", dict(intent="pottery", bucket="other")),
            ("/submit", dict(intent="pottery", confirm="x", allow_upload="yes")),
        ):
            with self.subTest(path, body=body):
                code, text = self.call("api", self.site.api, lambda _: True, path, body)
                self.assertEqual("400", code[:3])
                self.assertEqual({"error"}, set(json.loads(text)))
                for word in (str(self.base), "studio-example", "flask", "grants/"):
                    self.assertNotIn(word, text)
        self.assertEqual([], self.sent)

    def test_a_grant_from_another_bucket(self):
        mine = self.store
        self.open()
        theirs = self.store
        self.assertEqual(mine.contents.keys(), theirs.contents.keys())
        grant = json.loads(theirs.contents["grants/pottery.json"][0])
        theirs.write(
            "grants/pottery.json", json.dumps(dict(grant, profile="a" * 64)).encode()
        )
        with self.assertRaises(ValueError):
            self.site.api.preview("pottery")
        self.assertEqual({}, self.account()["jobs"])

    def test_a_second_region(self):
        """Neither a changed account nor one that was made for another region sends work."""
        state = self.account()
        state["profile"]["region"] = "eu"
        self.store.write("account.json", json.dumps(state).encode())
        with self.assertRaises(ValueError):
            self.site.api.preview("pottery")
        binding = operations.digest(state["profile"])
        for desk in (self.site.api, self.site.worker):
            desk.binding = binding
        grant = json.loads(self.store.contents["grants/pottery.json"][0])
        self.store.write(
            "grants/pottery.json", json.dumps(dict(grant, profile=binding)).encode()
        )
        with self.assertRaises(ValueError):
            self.submit()
        self.assertEqual("retry", self.deliver()["state"])
        self.assertEqual([], self.sent)

    def test_expired_at_each_point(self):
        end = self.account()["profile"]["expires"]
        self.now.return_value = end
        with self.assertRaises(ValueError):
            self.submit()
        for n in (0, 1, 10, 11, 12):
            with self.subTest(request=n):
                self.now.return_value = "2026-12-28T19:00:00+00:00"
                self.open()
                self.submit()

                def expire():
                    self.now.return_value = end

                self.during = {n: expire}
                if not n:
                    expire()
                self.deliver()
                self.deliver()
                self.assertEqual(n, self.sent_once())
                if n >= 10:
                    self.assertEqual("completed", self.stored()[0])
                    self.assertNotIn("active", self.account())

    def test_grant_withdrawn_at_each_request(self):
        for n in (1, 10, 11, 12):
            with self.subTest(request=n):
                self.open()
                self.submit()

                def withdraw():
                    self.store.write("grants/pottery.json", b"{}")

                self.during = {n: withdraw}
                self.deliver()
                self.deliver()
                self.assertEqual(n, self.sent_once())
                with self.assertRaises(ValueError):
                    self.status()
                self.assertEqual(n >= 10, self.stored()[0] == "completed")
                if (
                    n == 11
                ):  # The second advice request never left, so it costs nothing.
                    self.assertAlmostEqual(MAIN_USD + 0.08, self.held())

    def test_a_finished_review_never_blocks_the_next_one(self):
        """The container dies before the advice and then the grant goes. Others still wait."""
        self.submit()
        self.add("next")
        with patch.object(app.studio_run, "advise", side_effect=Gone):
            self.deliver()
        self.assertEqual("completed", self.stored()[0])
        self.store.write("grants/pottery.json", b"{}")
        self.ahead += operations.LEASE + 5
        self.deliver()
        self.sent.clear()
        found = self.deliver("next")
        self.assertEqual("completed", found["state"], found)

    def test_a_request_that_never_left_is_not_unclear(self):
        """The grant goes while one request is answered. The next one isn't even sent."""
        self.submit()
        self.add("next")
        self.during = {
            1: lambda: self.store.write("grants/pottery.json", b"{}") and None
        }
        self.deliver()
        self.assertEqual(1, self.sent_once())
        found = self.deliver("next")
        self.assertEqual("completed", found["state"], found)


class Cancel(Bucket):
    def test_before_during_and_after(self):
        for n in (1, 5, 10, 11, 12):
            with self.subTest(request=n):
                self.open()
                self.submit()
                seen = []

                def stop():
                    with self.other_container():
                        try:
                            self.site.api.cancel("pottery")
                        except app.Retry:
                            seen.append("wait")

                self.during = {n: stop}
                self.assertEqual("attached", self.deliver()["advice"])
                self.assertEqual(["wait"], seen)
                self.assertEqual(12, self.sent_once())
                with self.assertRaises(ValueError):
                    self.site.api.cancel("pottery")  # Nothing is left to stop.
                self.assertEqual("completed", self.status()["state"])
        self.open()
        self.submit()
        self.assertEqual("cancelled", self.site.api.cancel("pottery")["state"])
        self.deliver()
        self.assertEqual([], self.sent)
        self.assertEqual(0, self.held())

    def test_after_the_container_died(self):
        """An unclear request keeps its money after a cancel. A clean stop gives it back."""
        for n, state, free in ((5, "cancelled", False), (11, "completed", True)):
            with self.subTest(request=n):
                self.open()
                self.submit()
                self.add("next")
                self.during = {n: self.die}
                self.deliver()
                self.during = {}
                self.ahead += operations.LEASE + 5
                done = self.site.api.cancel("pottery")
                self.assertEqual(state, done["state"])
                self.assertAlmostEqual(BOTH_USD, self.held())
                self.deliver()
                self.assertEqual(n, self.sent_once())
                self.sent.clear()
                found = self.deliver("next")["state"]
                self.assertEqual("completed" if free else "retry", found)


class Recovery(Bucket):
    def test_an_update_with_a_full_queue(self):
        """One job waits, another has only its advice missing. Then both services change."""
        self.submit()
        self.add("second")
        with patch.object(app.studio_run, "advise", side_effect=Gone):
            self.deliver()
        before = self.stored()
        self.sent.clear()
        with patch.object(studio_read, "recipe", return_value="f" * 64):
            self.ahead += operations.LEASE + 5
            done = self.deliver()
            self.assertEqual("completed", done["state"])
            self.assertEqual("not_permitted", done["advice"])
            self.assertEqual("stale", self.deliver("second")["state"])
            self.assertEqual(0, self.held("second"))
            self.assertEqual([], self.sent)
            self.assertEqual(before, self.stored())
            self.assertIn("result", self.status())
            self.assertNotIn("active", self.account())
            self.assertAlmostEqual(MAIN_USD, self.held())

    def test_a_restored_copy_sends_nothing(self):
        """The whole bucket comes back from a copy. Restored objects get new generations."""
        self.submit()
        self.deliver()
        copy = {k: v[0] for k, v in self.store.contents.items()}
        for key, raw in copy.items():
            self.store.write(key, raw)
        for _ in range(3):
            self.deliver()
        self.assertEqual(12, self.sent_once())
        self.assertAlmostEqual(BOTH_USD, self.held())

    def test_a_restored_review_can_still_be_read(self):
        self.submit()
        self.deliver()
        for key, (raw, _) in list(self.store.contents.items()):
            self.store.write(key, raw)
        self.assertEqual("completed", self.status()["state"])

    def test_an_older_job_file_is_not_paid_again(self):
        """One job file comes back from before its work. The index knows that it finished."""
        self.submit()
        early = self.store.contents["jobs/pottery.sqlite"][0]
        self.deliver()
        self.assertEqual(
            self.account()["jobs"]["pottery"]["run"],
            self.account()["last_completed"]["run"],
        )
        self.store.write("jobs/pottery.sqlite", early)
        self.deliver()
        self.assertEqual(12, self.sent_once())

    def test_a_lost_job_file_is_not_started_again(self):
        self.submit()
        self.deliver()
        self.store.contents.pop("jobs/pottery.sqlite")
        for _ in range(2):
            try:
                self.deliver()
            except KeyError:
                pass
            try:
                self.submit()
            except (KeyError, ValueError, app.Retry):
                pass
        self.assertEqual(12, self.sent_once())

    def test_unclear_receipts(self):
        for n, state, advice, free in (
            (1, "reconcile", None, False),
            (10, "reconcile", None, False),
            (11, "completed", "reconcile", True),
            (12, "completed", "reconcile", True),
        ):
            with self.subTest(request=n):
                self.open()
                self.submit()
                self.add("next")

                def lost():
                    raise TimeoutError

                self.during = {n: lost}
                for _ in range(4):
                    done = self.deliver()
                    self.ahead += operations.LEASE + 5
                self.assertEqual(state, done["state"])
                if advice:
                    self.assertEqual(advice, done["advice"])
                self.assertEqual(n, self.sent_once())
                self.assertAlmostEqual(BOTH_USD, self.held())
                shown = self.status()
                self.assertFalse(shown["manual_resume"])
                with self.assertRaises((ValueError, KeyError)):
                    self.site.api.resume("pottery", "0" * 64, True)
                self.sent.clear()
                found = self.deliver("next")["state"]
                self.assertEqual("completed" if free else "retry", found)

    def test_a_refused_advice_request(self):
        """The provider says no before it works. Others go on and a person repeats it once."""
        self.submit()
        self.add("next")

        def full():
            raise operations.RateLimited(60)

        self.during = {11: full}
        self.assertEqual("failed", self.deliver()["advice"])
        self.assertAlmostEqual(MAIN_USD, self.held())
        self.deliver()
        self.assertEqual(11, len(self.sent))
        self.during = {}
        self.assertEqual("completed", self.deliver("next")["state"])
        early = self.status()["advice"]["confirm"]
        with self.assertRaises(ValueError):
            self.site.api.resume("pottery", early, True)
        self.ahead += 61
        code = self.status()["advice"]["confirm"]
        self.site.api.resume("pottery", code, True)
        self.assertAlmostEqual(BOTH_USD, self.held())
        with self.assertRaises(ValueError):
            self.site.api.resume("pottery", code, True)
        before = len(self.sent)
        self.assertEqual("attached", self.deliver()["advice"])
        self.assertEqual(before + 2, len(self.sent))


class OldBucket(Bucket):
    """A bucket, a grant and a queue from before the adviser existed."""

    advice = None

    def test_no_new_step_and_the_same_price(self):
        self.assertNotIn("adviser", self.account()["profile"])
        grant = json.loads(self.store.contents["grants/pottery.json"][0])
        self.assertNotIn("advice", grant)
        seen = self.site.api.preview("pottery")
        self.assertEqual(MAIN_USD, seen["limit_usd"])
        self.assertEqual(10, seen["maximum_calls"])
        self.submit()
        done = [self.deliver() for _ in range(3)][-1]
        self.assertEqual("completed", done["state"])
        self.assertNotIn("advice", done)
        self.assertEqual(10, self.sent_once())
        self.assertAlmostEqual(MAIN_USD, self.held())
        self.assertEqual("only_when_asked", self.site.api.health()["adviser"])


class Numbers(Bucket):
    metering = "verified"

    def test_index_ledger_and_provider_agree(self):
        """A single wrong sum here would let the bucket spend more than it was given."""
        usage = []
        real = self.provider

        def count(*args):
            answer = real(*args)
            n = len(self.sent)
            if "embedding" in answer:
                answer["usageMetadata"] = dict(totalTokenCount=300 + n)
                usage.append((300 + n, None))
            else:
                answer["usageMetadata"] = dict(
                    promptTokenCount=900 + n,
                    candidatesTokenCount=50 + n,
                    totalTokenCount=950 + 2 * n,
                )
                usage.append((900 + n, 50 + n))
            return answer

        self.site.fake_post = count
        self.submit()
        self.assertAlmostEqual(BOTH_USD, self.held())
        self.deliver()
        shown = self.status()
        got = [(t["input_tokens"], t["output_tokens"] or None) for t in shown["trace"]]
        self.assertEqual(usage, got)
        total = round(sum(t["settled_usd"] for t in shown["trace"]), 6)
        self.assertEqual(total, round(self.held(), 6))
        self.assertEqual(total, round(shown["reserved_usd"], 6))
        health = self.site.api.health()
        self.assertEqual(total, round(health["held_usd"], 6))
        self.assertEqual(shown["run"], health["last_advice"]["run"])

    def test_idle_service_asks_nobody(self):
        self.submit()
        self.deliver()
        before = len(self.sent)
        kept = {k: v[1] for k, v in self.store.contents.items()}
        with patch.object(adviser, "check", side_effect=AssertionError("woken")):
            for _ in range(200):
                self.site.api.health()
                self.ahead += 3600
            self.status()
            self.deliver()
        self.assertEqual(before, len(self.sent))
        self.assertEqual(kept, {k: v[1] for k, v in self.store.contents.items()})


if __name__ == "__main__":
    unittest.main()
