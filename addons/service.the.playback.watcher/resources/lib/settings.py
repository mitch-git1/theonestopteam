# -*- coding: utf-8 -*-
"""Cached addon settings, refreshed whenever the user changes them."""
import xbmc
import xbmcaddon

from .colour_picker import read_colours

from .logic import LONG_FIXED_MINUTES_RANGE, MODE_FIXED, MODE_NEAR_END, SHORT_FIXED_MINUTES_RANGE


def _read(getter, key, default):
    try:
        return getter(key)
    except Exception:  # missing or malformed setting: fall back to the default
        return default


def _clamp(value, limits):
    return max(limits[0], min(limits[1], value))


class Settings(object):
    def __init__(self):
        self.reload()

    def reload(self):
        addon = xbmcaddon.Addon()  # fresh instance so we see the latest values
        self.enabled = _read(addon.getSettingBool, "enabled", True)
        self.ask_mode = min(MODE_FIXED, max(MODE_NEAR_END, _read(addon.getSettingInt, "ask_mode", MODE_NEAR_END)))
        self.trigger_every = max(1, _read(addon.getSettingInt, "trigger_every", 3))
        self.notify_seconds = max(5, _read(addon.getSettingInt, "notify_seconds", 30))
        self.fixed_minutes_long = _clamp(_read(addon.getSettingInt, "fixed_minutes_long", 5), LONG_FIXED_MINUTES_RANGE)
        self.fixed_minutes_short = _clamp(_read(addon.getSettingInt, "fixed_minutes_short", 5), SHORT_FIXED_MINUTES_RANGE)
        self.countdown_seconds = max(5, _read(addon.getSettingInt, "countdown_seconds", 30))
        self.stop_on_timeout = _read(addon.getSettingBool, "stop_on_timeout", True)
        self.snooze_minutes = max(1, _read(addon.getSettingInt, "snooze_minutes", 60))
        self.colours = read_colours(addon)


class SettingsMonitor(xbmc.Monitor):
    """xbmc.Monitor that reloads Settings when the user edits them."""

    def __init__(self, settings):
        super(SettingsMonitor, self).__init__()
        self._settings = settings

    def onSettingsChanged(self):
        self._settings.reload()
