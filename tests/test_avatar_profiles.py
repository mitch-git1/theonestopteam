import unittest
import xml.etree.ElementTree as ET

from helpers import load

profiles = load("script.avatar.selector", "resources/lib/profiles.py", "profiles_under_test")

SAMPLE = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<profiles>
    <lastloaded>0</lastloaded>
    <useloginscreen>true</useloginscreen>
    <profile>
        <name>Master user</name>
        <directory pathversion="1">special://masterprofile/</directory>
        <thumbnail pathversion="1">old.png</thumbnail>
    </profile>
    <profile>
        <name>Kids</name>
        <directory pathversion="1">special://masterprofile/profiles/Kids/</directory>
    </profile>
</profiles>
"""


class NaturalSortTests(unittest.TestCase):
    def test_numeric_order(self):
        names = ["avatar10.jpg", "avatar2.jpg", "avatar1.jpg", "avatar100.jpg", "avatar21.jpg"]
        self.assertEqual(profiles.list_images(names),
                         ["avatar1.jpg", "avatar2.jpg", "avatar10.jpg", "avatar21.jpg", "avatar100.jpg"])

    def test_filters_non_images(self):
        self.assertEqual(profiles.list_images(["a.jpg", "notes.txt", "B.PNG", ".DS_Store"]), ["a.jpg", "B.PNG"])

    def test_display_names(self):
        self.assertEqual(profiles.display_name("avatar12.jpg"), "Avatar 12")
        self.assertEqual(profiles.display_name("my_cool-pic.png"), "My Cool Pic")


class ThumbnailTests(unittest.TestCase):
    def _thumb(self, xml_bytes, name):
        for profile in ET.fromstring(xml_bytes).findall("profile"):
            if profile.find("name").text == name:
                return profile.find("thumbnail")

    def test_updates_existing_thumbnail(self):
        out, found = profiles.set_profile_thumbnail(SAMPLE, "Master user", "/p/avatar_1.jpg")
        self.assertTrue(found)
        thumb = self._thumb(out, "Master user")
        self.assertEqual((thumb.text, thumb.get("pathversion")), ("/p/avatar_1.jpg", "1"))

    def test_creates_missing_thumbnail_and_leaves_others_alone(self):
        out, found = profiles.set_profile_thumbnail(SAMPLE, "Kids", "/p/kid.jpg")
        self.assertTrue(found)
        self.assertEqual(self._thumb(out, "Kids").text, "/p/kid.jpg")
        self.assertEqual(self._thumb(out, "Master user").text, "old.png")
        self.assertEqual(ET.fromstring(out).find("useloginscreen").text, "true")

    def test_unknown_profile_returns_input_unchanged(self):
        out, found = profiles.set_profile_thumbnail(SAMPLE, "Nobody", "/x.jpg")
        self.assertFalse(found)
        self.assertEqual(out, SAMPLE)

    def test_output_is_valid_xml_with_declaration(self):
        out, _ = profiles.set_profile_thumbnail(SAMPLE, "Kids", "/p/kid.jpg")
        self.assertTrue(out.startswith(b"<?xml"))
        ET.fromstring(out)


if __name__ == "__main__":
    unittest.main()
