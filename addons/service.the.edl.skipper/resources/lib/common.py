# -*- coding: utf-8 -*-
"""Shared helpers: addon handle, logging and localised strings."""
import xbmc
import xbmcaddon
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))


def log(message, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, message), level)


def tr(string_id, *args):
    """Localised string from resources/language, optionally %-formatted."""
    text = ADDON.getLocalizedString(string_id)
    return text % args if args else text
