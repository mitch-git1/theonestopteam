# -*- coding: utf-8 -*-
"""The "Are you still watching?" dialog.

Every visible string is handed to the skin as a window property so it comes
from resources/language and can be translated.
"""
import xbmcgui

from .common import tr

BUTTON_CONTINUE = 2001
BUTTON_STOP = 2002
BUTTON_SNOOZE = 2003

RESULT_CONTINUE = "continue"
RESULT_STOP = "stop"
RESULT_SNOOZE = "snooze"


class StillWatchingDialog(xbmcgui.WindowXMLDialog):
    """Shown non-modally; the controller polls ``result`` (None until answered)."""

    def __init__(self, *args, **kwargs):
        super(StillWatchingDialog, self).__init__(*args)
        self._snooze_minutes = kwargs.get("snooze_minutes", 60)
        self._colours = kwargs.get("colours") or {}
        self.result = None

    def onInit(self):
        self.setProperty("title", tr(30100))
        self.setProperty("btn_continue", tr(30101))
        self.setProperty("btn_stop", tr(30102))
        self.setProperty("btn_snooze", tr(30103, self._snooze_minutes))
        for key, value in self._colours.items():
            self.setProperty(key, value)
        self.setFocusId(BUTTON_CONTINUE)

    def set_countdown(self, seconds, will_stop):
        self.setProperty("countdown_text", tr(30104 if will_stop else 30105, seconds))

    def onClick(self, controlId):
        if controlId == BUTTON_CONTINUE:
            self.result = RESULT_CONTINUE
        elif controlId == BUTTON_STOP:
            self.result = RESULT_STOP
        elif controlId == BUTTON_SNOOZE:
            self.result = RESULT_SNOOZE

    def onAction(self, action):
        action_id = action.getId()
        if action_id in (xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU):
            self.result = RESULT_CONTINUE  # dismissing the dialog means "yes, I'm here"
        elif action_id == xbmcgui.ACTION_STOP:
            self.result = RESULT_STOP
