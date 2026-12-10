# -*- coding: utf-8 -*-
"""The colour settings of this addon (the picker code in colour_picker.py is shared)."""
SKIN, SKIN_RES = "default", "720p"

# setting id -> (default AARRGGBB, string id of the picker heading)
COLOURS = {
    "colour_intro_border": ("33FFFFFF", 30240),
    "colour_intro_button": ("FF2A2A2A", 30241),
    "colour_intro_focus": ("FF1DB954", 30242),
    "colour_intro_accent": ("FF00BFFF", 30243),
    "colour_outro_border": ("339E7CFF", 30244),
    "colour_outro_button": ("FF2A2A2A", 30245),
    "colour_outro_focus": ("FF7C4DFF", 30246),
    "colour_outro_accent": ("FF7C4DFF", 30247),
}


def popup_colours(colours, kind):
    """The colours of one popup or card (kind is "intro" or "outro") under the
    names the skins use: colour_border, colour_button, colour_focus, colour_accent."""
    prefix = "colour_%s_" % kind
    return {"colour_" + key[len(prefix):]: value for key, value in colours.items()
            if key.startswith(prefix)}
