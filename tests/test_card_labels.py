"""Exported card headlines belong to the copy a label must account for."""

import json

import ads_folder as made
from test_ad_store import Case
from src.creative_signal import ad_import
from src.creative_signal.assistant_labels import code_of
from src.creative_signal.contracts import read

CARDS = ["Night Flight", "Save 25% by October 23"]


class CardLabels(Case):
    def setUp(self):
        super().setUp()
        row = made.ad(1, Files="a.png|b.png", **{"Card headlines": "|".join(CARDS)})
        made.write(self.ads, [row], made.days(1))
        self.run_import()
        self.labels = self.home / "labels.json"

    def listing(self):
        return ad_import.label_ads(self.workspace, None, None, labeller="assistant")

    def save(self, code, cards, *, offer=None):
        evidence = [
            dict(id=key, source=source, note=f"“{text}”")
            for key, source, text in (
                ("title", "headline", "Headline 1"),
                ("text", "primary", "Words above ad 1."),
                ("button", "platform_cta", "Learn more"),
            )
        ]
        for n in (1, 2):
            evidence.append(
                dict(
                    id=f"look-{n}",
                    source="pixels",
                    part=n,
                    box=[0, 0, 1, 1],
                    note="Solid color",
                )
            )
        for n, text in enumerate(cards, 1):
            evidence.append(
                dict(id=f"card-{n}", source="headline", part=n, note=f"“{text}”")
            )
        tags = {
            key: dict(
                value=value, confidence=1, evidence_ids=[e["id"] for e in evidence]
            )
            for key, value in (("offer_type", "none"), ("seasonality", "evergreen"))
        }
        if offer:
            tags["offer_type"].update(offer)
            tags["seasonality"].update(value="deadline", evidence_ids=["card-2"])
        reply = dict(
            code=code,
            evidence=evidence,
            axes=tags,
            inspection=[
                dict(surface="picture", part=n, state="inspected") for n in (1, 2)
            ],
        )
        self.labels.write_text(json.dumps({"ad-001": reply}), encoding="utf8")
        ad_import.label_ads(self.workspace, [self.labels], "reader")

    def test_headlines_are_visible_and_old_codes_do_not_work(self):
        item = self.listing()["to_label"][0]
        self.assertEqual(item["cards"], CARDS)
        unit = self.built().batch["units"][0]
        del unit["copy"]["cards"]
        with self.assertRaisesRegex(ValueError, "words or pictures changed"):
            self.save(code_of(unit), [])

    def test_a_quote_cannot_move_to_another_card(self):
        with self.assertRaisesRegex(ValueError, "card headline"):
            self.save(self.listing()["to_label"][0]["code"], CARDS[::-1])

    def test_second_card_cannot_be_skipped(self):
        self.save(self.listing()["to_label"][0]["code"], CARDS[:1])
        labels = self.ad()["versions"][0]["labels"]
        for axis in ("offer_type", "seasonality"):
            self.assertEqual(labels[axis]["state"], "check")
            self.assertIn("card 2", labels[axis]["why"])

    def test_old_saved_reading_is_not_reused(self):
        self.save(self.listing()["to_label"][0]["code"], [])
        path = self.store.root / "records/ad-001.json"
        record = read(path)
        record["versions"][0]["vision"].pop("card_digest", None)
        path.write_text(json.dumps(record), encoding="utf8")
        self.assertFalse(self.ad()["labelled"])
        self.assertEqual(self.listing()["to_label"][0]["ad"], "ad-001")

    def test_literal_card_offer_and_changed_headlines(self):
        code = self.listing()["to_label"][0]["code"]
        offer = dict(
            value="price_reduction",
            offers_now="yes",
            full_sentence=CARDS[1],
            evidence_ids=["card-2"],
            source_kind="text",
            ending="complete",
            condition="by October 23",
            amounts=[
                dict(role="saving", evidence_id="card-2", quote="25%"),
                dict(role="context", evidence_id="card-2", quote="23"),
            ],
            not_terms=["Headline 1", "Words above ad 1.", "Learn more", CARDS[0]],
        )
        self.save(code, CARDS, offer=offer)
        labels = self.ad()["versions"][0]["labels"]
        self.assertEqual(labels["offer_type"]["state"], "sure", labels["offer_type"])
        self.assertEqual(labels["seasonality"]["state"], "sure")
        path = self.store.root / "records/ad-001.json"
        record = read(path)
        record["versions"][0]["cards"].reverse()
        path.write_text(json.dumps(record), encoding="utf8")
        self.assertFalse(self.ad()["labelled"])
        self.assertNotEqual(self.listing()["to_label"][0]["code"], code)

    def test_observer_retains_exported_card_order(self):
        from unittest.mock import Mock
        from src.creative_signal import gemini, provider

        self.save(self.listing()["to_label"][0]["code"], CARDS[:1])
        unit = self.built().batch["units"][0]
        fields = ("axes", "segments", "inspection", "evidence")
        reply = {k: unit["vision"][k] for k in fields}
        observer = Mock()
        observer.observe.side_effect = lambda **args: gemini._observation(
            reply, args["schema"], args["text"]
        )
        by_hash = {p.stem: p.read_bytes() for p in self.store.media.glob("*.png")}
        vision = provider.annotate_unit(
            unit=unit,
            brand=self.brand,
            taxonomy=self.tax,
            observer=observer,
            media=[by_hash[p["sha256"]] for p in unit["parts"]],
            model_ref="local-test",
            prompt_version="test-v1",
            observed_at="2026-12-01T00:00:00Z",
            locale="en",
            processing_authorized=True,
            synthetic=True,
        )
        self.assertEqual(observer.observe.call_args.kwargs["text"]["cards"], CARDS)
        self.assertEqual(vision["card_digest"], unit["vision"]["card_digest"])
        self.assertEqual(vision["evidence"][-1]["part"], 1)
