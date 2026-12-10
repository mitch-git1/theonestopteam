import importlib
import os
import re
import unittest
import xml.etree.ElementTree as ET

import kodi_stubs
from helpers import ADDONS

state = kodi_stubs.install()
kodi_stubs.load_package("service.the.playback.watcher", "picker_lib")
picker = importlib.import_module("picker_lib.colour_picker")

WATCHER = os.path.join(ADDONS, "service.the.playback.watcher")


class FakeAddon(object):
    def __init__(self):
        self.values = {}

    def setSetting(self, key, value):
        self.values[key] = value


class PaletteTests(unittest.TestCase):
    def test_size_and_format(self):
        colours = picker.palette()
        self.assertEqual(len(colours), picker.COLUMNS * picker.ROWS)
        for colour in colours:
            self.assertRegex(colour, r"^[0-9A-F]{6}$")

    def test_last_column_runs_white_to_black(self):
        colours = picker.palette()
        column = colours[picker.COLUMNS - 1::picker.COLUMNS]
        self.assertEqual(column[0], "FFFFFF")
        self.assertEqual(column[-1], "000000")
        for colour in column:
            self.assertEqual(colour[0:2], colour[2:4])
            self.assertEqual(colour[2:4], colour[4:6])

    def test_pure_colours_are_in_the_grid(self):
        colours = set(picker.palette())
        for pure in ("FF0000", "00FF00", "0000FF", "FFFF00"):
            self.assertIn(pure, colours)


class ValueTests(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(picker.normalise("ff4fc3f7", "X"), "FF4FC3F7")
        self.assertEqual(picker.normalise("#80ff0000", "X"), "80FF0000")
        for bad in ("", None, "red", "FF12", "FF1122334", "GGGGGGGG"):
            self.assertEqual(picker.normalise(bad, "DEF"), "DEF")

    def test_split_and_compose_round_trip(self):
        self.assertEqual(picker.split("80FF0000"), (128, "FF0000"))
        self.assertEqual(picker.compose(128, "ff0000"), "80FF0000")
        self.assertEqual(picker.compose(300, "FF0000"), "FFFF0000")
        self.assertEqual(picker.compose(-5, "FF0000"), "00FF0000")

    def test_opacity_cycles_through_the_steps(self):
        alpha = 255
        seen = []
        for _ in range(6):
            alpha = picker.next_opacity(alpha)
            seen.append(picker.percent_of(alpha))
        self.assertEqual(seen, [75, 50, 25, 10, 100, 75])

    def test_opacity_from_an_odd_value_goes_to_the_next_step(self):
        self.assertEqual(picker.percent_of(picker.next_opacity(0x33)), 10)  # 20% is nearest 25
        self.assertEqual(picker.percent_of(picker.next_opacity(0)), 100)    # 0% is nearest 10

    def test_percent_round_trip(self):
        for percent in picker.OPACITY_STEPS:
            self.assertEqual(picker.percent_of(picker.alpha_for_percent(percent)), percent)

    def test_reset_all_writes_every_default(self):
        addon = FakeAddon()
        picker.reset_all(addon)
        self.assertEqual(addon.values, {"colour_border": "FF4FC3F7", "colour_button": "FF2A2A2A",
                                        "colour_focus": "FF4FC3F7"})


class FilesTests(unittest.TestCase):
    def _strings(self):
        path = os.path.join(WATCHER, "resources", "language", "resource.language.en_gb", "strings.po")
        with open(path, encoding="utf-8") as handle:
            return set(int(n) for n in re.findall(r'msgctxt "#(\d+)"', handle.read()))

    def test_settings_rows_and_buttons(self):
        root = ET.parse(os.path.join(WATCHER, "resources", "settings.xml")).getroot()
        settings = {s.get("id"): s for s in root.iter("setting")}
        for setting_id, (default, _label) in picker.COLOURS.items():
            row = settings[setting_id]
            self.assertEqual(row.get("type"), "string")
            self.assertEqual(row.find("default").text, default)
            self.assertEqual(row.find("control").get("type"), "edit")
        pick_buttons = [s for sid, s in settings.items() if sid.startswith("pick_") and sid != "pick_reset"]
        self.assertEqual(len(pick_buttons), len(picker.COLOURS))
        for button in pick_buttons:
            self.assertEqual(button.get("type"), "action")
            self.assertEqual(button.find("control/close").text, "true")
            self.assertRegex(button.find("data").text,
                             r"^RunScript\(service\.the\.playback\.watcher,pick,colour_(border|button|focus)\)$")
        self.assertEqual(settings["pick_reset"].find("data").text,
                         "RunScript(service.the.playback.watcher,reset)")

    def test_every_label_and_help_exists_in_strings(self):
        strings = self._strings()
        root = ET.parse(os.path.join(WATCHER, "resources", "settings.xml")).getroot()
        for element in root.iter():
            for attribute in ("label", "help"):
                value = element.get(attribute)
                if value and value.isdigit():
                    self.assertIn(int(value), strings, value)
        for number in range(30230, 30240):
            self.assertIn(number, strings)

    def test_addon_has_the_script_entry_point(self):
        root = ET.parse(os.path.join(WATCHER, "addon.xml")).getroot()
        points = {e.get("point"): e.get("library") for e in root.iter("extension")}
        self.assertEqual(points["xbmc.python.script"], "picker.py")
        self.assertTrue(os.path.exists(os.path.join(WATCHER, "picker.py")))
        self.assertIn("xbmc.service", points)

    def test_picker_skin_has_the_controls_the_code_uses(self):
        path = os.path.join(WATCHER, "resources", "skins", "default", "1080i", "colour_picker.xml")
        root = ET.parse(path).getroot()
        ids = {int(c.get("id")) for c in root.iter("control") if c.get("id")}
        for needed in (picker.GRID_ID, picker.BUTTON_OK, picker.BUTTON_CANCEL, picker.BUTTON_OPACITY,
                       picker.BUTTON_CODE, picker.BUTTON_RESET, 200):
            self.assertIn(needed, ids)
        self.assertTrue(os.path.exists(os.path.join(WATCHER, "resources", "skins", "default", "media",
                                                    "checker.png")))


if __name__ == "__main__":
    unittest.main()
