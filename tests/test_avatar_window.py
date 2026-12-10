import importlib
import os
import tempfile
import unittest

import kodi_stubs

state = kodi_stubs.install()
kodi_stubs.load_package("script.avatar.selector", "avatar_lib")
gui = importlib.import_module("avatar_lib.gui")
profiles = importlib.import_module("avatar_lib.profiles")

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


class AvatarWindowTests(unittest.TestCase):
    def setUp(self):
        state.reset()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.avatars = os.path.join(self.tmp.name, "avatars")
        os.makedirs(self.avatars)
        for name in ("avatar10.jpg", "avatar2.jpg", "avatar1.jpg", "readme.txt"):
            with open(os.path.join(self.avatars, name), "wb") as handle:
                handle.write(b"x")
        original = gui.AVATARS_DIR
        gui.AVATARS_DIR = self.avatars
        self.addCleanup(setattr, gui, "AVATARS_DIR", original)
        self.window = gui.AvatarSelectorWindow("script-avatar-main.xml", "/addon/", "Default", "1080i")
        self.window.onInit()
        self.list = self.window.getControl(gui.LIST_ID)

    def labels(self):
        return [item.label for item in self.list.items]

    def make_file(self, name, data):
        path = os.path.join(self.tmp.name, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def test_bundled_avatars_are_listed_in_natural_order(self):
        self.assertEqual(self.labels(), ["Avatar 1", "Avatar 2", "Avatar 10"])
        self.assertEqual(self.window.focus, gui.LIST_ID)

    def test_the_own_image_button_has_a_label(self):
        self.assertTrue(self.window.props["btn_custom"])

    def test_picking_your_own_image_adds_it_first_and_selects_it(self):
        path = self.make_file("My Pic.png", PNG)
        state.browse_result = path
        self.window.onClick(gui.CUSTOM_ID)
        self.assertEqual(len(self.list.items), 4)
        first = self.list.items[0]
        self.assertEqual(first.getProperty("AvatarPath"), path)
        self.assertEqual(first.getProperty("AvatarExt"), ".png")
        self.assertEqual(first.art["icon"], path)            # the preview shows it
        self.assertEqual(self.list.selected, 0)
        self.assertEqual(self.window.focus, gui.OK_ID)       # OK applies it

    def test_picking_again_replaces_the_previous_own_image(self):
        for name in ("one.png", "two.png"):
            state.browse_result = self.make_file(name, PNG)
            self.window.onClick(gui.CUSTOM_ID)
        self.assertEqual(len(self.list.items), 4)
        self.assertTrue(self.list.items[0].getProperty("AvatarPath").endswith("two.png"))

    def test_cancelling_the_file_browser_changes_nothing(self):
        state.browse_result = ""
        self.window.onClick(gui.CUSTOM_ID)
        self.assertEqual(len(self.list.items), 3)
        self.assertEqual(state.messages, [])

    def test_a_file_that_is_not_a_picture_is_refused_politely(self):
        state.browse_result = self.make_file("fake.png", b"this is just text, not a picture")
        self.window.onClick(gui.CUSTOM_ID)
        self.assertEqual(len(self.list.items), 3)
        self.assertEqual(len(state.messages), 1)
        self.assertIn("PNG, JPG or WEBP", state.messages[0][1])

    def test_a_picture_that_is_too_big_is_refused(self):
        path = self.make_file("big.png", PNG)
        state.browse_result = path
        original = gui._read_header_and_size
        gui._read_header_and_size = lambda p: (PNG, profiles.MAX_IMAGE_BYTES + 1)
        try:
            self.window.onClick(gui.CUSTOM_ID)
        finally:
            gui._read_header_and_size = original
        self.assertEqual(len(self.list.items), 3)
        self.assertIn("too big", state.messages[0][1])

    def test_an_unreadable_file_is_refused(self):
        state.browse_result = os.path.join(self.tmp.name, "gone.png")
        self.window.onClick(gui.CUSTOM_ID)
        self.assertEqual(len(self.list.items), 3)
        self.assertIn("Could not read", state.messages[0][1])

    def test_ok_applies_the_own_image_with_its_real_type(self):
        path = self.make_file("holiday.jpg", PNG)            # a PNG with a wrong name
        state.browse_result = path
        self.window.onClick(gui.CUSTOM_ID)
        applied, closed = [], []
        original = (gui.apply_avatar, gui.close_kodi)
        gui.apply_avatar = lambda source, extension=None: applied.append((source, extension))
        gui.close_kodi = lambda: closed.append(True)
        try:
            self.window.onClick(gui.OK_ID)
        finally:
            gui.apply_avatar, gui.close_kodi = original
        self.assertEqual(applied, [(path, ".png")])
        self.assertEqual(closed, [True])

    def test_ok_applies_a_bundled_avatar_without_an_extension_override(self):
        applied = []
        original = (gui.apply_avatar, gui.close_kodi)
        gui.apply_avatar = lambda source, extension=None: applied.append((os.path.basename(source), extension))
        gui.close_kodi = lambda: None
        try:
            self.window.onClick(gui.LIST_ID)
            self.window.onClick(gui.OK_ID)
        finally:
            gui.apply_avatar, gui.close_kodi = original
        self.assertEqual(applied, [("avatar1.jpg", None)])

    def test_cancel_closes_without_applying(self):
        self.window.onClick(gui.CANCEL_ID)
        self.assertIn(self.window, state.closed)


if __name__ == "__main__":
    unittest.main()
