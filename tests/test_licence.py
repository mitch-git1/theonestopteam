"""The licence and the credits must say the same thing everywhere (1.2.0, D-036)."""
import os
import re
import unittest

from helpers import ADDONS, ROOT

ADDON_IDS = (
    "repository.theonestopteam",
    "service.the.edl.skipper",
    "service.the.playback.watcher",
    "script.avatar.selector",
)
LICENCE = "GPL-3.0-or-later"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


class LicenceTests(unittest.TestCase):
    def test_every_addon_xml_has_the_same_licence(self):
        for addon in ADDON_IDS:
            text = read("addons", addon, "addon.xml")
            match = re.search(r"<license>(.*?)</license>", text)
            self.assertIsNotNone(match, "%s has no <license> tag" % addon)
            self.assertEqual(match.group(1), LICENCE, addon)

    def test_license_file_is_the_gpl_3_text(self):
        text = read("LICENSE")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", text)
        self.assertIn("Version 3, 29 June 2007", text)

    def test_readme_names_the_licence_and_the_screenshot_credit(self):
        text = read("README.md")
        self.assertIn(LICENCE, text)
        self.assertNotRegex(text, r"\bMIT\b")
        self.assertIn("Pioneer One", text)

    def test_avatar_credits_name_the_code_licence(self):
        text = read("addons", "script.avatar.selector", "CREDITS.txt")
        self.assertIn(LICENCE, text)
        self.assertNotRegex(text, r"\bMIT\b")


class ScreenshotTests(unittest.TestCase):
    def test_listed_screenshots_exist_and_are_1280x720_jpeg(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        for addon in ADDON_IDS:
            text = read("addons", addon, "addon.xml")
            for name in re.findall(r"<screenshot>(.*?)</screenshot>", text):
                path = os.path.join(ADDONS, addon, *name.split("/"))
                self.assertTrue(os.path.isfile(path), "%s lists %s but it is missing" % (addon, name))
                with Image.open(path) as image:
                    self.assertEqual(image.format, "JPEG", name)
                    self.assertEqual(image.size, (1280, 720), name)


if __name__ == "__main__":
    unittest.main()
