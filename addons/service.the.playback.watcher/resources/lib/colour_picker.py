# -*- coding: utf-8 -*-
"""A big colour picker: one grid of solid colours plus an opacity control.

Identical copy in both addons (a test checks it). Started from the addon
settings through picker.py. Everything that differs between the addons is in
colours.py. A colour is stored as eight hex digits, AARRGGBB (two for opacity,
then red, green and blue).
"""
import colorsys
import re

import xbmc
import xbmcaddon
import xbmcgui

from .colours import COLOURS, SKIN, SKIN_RES
from .common import ADDON_ID, ADDON_PATH, log, tr

COLUMNS = 30
ROWS = 15
OPACITY_STEPS = (100, 75, 50, 25, 10)

GRID_ID = 100
BUTTON_OK = 201
BUTTON_CANCEL = 202
BUTTON_OPACITY = 203
BUTTON_CODE = 204
BUTTON_RESET = 205

_HEX8 = re.compile(r"^[0-9A-Fa-f]{8}$")


# ------------------------------------------------------------------ helpers
def normalise(value, default):
    """An AARRGGBB colour (upper case, any leading # removed), else the default."""
    value = (value or "").strip().lstrip("#")
    return value.upper() if _HEX8.match(value) else default


def read_colours(addon):
    """{setting id: AARRGGBB} for every colour setting; bad values give the default."""
    colours = {}
    for setting_id, (default, _heading) in COLOURS.items():
        try:
            raw = addon.getSetting(setting_id)
        except Exception:  # missing or malformed setting: use the default
            raw = ""
        colours[setting_id] = normalise(raw, default)
    return colours


def colour_properties(colours):
    """Window properties for a skin: each colour, plus ``<name>_solid`` (opacity
    forced to FF) for text that should follow a colour but stay readable."""
    properties = {}
    for name, value in colours.items():
        properties[name] = value
        properties[name + "_solid"] = "FF" + value[2:]
    return properties


def split(value):
    """'80FF0000' -> (128, 'FF0000')."""
    return int(value[:2], 16), value[2:].upper()


def compose(alpha, rgb):
    return "%02X%s" % (max(0, min(255, alpha)), rgb.upper())


def alpha_for_percent(percent):
    return int(round(percent * 255 / 100.0))


def percent_of(alpha):
    return int(round(alpha * 100 / 255.0))


def next_opacity(alpha):
    """The alpha of the next opacity step after the one nearest to ``alpha``."""
    percent = alpha * 100.0 / 255
    nearest = min(range(len(OPACITY_STEPS)), key=lambda i: abs(OPACITY_STEPS[i] - percent))
    return alpha_for_percent(OPACITY_STEPS[(nearest + 1) % len(OPACITY_STEPS)])


def _hex(hue, lightness, saturation):
    red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
    return "%02X%02X%02X" % (round(red * 255), round(green * 255), round(blue * 255))


def palette():
    """COLUMNS x ROWS solid colours (RRGGBB), row by row.

    Hues run across in steps of 12 degrees (so pure red, yellow, green, cyan, blue
    and magenta are all in the grid), light to dark runs down with the pure
    colours in the middle row, and the last column runs white to black.
    """
    middle = ROWS // 2
    colours = []
    for row in range(ROWS):
        if row <= middle:
            lightness = 0.5 + (middle - row) * (0.45 / middle)
        else:
            lightness = 0.5 - (row - middle) * (0.40 / (ROWS - 1 - middle))
        for column in range(COLUMNS - 1):
            colours.append(_hex(column / 30.0, lightness, 1.0))
        colours.append(_hex(0, 1.0 - row / float(ROWS - 1), 0))
    return colours


# ------------------------------------------------------------------- dialog
class ColourPickerDialog(xbmcgui.WindowXMLDialog):
    """Modal. ``result`` is the chosen AARRGGBB, or None when cancelled."""

    def __init__(self, *args, **kwargs):
        super(ColourPickerDialog, self).__init__(*args)
        self._heading = kwargs.get("heading", "")
        self._default = kwargs["default"]
        self._current = kwargs["current"]
        self.alpha, self.rgb = split(self._current)
        self.result = None

    def onInit(self):
        self.setProperty("heading", self._heading)
        self.setProperty("btn_ok", tr(30230))
        self.setProperty("btn_cancel", tr(30231))
        self.setProperty("btn_code", tr(30233))
        self.setProperty("btn_reset", tr(30234))
        self.setProperty("label_current", tr(30237))
        self.setProperty("label_new", tr(30238))
        self.setProperty("current_colour", self._current)
        items = []
        for rgb in palette():
            item = xbmcgui.ListItem("")
            item.setProperty("swatch", "FF" + rgb)
            item.setProperty("rgb", rgb)
            items.append(item)
        self.getControl(GRID_ID).addItems(items)
        self._refresh()
        self.setFocusId(GRID_ID)

    def _value(self):
        return compose(self.alpha, self.rgb)

    def _refresh(self):
        self.setProperty("new_colour", self._value())
        self.setProperty("code_text", tr(30239, self._value()))
        self.setProperty("btn_opacity", tr(30232, percent_of(self.alpha)))

    def onClick(self, controlId):
        if controlId == GRID_ID:
            item = self.getControl(GRID_ID).getSelectedItem()
            if item is not None:
                self.rgb = item.getProperty("rgb")
                self._refresh()
        elif controlId == BUTTON_OPACITY:
            self.alpha = next_opacity(self.alpha)
            self._refresh()
        elif controlId == BUTTON_CODE:
            text = xbmcgui.Dialog().input(tr(30235), defaultt=self._value(), type=xbmcgui.INPUT_ALPHANUM)
            if text:
                value = normalise(text, "")
                if value:
                    self.alpha, self.rgb = split(value)
                    self._refresh()
                else:
                    xbmcgui.Dialog().notification(tr(30235), tr(30236), xbmcgui.NOTIFICATION_INFO, 4000)
        elif controlId == BUTTON_RESET:
            self.alpha, self.rgb = split(self._default)
            self._refresh()
        elif controlId == BUTTON_OK:
            self.result = self._value()
            self.close()
        elif controlId == BUTTON_CANCEL:
            self.close()

    def onAction(self, action):
        if action.getId() in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.close()


# --------------------------------------------------------------- entry point
def reset_all(addon):
    for setting_id, (default, _heading) in COLOURS.items():
        addon.setSetting(setting_id, default)


def main(args):
    """picker.py: ``pick <setting id>``, ``reset``, or nothing (just open the settings)."""
    addon = xbmcaddon.Addon()
    command = args[0] if args else ""
    if command == "pick" and len(args) > 1 and args[1] in COLOURS:
        setting_id = args[1]
        default, heading_id = COLOURS[setting_id]
        current = normalise(addon.getSetting(setting_id), default)
        dialog = ColourPickerDialog("colour_picker.xml", ADDON_PATH, SKIN, SKIN_RES,
                                    heading=tr(heading_id), default=default, current=current)
        dialog.doModal()
        result = dialog.result
        del dialog
        if result:
            addon.setSetting(setting_id, result)
            log("Colour picker: %s = %s" % (setting_id, result))
    elif command == "reset":
        reset_all(addon)
        log("Colour picker: all colours reset")
    xbmc.sleep(300)  # let the settings window finish closing, then bring it back
    xbmc.executebuiltin("Addon.OpenSettings(%s)" % ADDON_ID)
