import importlib
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

import kodi_stubs

state = kodi_stubs.install()
kodi_stubs.load_package("script.avatar.selector", "avatar_lib")
gui = importlib.import_module("avatar_lib.gui")

PROFILES = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<profiles>
    <profile>
        <name>Master user</name>
        <directory pathversion="1">special://masterprofile/</directory>
        <thumbnail pathversion="1">old.png</thumbnail>
    </profile>
</profiles>
"""


class ApplyAvatarTests(unittest.TestCase):
    def setUp(self):
        state.reset()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self.profile_dir = os.path.join(root, "userdata") + os.sep
        os.makedirs(self.profile_dir)
        self.profiles_path = os.path.join(self.profile_dir, "profiles.xml")
        state.paths = {"special://profile/": self.profile_dir, "special://masterprofile/": self.profile_dir}
        state.infolabels["System.ProfileName"] = "Master user"
        self.source = os.path.join(root, "avatar7.jpg")
        with open(self.source, "wb") as handle:
            handle.write(b"\xff\xd8fake-jpeg")

    def write_profiles(self, data=PROFILES):
        with open(self.profiles_path, "wb") as handle:
            handle.write(data)

    def thumbnail(self):
        with open(self.profiles_path, "rb") as handle:
            return ET.fromstring(handle.read()).find("profile/thumbnail").text

    def test_happy_path(self):
        self.write_profiles()
        stale = os.path.join(self.profile_dir, "avatar_1_old.jpg")
        open(stale, "wb").close()
        gui.apply_avatar(self.source)
        new_thumb = self.thumbnail()
        self.assertTrue(os.path.basename(new_thumb).startswith("avatar_") and new_thumb.endswith("_avatar7.jpg"))
        self.assertTrue(os.path.isfile(new_thumb))
        self.assertFalse(os.path.exists(stale))                       # old avatar cleaned up
        self.assertTrue(os.path.isfile(os.path.join(self.profile_dir, "icon.png")))
        with open(self.profiles_path + ".bak", "rb") as handle:        # backup of the original
            self.assertEqual(handle.read(), PROFILES)
        self.assertFalse(os.path.exists(self.profiles_path + ".tmp"))

    def test_missing_profiles_xml_changes_nothing(self):
        with self.assertRaises(gui.AvatarError):
            gui.apply_avatar(self.source)
        self.assertEqual(os.listdir(self.profile_dir), [])

    def test_unknown_profile_changes_nothing(self):
        self.write_profiles()
        state.infolabels["System.ProfileName"] = "Somebody else"
        with self.assertRaises(gui.AvatarError):
            gui.apply_avatar(self.source)
        self.assertEqual(sorted(os.listdir(self.profile_dir)), ["profiles.xml"])
        self.assertEqual(self.thumbnail(), "old.png")

    def test_failed_copy_keeps_profiles_xml_and_old_avatar(self):
        self.write_profiles()
        stale = os.path.join(self.profile_dir, "avatar_1_old.jpg")
        open(stale, "wb").close()
        with self.assertRaises(gui.AvatarError):
            gui.apply_avatar(os.path.join(self.tmp.name, "does-not-exist.jpg"))
        self.assertTrue(os.path.exists(stale))
        self.assertEqual(self.thumbnail(), "old.png")

    def test_close_kodi_force_closes_and_never_uses_quit(self):
        original = os.__dict__["_exit"]
        exits = []
        os._exit = exits.append
        try:
            gui.close_kodi()
            self.assertEqual((state.builtins, exits), ([], [0]))
        finally:
            os._exit = original

    def test_own_picture_with_an_odd_name_gets_a_safe_file_name(self):
        self.write_profiles()
        odd = os.path.join(self.tmp.name, "My Holiday (1).JPG")
        with open(odd, "wb") as handle:
            handle.write(b"\x89PNG\r\n\x1a\n")
        gui.apply_avatar(odd, ".png")
        name = os.path.basename(self.thumbnail())
        self.assertTrue(name.startswith("avatar_") and name.endswith("_My_Holiday_1.png"), name)
        self.assertTrue(os.path.exists(os.path.join(self.profile_dir, name)))



if __name__ == "__main__":
    unittest.main()
