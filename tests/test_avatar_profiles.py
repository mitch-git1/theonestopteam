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


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 8
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 "


class OwnImageHelperTests(unittest.TestCase):
    def test_image_type_comes_from_the_content(self):
        self.assertEqual(profiles.image_extension(PNG), ".png")
        self.assertEqual(profiles.image_extension(JPG), ".jpg")
        self.assertEqual(profiles.image_extension(WEBP), ".webp")
        self.assertEqual(profiles.image_extension(bytearray(PNG)), ".png")

    def test_other_files_are_not_images(self):
        for header in (b"GIF89a......", b"%PDF-1.7....", b"hello world!", b"RIFF....WAVE", b"", None):
            self.assertIsNone(profiles.image_extension(header), header)

    def test_check_image(self):
        self.assertIsNone(profiles.check_image(1000, PNG))
        self.assertEqual(profiles.check_image(0, PNG), profiles.PROBLEM_UNREADABLE)
        self.assertEqual(profiles.check_image(1000, b""), profiles.PROBLEM_UNREADABLE)
        self.assertEqual(profiles.check_image(1000, b"not an image"), profiles.PROBLEM_NOT_IMAGE)
        self.assertEqual(profiles.check_image(profiles.MAX_IMAGE_BYTES + 1, PNG), profiles.PROBLEM_TOO_BIG)
        self.assertIsNone(profiles.check_image(profiles.MAX_IMAGE_BYTES, PNG))

    def test_safe_filename(self):
        self.assertEqual(profiles.safe_filename("avatar7.jpg"), "avatar7.jpg")
        self.assertEqual(profiles.safe_filename("/home/me/My Pic (1).PNG"), "My_Pic_1.png")
        self.assertEqual(profiles.safe_filename("smb://nas/share/\u00e9t\u00e9 2020.jpeg"), "t_2020.jpeg")
        self.assertEqual(profiles.safe_filename("a" * 200 + ".png"), "a" * 40 + ".png")
        self.assertEqual(profiles.safe_filename("???.png"), "picture.png")
        self.assertEqual(profiles.safe_filename(""), "picture.png")

    def test_safe_filename_uses_the_real_extension_when_given(self):
        self.assertEqual(profiles.safe_filename("holiday.jpg", ".png"), "holiday.png")
        self.assertEqual(profiles.safe_filename("holiday.gif"), "holiday.png")
        self.assertEqual(profiles.safe_filename("holiday", ".webp"), "holiday.webp")


if __name__ == "__main__":
    unittest.main()
