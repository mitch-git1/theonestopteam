# -*- coding: utf-8 -*-
"""Cached addon settings, refreshed whenever the user changes them."""
import xbmc
import xbmcaddon

from .colour_picker import read_colours

MODE_OFF = 0
MODE_POPUP = 1
MODE_AUTO = 2


def _read(getter, key, default):
    try:
        return getter(key)
    except Exception:  # missing or malformed setting: fall back to the default
        return default


class Settings(object):
    def __init__(self):
        self.reload()

    def reload(self):
        addon = xbmcaddon.Addon()  # fresh instance so we see the latest values
        self.enabled = _read(addon.getSettingBool, "enabled", True)
        self.intro_mode = _read(addon.getSettingInt, "intro_mode", MODE_POPUP)
        self.outro_mode = _read(addon.getSettingInt, "outro_mode", MODE_POPUP)
        self.popup_timeout = max(1, _read(addon.getSettingInt, "popup_timeout", 5))
        self.title_card = _read(addon.getSettingBool, "title_card", True)
        self.colours = read_colours(addon)

    def mode_for(self, kind):
        return self.outro_mode if kind == "outro" else self.intro_mode


class SettingsMonitor(xbmc.Monitor):
    """xbmc.Monitor that reloads Settings when the user edits them."""

    def __init__(self, settings):
        super(SettingsMonitor, self).__init__()
        self._settings = settings

    def onSettingsChanged(self):
        self._settings.reload()
