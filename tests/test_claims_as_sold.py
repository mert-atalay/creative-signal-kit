"""Offers and dates in the words that shops and clinics really use. The ads are made up."""

import unittest

from src.creative_signal import claims, new_ads
from src.creative_signal.claims import found


def kinds(text):
    return [(kind, text[start:end]) for kind, start, end in found(text)]


class English(unittest.TestCase):
    def test_an_extra_percentage_is_a_discount(self):
        self.assertEqual(
            kinds("40% off + extra 15% on 2 mugs"),
            [("discount", "40% off"), ("discount", "extra 15%")],
        )
        self.assertEqual(kinds("An additional 10% at checkout")[0][0], "discount")

    def test_an_offer_that_expires_is_a_deadline(self):
        for text in (
            "Offer expires in 30 days.",
            "The sale ends in just two weeks",
            "This deal closes in 5 hours",
            "Ends EST 19 February 2027.",
        ):
            self.assertEqual(kinds(text)[0][0], "deadline", text)

    def test_a_complimentary_visit_is_free(self):
        self.assertEqual(kinds("Complimentary first visit"), [("discount", "Complimentary")])

    def test_a_saving_without_an_amount_is_a_discount(self):
        for text in ("Save on colorful bundles", "Save big this week", "Save when you buy two"):
            self.assertEqual(kinds(text)[0][0], "discount", text)
        for text in ("Save on time.", "Save your seat", "Save more space"):
            self.assertEqual(kinds(text), [], text)

    def test_what_a_part_is_worth_is_not_the_other_offer(self):
        """“Value: $380” is what one part is worth. It isn’t what the closest ad sells for."""
        new = dict(headline="Save $80 on the full course.", text="Glaze kit (value $380) inside.")
        near = dict(headline="Save $60 on the full course.", text="Glaze kit inside.")
        (row,) = claims._next_to(new, near, "Course", "")
        self.assertEqual(row["words"], "Save $80")
        new["headline"] = "The full course."
        self.assertEqual([*claims._next_to(new, near, "Course", "")], [])

    def test_the_price_of_something_else_is_no_other_offer(self):
        """Both ads give 10 free mugs. “A $90 set from the store” isn’t for sale here."""
        new = dict(headline="10 free mugs", text="A $90 set from the store? No, thanks.")
        near = dict(headline="Get 10 free mugs", text="Every box has them.")
        self.assertEqual([*claims._next_to(new, near, "Mugs", "")], [])
        near["text"] = "Now $70 for a set."
        self.assertEqual(len([*claims._next_to(new, near, "Mugs", "")]), 1)

    def test_an_invitation_before_the_offer_changes_nothing(self):
        row = lambda text, limit="*First box only.": dict(
            offer_type=dict(offer=dict(full_sentence=text, condition=limit))
        )
        kind = dict(offer_type="gift")
        same = lambda one, two: new_ads._offer_row(None, (one, two), kind, kind)
        mine = row("10 Free Mugs")
        for text, limit in (
            ("Sign up & get 10 free mugs", "*First box only."),
            ("GET 10 FREE MUGS*", "**First box only."),
        ):
            self.assertEqual(same(mine, row(text, limit))[0], "same", text)
        for text in ("Get 12 free mugs", "Order today and get 10 free mugs", "10 free mugs and a bowl"):
            self.assertEqual(same(mine, row(text))[0], "new", text)
        self.assertEqual(same(mine, row("10 Free Mugs", "*New guests only."))[0], "new")

    def test_half_the_cost_needs_a_proof(self):
        self.assertEqual(kinds("Half the cost of a café")[0][0], "promise")

    def test_no_pain_is_a_promise(self):
        for text in ("No braces, no pain.", "A pain-free visit", "Painless cleaning"):
            self.assertEqual(kinds(text)[0][0], "promise", text)
        self.assertEqual(kinds("No pain au chocolat left"), [])

    def test_what_suits_you_best_is_no_superlative(self):
        self.assertEqual(kinds("At a time that suits you best"), [])
        self.assertEqual(kinds("The best mug")[0][0], "superlative")


class OtherLanguages(unittest.TestCase):
    def test_a_saving_is_a_discount_and_no_price(self):
        for text in (
            "Bis zu 120 € Rabatt auf Becher",
            "Spare bis zu 120 €",
            "Spar dir 20 %",
            "Économisez jusqu'à 1 280$ sur le cours",
            "Économisez jusqu’à 20 %",
            "30 % DE RÉDUCTION sur les tasses",
            "15 % de rabais",
            "20% de descuento",
            "Ahorra hasta 20 €",
            "%20 İNDİRİM",
            "200 TL indirim",
            "Sconto 20%",
            "20% korting",
        ):
            self.assertEqual([k for k, _ in kinds(text)], ["discount"], text)

    def test_free_is_a_discount(self):
        for text in (
            "Becher gratis",
            "Gratis-Becher zum Kurs",
            "Kostenloser Versand",
            "Consultation gratuite",
            "Livraison offerte",
            "Envío gratis",
            "Ücretsiz kargo",
            "Kargo bedava",
        ):
            self.assertEqual([k for k, _ in kinds(text)], ["discount"], text)

    def test_a_short_time_is_a_deadline(self):
        for text in (
            "Nur für kurze Zeit!",
            "Nur noch 3 Tage",
            "Solange der Vorrat reicht",
            "*L'offre expire dans 30 jours.",
            "Pour une durée limitée",
            "Offre à durée limitée",
            "Jusqu’à épuisement des stocks",
            "Por tiempo limitado",
            "Sınırlı süre için",
            "Son 3 gün",
            "Stoklarla sınırlıdır",
        ):
            self.assertEqual([k for k, _ in kinds(text)], ["deadline"], text)

    def test_no_pain_is_a_promise(self):
        for text in ("Sans douleur", "Völlig schmerzfrei", "Ağrısız tedavi"):
            self.assertEqual([k for k, _ in kinds(text)], ["promise"], text)

    def test_other_words_stay_quiet(self):
        for text in (
            "Sparsam im Verbrauch",
            "Ein Sparschwein aus Ton",
            "Eine gratinierte Schale",
            "Ils sont reconnaissants",
            "La réduction du bruit",
            "Limitli üretim",
            "Gratitude",
        ):
            self.assertEqual(kinds(text), [], text)

    def test_a_plain_price_stays_a_price(self):
        for text in ("Nur 300 €", "Seulement 300$ par mois", "Sadece 300 TL"):
            self.assertEqual([k for k, _ in kinds(text)], ["price"], text)


if __name__ == "__main__":
    unittest.main()
