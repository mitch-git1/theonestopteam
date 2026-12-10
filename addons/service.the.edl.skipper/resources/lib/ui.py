# -*- coding: utf-8 -*-
"""Dialogs. Labels are passed to the skin XML as window properties so every
visible string comes from resources/language (and can be translated)."""
import xbmc
import xbmcgui

from .common import tr

BUTTON_SKIP = 3012
BUTTON_CANCEL = 3014

_CLOSE_ACTIONS = (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU)


def _pad(value):
    try:
        return "%02d" % int(value)
    except (TypeError, ValueError):
        return str(value or "")


def _meta_properties(meta):
    season, episode = meta.get("season", ""), meta.get("episode", "")
    title = meta.get("episodetitle", "")
    code = "S%sE%s" % (_pad(season), _pad(episode)) if season and episode else ""
    return {
        "showtitle": meta.get("showtitle", ""),
        "episodetitle": title,
        "thumbnail": meta.get("thumb", ""),
        "subtitle": tr(30106, season, episode) if season and episode else "",
        "line": " - ".join(part for part in (code, title) if part),
    }


class TitleCardDialog(xbmcgui.WindowXMLDialog):
    """Small "Now watching" / "Up next" card (no buttons)."""

    def __init__(self, *args, **kwargs):
        super(TitleCardDialog, self).__init__(*args)
        self._meta = kwargs.get("meta") or {}
        self._header = kwargs.get("header", "")
        self._colours = kwargs.get("colours") or {}

    def onInit(self):
        for key, value in _meta_properties(self._meta).items():
            self.setProperty(key, value)
        self.setProperty("header", self._header)
        for key, value in self._colours.items():
            self.setProperty(key, value)


class SkipBannerDialog(xbmcgui.WindowXMLDialog):
    """Skip popup. The controller polls ``result``: None, "skip" or "cancel"."""

    def __init__(self, *args, **kwargs):
        super(SkipBannerDialog, self).__init__(*args)
        self._meta = kwargs.get("meta") or {}
        self._segment = kwargs.get("segment", "intro")
        self._colours = kwargs.get("colours") or {}
        self.result = None

    def onInit(self):
        outro = self._segment == "outro"
        properties = _meta_properties(self._meta)
        properties.update({
            "header": tr(30104 if outro else 30103),
            "btn_skip": tr(30101 if outro else 30100),
            "btn_cancel": tr(30102),
        })
        properties.update(self._colours)
        for key, value in properties.items():
            self.setProperty(key, value)
        self.setFocusId(BUTTON_SKIP)

    def set_countdown(self, seconds):
        self.setProperty("countdown_text", tr(30107, seconds))

    def onClick(self, controlId):
        if controlId == BUTTON_SKIP:
            self.result = "skip"
        elif controlId == BUTTON_CANCEL:
            self.result = "cancel"

    def onAction(self, action):
        action_id = action.getId()
        if action_id in _CLOSE_ACTIONS:
            self.result = "cancel"
        elif action_id == xbmcgui.ACTION_STOP:
            self.result = "cancel"
            xbmc.Player().stop()  # the stop key must still stop the video
