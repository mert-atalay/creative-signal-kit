"""Two OCR notes on one still may quote one offer. Each amount keeps its source."""

from unittest import TestCase

from src.creative_signal.ad_groups import labels
from test_offer_reread import ART, DISCOUNT, TITLE, applied, reading, still

NEXT = "ocr:2"
GIFT = ("Free sponge with every", "evening clay course")
SALE = ("Save 20%", "on orders over USD 75.")


def wrapped(lines=GIFT):
    first, second = lines
    unit = still(post=TITLE, art=first)
    evidence = unit["vision"]["evidence"]
    evidence[1].update(box=[0.1, 0.1, 0.9, 0.3])
    evidence.append(dict(evidence[1], id="next", note=second, box=[0.1, 0.3, 0.9, 0.5]))
    gift = lines == GIFT
    reply = reading(
        unit, value="gift" if gift else DISCOUNT, minimum="none" if gift else "stated"
    )
    reply["lines"][1]["role"] = "unrelated"
    reply["lines"][3]["role"] = "incentive"
    reply["lines"].append(dict(id=NEXT, role="incentive"))
    if gift:
        reply["conditions"] = [
            dict(id=ART, quote="with every"),
            dict(id=NEXT, quote=second),
        ]
        reply["amounts"] = [dict(c, role="restriction") for c in reply["conditions"]]
    else:
        reply["conditions"] = [dict(id=NEXT, quote=second)]
        reply["amounts"][0]["id"] = ART
        reply["amounts"][1]["id"] = NEXT
    return applied(unit, reply)


def audit(unit):
    return labels(unit, 0.75)["offer_type"]


class WrappedOffer(TestCase):
    def test_complete_consecutive_picture_lines_keep_their_own_citations(self):
        for lines in (GIFT, SALE):
            with self.subTest(lines=lines):
                unit = wrapped(lines)
                row = audit(unit)
                self.assertTrue(row["commercially_supported"], row)
                self.assertEqual(row["offer"]["full_sentence"], "\n".join(lines))
                self.assertEqual(row["offer"]["source_kind"], "image")
                self.assertEqual(
                    [t["evidence_id"] for t in row["offer"]["amounts"]],
                    ["card", "next"],
                )
                ocr = [e for e in unit["vision"]["evidence"] if e["source"] == "ocr"]
                self.assertEqual([e["note"] for e in ocr], list(lines))

    def test_missing_limit_clipping_and_wrong_sources_stay_open(self):
        for case in (
            "omitted",
            "cut",
            "uncited",
            "only part",
            "wrong id",
            "no box",
            "denied",
        ):
            with self.subTest(case=case):
                unit = wrapped(SALE)
                vision = unit["vision"]
                tag = vision["axes"]["offer_type"]
                _, first, second, *_ = vision["evidence"]
                if case == "omitted":
                    vision["evidence"].append(
                        dict(second, id="week", note="Only on Sundays.")
                    )
                elif case == "cut":
                    second["note"] += "…"
                    tag["full_sentence"] += "…"
                elif case == "uncited":
                    tag["evidence_ids"].remove("next")
                elif case == "only part":
                    tag["amounts"][1]["quote"] = "USD 7"
                elif case == "wrong id":
                    tag["amounts"][1]["evidence_id"] = "card"
                elif case == "no box":
                    second["box"] = None
                else:
                    first["note"] = "Do not " + first["note"]
                self.assertFalse(audit(unit)["commercially_supported"])

    def test_do_not_join_across_a_line_a_card_or_a_time_boundary(self):
        for case in ("intervening", "uncited intervening", "card", "scene"):
            with self.subTest(case=case):
                unit = wrapped()
                vision = unit["vision"]
                tag = vision["axes"]["offer_type"]
                _, first, second, *_ = vision["evidence"]
                if "intervening" in case:
                    extra = dict(
                        first, id="extra", note="other tools", box=[0.1, 0.3, 0.9, 0.4]
                    )
                    vision["evidence"].insert(2, extra)
                    tag["not_terms"].append(extra["note"])
                    if case == "intervening":
                        tag["evidence_ids"].insert(
                            tag["evidence_ids"].index("next"), "extra"
                        )
                elif case == "card":
                    unit["format"] = "carousel"
                    unit["parts"].append(dict(unit["parts"][0], part=2))
                    second["part"] = 2
                    vision["inspection"].append(
                        dict(part=2, surface="picture", state="inspected")
                    )
                else:
                    unit["format"] = "video"
                    unit["parts"][0].update(media="video", duration_ms=2000)
                    first.update(start_ms=0, end_ms=1000)
                    second.update(start_ms=1000, end_ms=2000)
                    vision["inspection"].append(
                        dict(part=1, surface="sound", state="inspected")
                    )
                self.assertFalse(audit(unit)["commercially_supported"])

    def test_a_fragment_cannot_hide_a_leading_denial_or_supply_a_partial_amount(self):
        for case in ("omitted denial", "excluded denial", "reordered", "split price"):
            with self.subTest(case=case):
                unit = wrapped(SALE)
                vision = unit["vision"]
                tag = vision["axes"]["offer_type"]
                _, first, second, *_ = vision["evidence"]
                if "denial" in case:
                    first["note"] = "save 20%"
                    tag["full_sentence"] = "save 20%\n" + SALE[1]
                    no = dict(first, id="no", note="Do not", box=[0.1, 0.01, 0.9, 0.1])
                    vision["evidence"].insert(1, no)
                    if case == "excluded denial":
                        tag["not_terms"].append(no["note"])
                elif case == "reordered":
                    vision["evidence"][1:3] = [second, first]
                else:
                    first["note"] = "Save 20"
                    second["note"] = "% on orders over USD 75."
                    tag["full_sentence"] = first["note"] + "\n" + second["note"]
                self.assertFalse(audit(unit)["commercially_supported"])
