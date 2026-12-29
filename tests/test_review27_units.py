"""Distinguish case-sensitive units from display spacing in fictional inputs."""

import test_repair_briefs as briefs
import test_repair_compare as pairs


class Proposals(briefs.Case):
    def test_D1_bits_and_bytes_are_different(self):
        left = self.brief(message="Get 2 MB free.")
        right = self.brief(message="Get 2 Mb free.", title="Starter kit")
        self.keep(left, right)
        self.assertEqual([b["message"] for b in self.on_disk()],
                         ["Get 2 MB free.", "Get 2 Mb free."])

    def test_D2_equivalent_percentage_spacing(self):
        for one, two in (("20％", "20 ％"), ("20+%", "20+ %"), ("20%", "20 %")):
            with self.subTest(unit=one):
                self.fresh()
                left = self.brief(message=f"Save {one} today and {one} tomorrow.")
                right = self.brief(message=f"Save {two} today and {two} tomorrow.",
                                   title="Special kit")
                self.keep(left)
                self.repeat(right)


class Contexts(pairs.Folder):
    def test_C2_shared_fragment_does_not_choose_a_unit(self):
        for one, two, quote in (("Get 2 MB free.", "Get 2 Mb free.", "free"),
                                ("Save 20％.", "Save 20％ on kits.", "Save 20％")):
            with self.subTest(unit=one):
                self.assertIsNone(self.outcome("text", quote, f"{one} {two}", "terms"))
                self.accepted("text", two, two, place="terms")
