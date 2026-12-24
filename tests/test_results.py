"""Leads and purchases: one result, one counting rule, and no guessed zeros."""

import csv
import json
import re
from decimal import Decimal
from unittest.mock import patch

import ads_folder as made
import fake_meta as fake
from page_numbers import view_of
from src.creative_signal.contracts import read
from test_load_ads_again import Again

LEAD, WEBSITE = "lead", "offsite_conversion.fb_pixel_lead"
BUY = "omni_purchase"


class Results(Again):
    def setUp(self):
        super().setUp()
        self.meta.ads = {fake.ad_id(n): fake.ad(n) for n in (1, 2, 3)}
        # Ad 1 has 2 leads on even days, ad 2 has 1 on the 5th, and ad 3 has none.
        self.meta.actions = {
            LEAD: lambda n, d: (
                3 * (n == 1 and d.day % 2 == 0) + (n == 2 and d.day == 5)
            ),
            WEBSITE: lambda n, d: (
                2 * (n == 1 and d.day % 2 == 0) + (n == 2 and d.day == 5)
            ),
            "link_click": lambda n, d: 9,
        }

    def ask(self, *words, day="2026-10-31"):
        return self.on(day, *words, save=False)

    def save(self, *words, day="2026-10-31"):
        return self.on(day, *words)

    def page(self):
        raw = (self.work / "ads/index.html").read_text(encoding="utf8")
        return raw.split('id="data">', 1)[1].split("</script>", 1)[0]

    def found(self, n):
        """How many results an ad has on the page, and what one cost."""
        row = view_of(self.page())["each"][f"ad-{n:03d}"]
        return row["results"], row["each"]

    def board(self):
        text = (self.work / "ads/board.html").read_text(encoding="utf8")
        found = re.search(r'<script[^>]*id="snapshot"[^>]*>(.*?)</script>', text, re.S)
        return json.loads(found[1])


class Choose(Results):
    def test_it_asks_once_which_result_counts(self):
        step = self.ask()
        self.assertEqual(step["step"], "pick_result")
        self.assertEqual(
            step["results"],
            [
                {"name": "Leads, website and Meta together", "total": 46},
                {"name": "Website leads", "total": 31},
            ],
        )
        self.assertIn("7-day click", step["say"])
        self.assertIn("--result", step["then"])
        self.assertFalse((self.ads / "results.csv").exists())
        self.save("--result", "website leads")
        self.assertEqual(self.ask(day="2026-11-02")["step"], "check")

    def test_none_is_an_answer_too(self):
        look = self.save("--result", "none")
        self.assertEqual(look["step"], "check")
        self.assertNotIn("leads", look["say"].lower())
        self.assertEqual(self.ask(day="2026-11-02")["step"], "check")
        self.assertNotIn("Results (", (self.ads / "results.csv").read_text())

    def test_an_unknown_name_shows_the_list_again(self):
        self.assertEqual(self.ask("--result", "Sales")["step"], "pick_result")
        self.save("--result", "Website leads")
        self.assertEqual(self.ask("--result", "list")["step"], "pick_result")
        self.assertEqual(self.ask()["step"], "nothing_new")

    def test_an_account_without_results_gets_no_question(self):
        self.meta.actions = {"link_click": lambda n, d: 9}
        look = self.ask()
        self.assertEqual(look["step"], "check")
        self.assertIn("no leads or purchases", " ".join(look["check"]))

    def test_a_result_that_only_counts_views_is_not_offered(self):
        self.meta.views = {WEBSITE}
        names = [r["name"] for r in self.ask()["results"]]
        self.assertEqual(names, ["Leads, website and Meta together"])

    def test_your_own_conversions_have_their_own_names(self):
        self.meta.actions = {
            "offsite_conversion.custom.7001": lambda n, d: 1,
            "offsite_conversion.custom.7002": lambda n, d: 1,
            "offsite_conversion.fb_pixel_custom.TourBooked": lambda n, d: 1,
            BUY: lambda n, d: 1,
        }
        self.meta.names = {
            "7001": "Booked a tour, spring",
            "7002": "Booked a tour, spring",
        }
        names = [r["name"] for r in self.ask()["results"]]
        self.assertEqual(names[0], "Purchases, all kinds")
        self.assertIn("TourBooked", " ".join(names))
        self.assertEqual(len(set(names)), 4)
        self.assertEqual(sum(n.startswith("Booked a tour") for n in names), 2)
        self.meta.fail = {"customconversions": (403, 200)}
        self.assertEqual(self.ask()["step"], "pick_result")
        look = self.save("--result", names[-1])
        self.assertEqual(look["step"], "check")

    def test_another_account_gets_its_own_question(self):
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))
        self.ask("--account", "Kilnleaf Studio", "--result", "Website leads")
        step = self.ask("--account", "Second Studio")
        self.assertEqual(step["step"], "pick_result")

    def test_the_account_is_kept_while_it_asks_for_the_result(self):
        self.meta.accounts.append(self.meta.account(2, "Second Studio"))
        self.assertEqual(self.ask("--account", "Second Studio")["step"], "pick_result")
        look = self.ask("--result", "Website leads")
        self.assertEqual(look["step"], "check")
        self.assertIn("Second Studio", look["say"])


class Count(Results):
    def test_only_the_click_window_of_one_type_counts(self):
        look = self.save("--result", "Website leads")
        self.assertEqual(look["results"]["results"], 31)
        self.assertIn("31 Website leads (7-day click)", look["say"])
        for _, _, target, _ in self.meta.requests:
            if "actions" in target:
                self.assertIn("7d_click", target)
                self.assertNotIn("7d_view", target)
        rows = self.rows("results.csv")
        total = sum(int(r["Results (Website leads, 7-day click)"] or 0) for r in rows)
        self.assertEqual(total, 31)

    def test_the_account_total_proves_the_zeros_of_an_ad_without_leads(self):
        self.save("--result", "Website leads")
        self.assertEqual({d["leads"] for d in self.record(3)["days"].values()}, {0})
        self.assertEqual({d["leads"] for d in self.record(1)["days"].values()}, {0, 2})

    def test_a_zero_nobody_can_prove_stays_empty(self):
        self.meta.unlisted = {WEBSITE: 4}
        look = self.save("--result", "Website leads")
        self.assertEqual({d["leads"] for d in self.record(1)["days"].values()}, {0, 2})
        self.assertEqual({d["leads"] for d in self.record(3)["days"].values()}, {None})
        self.assertIn("Made-up ad 3: 0", " ".join(look["ask"]))
        self.assertEqual((look["ready"], look["needs"]), (3, []))
        self.assertEqual(self.found(3), (None, None))

    def test_a_gap_in_the_days_gives_no_cost(self):
        """Without this, only the days with a lead would count, and look cheap."""
        whole = self.meta.count

        def odd(row, query, idents, days, more=()):
            whole(row, query, idents, days, more)
            if len(days) > 1:
                for entry in row.get("actions", []):
                    if "7d_click" in entry:
                        entry["7d_click"] = str(int(entry["7d_click"]) + 5)

        self.meta.count = odd
        self.save("--result", "Website leads")
        self.assertIn(None, {d["leads"] for d in self.record(1)["days"].values()})
        self.assertEqual(
            {r["each"] for r in view_of(self.page())["each"].values()}, {None}
        )

    def test_a_result_after_the_ad_stopped_still_counts(self):
        whole = self.meta.insights

        def stopped(query):
            rows = whole(query)
            if "actions" in query["fields"] or query["level"] == "account":
                return rows
            return [
                r
                for r in rows
                if r["ad_id"] != fake.ad_id(1) or r["date_start"] < "2026-10-30"
            ]

        self.meta.insights = stopped
        self.assertEqual(
            self.save("--result", "Website leads")["results"]["results"], 31
        )

    def test_another_result_replaces_the_first_and_never_mixes(self):
        self.save("--result", "Website leads", day="2026-10-20")
        look = self.save(
            "--result", "Leads, website and Meta together", day="2026-11-25"
        )
        self.assertIn("Website leads", " ".join(look["check"]))
        days = self.record(1)["days"]
        self.assertEqual({d["leads"] for d in days.values()}, {0, 3})
        self.assertEqual(min(days), "2026-09-20")  # It went back to the first day.
        settings = read(self.work / "ads/settings.json")
        self.assertEqual(settings["result"]["name"], "Leads, website and Meta together")
        self.assertEqual(settings["result"]["rule"], "7-day click")

    def test_days_out_of_reach_lose_the_old_result(self):
        self.save("--result", "Website leads", day="2026-06-30")
        self.save("--result", "Leads, website and Meta together", day="2026-10-31")
        days = self.record(1)["days"]
        old = {v["leads"] for day, v in days.items() if day < "2026-07-01"}
        self.assertEqual(old, {None})
        row = view_of(self.page())["each"]["ad-001"]
        self.assertEqual((row["known"], row["days"], row["each"]), (90, 120, "7.00"))

    def test_a_choice_after_the_first_load_fills_the_same_days(self):
        self.save("--result", "none", day="2026-10-20")
        self.save("--result", "Website leads", day="2026-10-21")
        days = self.record(1)["days"].values()
        self.assertNotIn(None, {d["leads"] for d in days})


class Shown(Results):
    def test_my_ads_shows_the_result_its_cost_and_its_rule(self):
        self.save("--result", "Website leads")
        page = self.page()
        self.assertEqual(self.found(1), (30, "10.50"))  # 30 days × 10.50 for 30 leads.
        self.assertEqual(self.found(2), (1, "315.00"))
        self.assertEqual(self.found(3), (0, None))
        self.assertIn("7-day click", page)
        self.assertIn("can still rise", page)

    def test_the_most_spend_comes_first(self):
        whole = self.meta.insights

        def rich(query):
            rows = whole(query)
            for row in rows:
                if row.get("ad_id") == fake.ad_id(2):
                    row["spend"] = "99.00"
            return rows

        self.meta.insights = rich
        self.save("--result", "Website leads")
        ads = [ad["headline"] for ad in json.loads(self.page())["ads"]]
        self.assertEqual(ads[:2], ["Headline 2", "Headline 1"])

    def test_the_board_names_the_result(self):
        self.save("--result", "Website leads")
        board = self.board()
        self.assertEqual(
            board["result"], {"name": "Website leads", "rule": "7-day click"}
        )
        self.assertFalse(board.get("quick"))
        leads = [
            row[4] for days in board["scopes"][0]["series"].values() for row in days
        ]
        self.assertEqual(sum(leads), 31)


class Folder(Again):
    """The same column in files that a person or an AI app made."""

    def folder(self, title, value=2, n=1):
        made.write(self.ads, [made.ad(n, Question="")], [])
        head = [*made.RESULTS, title]
        rows = [[*row, value] for row in made.days(n)]
        made.table(self.ads / "results.csv", head, rows)

    def go(self):
        look = self.load("--route", "files")
        self.load("--confirm", look["confirmation"])
        return look

    def test_the_column_carries_the_name_and_the_rule(self):
        self.folder("Results (Booked calls, 1-day click)")
        look = self.go()
        self.assertIn("14 Booked calls (1-day click)", look["say"])
        page = (self.work / "ads/index.html").read_text(encoding="utf8")
        row = view_of(page)["each"]["ad-001"]
        self.assertEqual((row["results"], row["each"]), (14, "5.25"))
        with (self.work / "ads/delivery.csv").open() as file:
            row = next(csv.DictReader(file))
        self.assertEqual(
            (row["inquiries"], row["attribution"]), ("2", "counted-1-day-click")
        )

    def test_metas_own_results_column_mixes_types_so_it_is_left_out(self):
        self.folder("Results")
        self.go()
        self.assertEqual({d["leads"] for d in self.record()["days"].values()}, {None})

    def test_leads_without_a_name_do_not_join_a_named_result(self):
        self.folder("Results (Booked calls, 1-day click)")
        self.go()
        self.folder("Leads", value=5)
        with self.assertRaisesRegex(
            ValueError, "Results \\(Booked calls, 1-day click\\)"
        ):
            self.load("--use-folder")

    def test_plain_leads_still_work(self):
        self.folder("Leads")
        self.go()
        page = (self.work / "ads/index.html").read_text(encoding="utf8")
        row = view_of(page)["each"]["ad-001"]
        self.assertEqual((row["results"], row["each"]), (14, "5.25"))
        self.assertEqual(Decimal("73.50") / 14, Decimal("5.25"))

    def test_empty_days_get_a_cost_after_someone_checks_the_totals(self):
        made.write(self.ads, [made.ad(1, Question=""), made.ad(2, Question="")], [])
        head = [*made.RESULTS, "Results (Website leads, 7-day click)"]
        leads = [3, "", "", 1, "", "", ""]
        rows = [[*row, n] for row, n in zip(made.days(1), leads)]
        rows += [[*row, ""] for row in made.days(2)]
        made.table(self.ads / "results.csv", head, rows)
        look = self.load("--route", "files")
        ask = " ".join(look["ask"])
        self.assertIn("Made-up ad 1: 4", ask)
        self.assertIn("Made-up ad 2: 0", ask)
        self.assertIn("Website leads (7-day click)", ask)
        self.assertIn("--zeros-checked", look["then"])
        page = self.work / "ads/index.html"
        self.load("--confirm", look["confirmation"])
        row = view_of(page.read_text("utf8"))["each"]["ad-001"]
        self.assertEqual((row["results"], row["unknown"], row["each"]), (4, 5, None))
        look = self.load("--zeros-checked")
        self.load("--confirm", look["confirmation"], "--zeros-checked")
        rows = view_of(page.read_text("utf8"))["each"]
        self.assertEqual(
            (rows["ad-001"]["results"], rows["ad-001"]["each"]), (4, "18.38")
        )
        self.assertEqual((rows["ad-002"]["results"], rows["ad-002"]["each"]), (0, None))


class Answer(Results):
    """The answer to: what does a lead cost me for each ad?"""

    def done(self):
        look = self.ask("--result", "Website leads")
        return self.load(
            "--confirm", look["confirmation"], "--permission", "yes", "--zeros-checked"
        )

    def test_the_last_answer_has_the_cost_of_each_ad(self):
        done = self.done()
        self.assertEqual(
            [(row["ad"], row["results"]) for row in done["costs"]],
            [("Made-up ad 1", 30), ("Made-up ad 2", 1), ("Made-up ad 3", 0)],
        )
        first, last = done["costs"][0], done["costs"][-1]
        cost = (Decimal(first["spend"]) / 30).quantize(Decimal("0.01"))
        self.assertEqual(first["each"], str(cost))
        self.assertIsNone(last["each"])
        self.assertIn("Website leads (7-day click)", done["then"])

    def test_it_names_the_ads_it_does_not_compare(self):
        self.meta.ads[fake.ad_id(2)] = fake.ad(2, fake.placed(2, 40, words="Other."))
        done = self.done()
        self.assertIn("1 isn’t compared", done["say"])
        self.assertEqual([row["ad"] for row in done["not_compared"]], ["Made-up ad 2"])
        self.assertIn("1 not compared", self.page())

    def test_the_board_opens_on_the_cost(self):
        self.done()
        self.assertEqual(self.board()["preferences"]["sort"], "cpl")

    def test_the_question_says_which_column_to_look_at(self):
        look = self.ask("--result", "Website leads")
        self.assertIn("choose the 7-day click column", " ".join(look["ask"]))


class Quick(Again):
    """Through the AI app: few ads, a week, and no winner."""

    def connector(self, count=7):
        made.write(self.ads, [made.ad(n, Question="") for n in (1, 2)], [])
        head = [*made.RESULTS, "Results (Website leads, 7-day click)"]
        rows = [[*r, 2] for n in (1, 2) for r in made.days(n, count)]
        made.table(self.ads / "results.csv", head, rows)
        look = self.load("--route", "mcp", "--timezone", "UTC")
        self.load("--confirm", look["confirmation"])
        return look

    def pages(self):
        return [
            (self.work / "ads" / name).read_text("utf8")
            for name in ("index.html", "board.html")
        ]

    def test_it_asks_for_twenty_ads_and_a_week(self):
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-31"):
            step = self.load("--route", "mcp")
        self.assertIn("2026-10-24 to 2026-10-30", step["prompt"])
        self.assertIn("20 ads that spent the most", step["prompt"])
        self.assertIn("quick look", step["say"])
        self.assertIn("API", step["say"])
        self.assertIn("ask me once which one counts", step["prompt"])
        self.assertIn("7-day click", step["prompt"])
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-31"):
            self.signed_in()
            self.assertEqual(self.load("--route", "api")["results"]["rows"], 30)

    def test_the_next_prompt_asks_for_the_same_result(self):
        self.connector()
        prompt = self.load()["prompt"]
        self.assertIn("exactly Results (Website leads, 7-day click)", prompt)
        self.assertNotIn("ask me once", prompt)
        self.assertIn("ask me once", self.load("--result", "list")["prompt"])

    def test_seven_days_name_no_winner(self):
        look = self.connector()
        self.assertIn("quick look", " ".join(look["check"]))
        page, board = self.pages()
        self.assertEqual(view_of(page)["quick"], 7)
        self.assertIn('"quick":7', board)

    def test_more_days_are_no_quick_look(self):
        self.connector(8)
        page, board = self.pages()
        self.assertEqual(view_of(page)["quick"], 0)
        self.assertIn('"quick":0', board)

    def test_the_steps_for_claude_code_add_sign_in_and_start_again(self):
        step = self.load("--route", "mcp")
        add, sign_in, again, tools = step["steps"]["Claude Code"]
        config = json.loads(re.search(r"'(\{.*\})'", add)[1])
        self.assertEqual(config["url"], step["address"])
        self.assertNotIn("ads_management", config["oauth"]["scopes"].split())
        self.assertIn("--scope local", add)
        self.assertIn("claude mcp login meta-ads", sign_in)
        self.assertIn("new chat", again)
        self.assertIn(str(self.work), again)
        self.assertIn("allow_only", tools)

    def test_a_new_chat_picks_up_at_the_prompt(self):
        self.load("--route", "mcp")
        step = self.load()
        self.assertEqual(step["step"], "connect")
        self.assertIn("I’ll read your ads", step["say"])
        self.assertIn("prompt", step)

    def test_the_prompt_takes_every_placement_and_the_full_size(self):
        prompt = self.load("--route", "mcp")["prompt"]
        for words in ("download_url", "each ad’s own creative", "123-other-1.jpg"):
            self.assertIn(words, prompt)

    def test_codex_goes_to_the_api(self):
        """Meta names Claude, ChatGPT and Perplexity. Others need their own Meta app."""
        self.assertNotIn("Codex", self.load()["options"][0]["needs"].split("For ")[0])
        self.assertIn("Codex", self.load()["options"][1]["needs"])
        step = self.load("--route", "mcp")
        self.assertNotIn("Another app", step["steps"])
        self.assertRegex(step["do"], "Codex.*--route api")


del Again
