import importlib
import os
import re
import unittest
import xml.etree.ElementTree as ET

import kodi_stubs
from helpers import ADDONS

state = kodi_stubs.install()

ADDON_IDS = {"watcher": "service.the.playback.watcher", "skipper": "service.the.edl.skipper"}
PACKAGES = {}
for key, addon_id in ADDON_IDS.items():
    kodi_stubs.load_package(addon_id, "colour_%s_lib" % key)
    PACKAGES[key] = {
        "picker": importlib.import_module("colour_%s_lib.colour_picker" % key),
        "colours": importlib.import_module("colour_%s_lib.colours" % key),
    }

# skin properties each addon's code hands to its popups
PROPERTIES = {
    "watcher": {"still_watching.xml": {"colour_border", "colour_border_solid", "colour_button", "colour_focus"}},
    "skipper": {
        "skip_banner.xml": {"colour_border", "colour_button", "colour_focus"},
        "skip_banner_outro.xml": {"colour_border", "colour_button", "colour_focus"},
        "skip_title_intro.xml": {"colour_accent", "colour_accent_solid"},
        "skip_title_outro.xml": {"colour_accent", "colour_accent_solid"},
    },
}


def addon_dir(key):
    return os.path.join(ADDONS, ADDON_IDS[key])


def po_ids(key):
    path = os.path.join(addon_dir(key), "resources", "language", "resource.language.en_gb", "strings.po")
    with open(path, encoding="utf-8") as handle:
        return set(int(n) for n in re.findall(r'msgctxt "#(\d+)"', handle.read()))


def skin_dir(key):
    return os.path.join(addon_dir(key), "resources", "skins", "default",
                        PACKAGES[key]["colours"].SKIN_RES)


class FakeAddon(object):
    def __init__(self, values=None):
        self.values = dict(values or {})

    def getSetting(self, key):
        if key not in self.values:
            raise KeyError(key)
        return self.values[key]

    def setSetting(self, key, value):
        self.values[key] = value


class PaletteAndValueTests(unittest.TestCase):
    picker = PACKAGES["watcher"]["picker"]

    def test_palette(self):
        colours = self.picker.palette()
        self.assertEqual(len(colours), 450)
        for colour in colours:
            self.assertRegex(colour, r"^[0-9A-F]{6}$")
        for pure in ("FF0000", "00FF00", "0000FF", "FFFF00", "00FFFF", "FF00FF"):
            self.assertIn(pure, colours)
        column = colours[29::30]
        self.assertEqual((column[0], column[-1]), ("FFFFFF", "000000"))

    def test_normalise(self):
        self.assertEqual(self.picker.normalise("ff4fc3f7", "X"), "FF4FC3F7")
        self.assertEqual(self.picker.normalise("#80ff0000", "X"), "80FF0000")
        for bad in ("", None, "red", "FF12", "FF1122334", "GGGGGGGG"):
            self.assertEqual(self.picker.normalise(bad, "DEF"), "DEF")

    def test_split_compose(self):
        self.assertEqual(self.picker.split("80FF0000"), (128, "FF0000"))
        self.assertEqual(self.picker.compose(128, "ff0000"), "80FF0000")
        self.assertEqual(self.picker.compose(300, "FF0000"), "FFFF0000")
        self.assertEqual(self.picker.compose(-5, "FF0000"), "00FF0000")

    def test_opacity_steps(self):
        alpha, seen = 255, []
        for _ in range(6):
            alpha = self.picker.next_opacity(alpha)
            seen.append(self.picker.percent_of(alpha))
        self.assertEqual(seen, [75, 50, 25, 10, 100, 75])
        self.assertEqual(self.picker.percent_of(self.picker.next_opacity(0x33)), 10)
        self.assertEqual(self.picker.percent_of(self.picker.next_opacity(0)), 100)
        for percent in self.picker.OPACITY_STEPS:
            self.assertEqual(self.picker.percent_of(self.picker.alpha_for_percent(percent)), percent)

    def test_solid_copy_of_a_colour_for_text(self):
        props = self.picker.colour_properties({"colour_border": "334FC3F7"})
        self.assertEqual(props, {"colour_border": "334FC3F7", "colour_border_solid": "FF4FC3F7"})


class PerAddonTests(unittest.TestCase):
    def each(self):
        for key in ADDON_IDS:
            yield key, PACKAGES[key]["picker"], PACKAGES[key]["colours"]

    def test_defaults_when_nothing_is_set(self):
        for key, picker, colours in self.each():
            result = picker.read_colours(FakeAddon())
            self.assertEqual(result, {k: v[0] for k, v in colours.COLOURS.items()}, key)

    def test_valid_and_bad_values(self):
        for key, picker, colours in self.each():
            first = next(iter(colours.COLOURS))
            default = colours.COLOURS[first][0]
            self.assertEqual(picker.read_colours(FakeAddon({first: "#80ff0000"}))[first], "80FF0000", key)
            for bad in ("", "red", "FF12", None):
                self.assertEqual(picker.read_colours(FakeAddon({first: bad}))[first], default, (key, bad))

    def test_reset_all_writes_every_default(self):
        for key, picker, colours in self.each():
            addon = FakeAddon()
            picker.reset_all(addon)
            self.assertEqual(addon.values, {k: v[0] for k, v in colours.COLOURS.items()}, key)

    def test_defaults_are_eight_hex_digits(self):
        for key, _picker, colours in self.each():
            for setting_id, (default, heading) in colours.COLOURS.items():
                self.assertRegex(default, r"^[0-9A-F]{8}$", setting_id)
                self.assertIn(heading, po_ids(key), setting_id)

    def test_skipper_defaults_are_todays_look(self):
        c = PACKAGES["skipper"]["colours"].COLOURS
        expected = {
            "colour_intro_border": "33FFFFFF", "colour_intro_button": "FF2A2A2A",
            "colour_intro_focus": "FF1DB954", "colour_intro_accent": "FF00BFFF",
            "colour_outro_border": "339E7CFF", "colour_outro_button": "FF2A2A2A",
            "colour_outro_focus": "FF7C4DFF", "colour_outro_accent": "FF7C4DFF"}
        self.assertEqual({k: v[0] for k, v in c.items()}, expected)

    def test_watcher_defaults_are_todays_look(self):
        c = PACKAGES["watcher"]["colours"].COLOURS
        self.assertEqual({k: v[0] for k, v in c.items()},
                         {"colour_border": "FF4FC3F7", "colour_button": "FF2A2A2A", "colour_focus": "FF4FC3F7"})

    def test_skipper_popup_colours_are_split_by_kind(self):
        colours = PACKAGES["skipper"]["colours"]
        values = {k: v[0] for k, v in colours.COLOURS.items()}
        intro = colours.popup_colours(values, "intro")
        outro = colours.popup_colours(values, "outro")
        self.assertEqual(set(intro), {"colour_border", "colour_button", "colour_focus", "colour_accent"})
        self.assertEqual(intro["colour_focus"], "FF1DB954")
        self.assertEqual(outro["colour_focus"], "FF7C4DFF")


class SettingsXmlTests(unittest.TestCase):
    def test_every_colour_has_a_row_and_a_choose_button(self):
        for key in ADDON_IDS:
            root = ET.parse(os.path.join(addon_dir(key), "resources", "settings.xml")).getroot()
            settings = {s.get("id"): s for s in root.iter("setting")}
            colours = PACKAGES[key]["colours"].COLOURS
            for setting_id, (default, _heading) in colours.items():
                row = settings[setting_id]
                self.assertEqual(row.get("type"), "string")
                self.assertEqual(row.find("default").text, default)
                self.assertEqual(row.find("control").get("type"), "edit")
                button = settings["pick_" + setting_id[len("colour_"):]]
                self.assertEqual(button.get("type"), "action")
                self.assertEqual(button.find("control/close").text, "true")
                self.assertEqual(button.find("data").text,
                                 "RunScript(%s,pick,%s)" % (ADDON_IDS[key], setting_id))
            self.assertEqual(settings["pick_reset"].find("data").text,
                             "RunScript(%s,reset)" % ADDON_IDS[key])
            picks = [i for i in settings if i.startswith("pick_") and i != "pick_reset"]
            self.assertEqual(len(picks), len(colours), key)

    def test_ids_are_unique_and_dependencies_exist(self):
        for key in ADDON_IDS:
            root = ET.parse(os.path.join(addon_dir(key), "resources", "settings.xml")).getroot()
            ids = [s.get("id") for s in root.iter("setting")]
            self.assertEqual(len(ids), len(set(ids)), key)
            for dep in root.iter("dependency"):
                self.assertIn(dep.get("setting"), ids, key)

    def test_every_label_and_help_exists_in_strings(self):
        for key in ADDON_IDS:
            strings = po_ids(key)
            root = ET.parse(os.path.join(addon_dir(key), "resources", "settings.xml")).getroot()
            for element in root.iter():
                for attribute in ("label", "help"):
                    value = element.get(attribute)
                    if value and value.isdigit():
                        self.assertIn(int(value), strings, (key, value))
                if element.tag == "heading" and element.text and element.text.isdigit():
                    self.assertIn(int(element.text), strings, (key, element.text))
            for number in range(30230, 30240):
                self.assertIn(number, strings, (key, number))

    def test_groups_layout(self):
        expected = {
            "watcher": {"general": ["enabled"], "when": ["ask_mode", "trigger_every", "notify_seconds",
                                                         "fixed_minutes_long", "fixed_minutes_short"],
                        "prompt": ["countdown_seconds", "stop_on_timeout", "snooze_minutes"]},
            "skipper": {"general": ["enabled", "intro_mode", "outro_mode"],
                        "popups": ["popup_timeout", "title_card"]},
        }
        for key, categories in expected.items():
            root = ET.parse(os.path.join(addon_dir(key), "resources", "settings.xml")).getroot()
            found = {c.get("id"): [s.get("id") for s in c.iter("setting")] for c in root.iter("category")}
            for category, ids in categories.items():
                self.assertEqual(found[category], ids, (key, category))
            self.assertIn("colours", found)


class FilesTests(unittest.TestCase):
    def test_script_entry_point(self):
        for key in ADDON_IDS:
            root = ET.parse(os.path.join(addon_dir(key), "addon.xml")).getroot()
            points = {e.get("point"): e.get("library") for e in root.iter("extension")}
            self.assertEqual(points["xbmc.python.script"], "picker.py", key)
            self.assertIn("xbmc.service", points)
            self.assertTrue(os.path.exists(os.path.join(addon_dir(key), "picker.py")))

    def test_picker_skin_has_the_controls_the_code_uses(self):
        for key in ADDON_IDS:
            picker = PACKAGES[key]["picker"]
            root = ET.parse(os.path.join(skin_dir(key), "colour_picker.xml")).getroot()
            ids = {int(c.get("id")) for c in root.iter("control") if c.get("id")}
            for needed in (picker.GRID_ID, picker.BUTTON_OK, picker.BUTTON_CANCEL, picker.BUTTON_OPACITY,
                           picker.BUTTON_CODE, picker.BUTTON_RESET, 200):
                self.assertIn(needed, ids, key)
            self.assertTrue(os.path.exists(os.path.join(addon_dir(key), "resources", "skins", "default",
                                                        "media", "checker.png")), key)

    def test_popup_skins_only_use_properties_the_code_sets(self):
        for key, files in PROPERTIES.items():
            for name, allowed in files.items():
                with open(os.path.join(skin_dir(key), name), encoding="utf-8") as handle:
                    text = handle.read()
                used = set(re.findall(r"Window\.Property\((colour_[a-z_]+)\)", text))
                self.assertTrue(used, name)
                self.assertTrue(used <= allowed, (name, used - allowed))

    def test_defaults_are_not_hard_coded_any_more(self):
        banned = {"still_watching.xml": ("FF4FC3F7",),
                  "skip_banner.xml": ("33FFFFFF", "FF1DB954"),
                  "skip_banner_outro.xml": ("339E7CFF", "FF7C4DFF"),
                  "skip_title_intro.xml": ("FF00BFFF",),
                  "skip_title_outro.xml": ("FF7C4DFF",)}
        for key, files in PROPERTIES.items():
            for name in files:
                with open(os.path.join(skin_dir(key), name), encoding="utf-8") as handle:
                    text = handle.read()
                for colour in banned[name]:
                    self.assertNotIn(colour, text, (name, colour))


if __name__ == "__main__":
    unittest.main()
