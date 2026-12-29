"""Fictional local previews. File rights survive edits, and cached pixels need a source."""

import hashlib
import shutil

import test_repair_sharing as studio


class Permissions(studio.Pictures):
    def test_A5_replacing_a_restricted_draft_keeps_the_original_restriction(self):
        for permission in ((), ("--permission", "yes")):
            with self.subTest(permission=permission):
                self.setUp()
                alias = self.home / "blue-handle.png"
                shutil.copyfile(self.media / "mug.png", alias)
                draft = self.draft(alias)
                self.only_the_bowl()
                self.run_kit("check-ad", draft, self.media / "vase.png", *permission)
                studio.ad_import.refresh(self.workspace)
                # The actual selection and the regenerated operator preview both matter.
                self.shows_after_replacement()

    def shows_after_replacement(self):
        images, reason = self.seen()
        self.assertEqual(len(images), 1, "The withdrawn mug came back in the preview")
        self.assertTrue(studio.alike(images[0], self.media / "bowl.png"))
        self.assertTrue(reason)
        # Exercise the actual selection feeding the private page on another command.
        self.run_kit("check-ad", "new-001", "--name", "Vase")
        self.assertEqual(len(self.seen()[0]), 1)

    def test_A5_replacement_cannot_clear_one_card_of_a_restricted_draft(self):
        draft = self.draft(self.media / "vase.png", self.media / "mug.png")
        self.only_the_bowl()
        self.run_kit("check-ad", draft, self.media / "tiles.png", "--permission", "yes")
        self.shows_after_replacement()

    def test_A5_unrelated_replacement_keeps_both_permitted_sources(self):
        draft = self.draft(self.media / "vase.png")
        self.run_kit("check-ad", draft, self.media / "tiles.png", "--permission", "yes")
        self.shows("mug.png", "bowl.png")


class CachedPictures(studio.Pictures):
    def test_A6_a_valid_thumbnail_of_another_source_cannot_stand_in(self):
        target = self.thumbnail(self.part(studio.MUG))
        other = self.thumbnail(self.part(studio.BOWL)).read_bytes()
        self.assertFalse(studio.alike(other, self.media / "mug.png"))
        target.unlink()
        suffix = hashlib.sha256(other).hexdigest()
        target.with_name(f"{self.mug}-{suffix}.jpg").write_bytes(other)
        studio.ad_import.refresh(self.workspace)
        # It is safe to regenerate from the original, or withhold and give a reason.
        if self.mug in self.data()["pics"]:
            self.shows("mug.png", "bowl.png")
            self.assertTrue(studio.alike(studio.raw(self.data()["pics"][self.mug]),
                                         self.media / "mug.png"))
        else:
            self.only_the_bowl()

    def test_A6_intact_cache_and_restored_source(self):
        part = self.part(studio.MUG)
        source = self.source(part)
        original = source.read_bytes()
        self.shows("mug.png", "bowl.png")
        source.unlink()
        studio.ad_import.refresh(self.workspace)
        self.only_the_bowl()
        source.write_bytes(original)
        studio.ad_import.refresh(self.workspace)
        self.shows("mug.png", "bowl.png")
