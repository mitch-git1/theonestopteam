# -*- coding: utf-8 -*-
"""The Playback Watcher: asks "Are you still watching?" during binge sessions."""
import math
import time
import traceback

import xbmc
import xbmcvfs

from . import edl
from .common import ADDON_PATH, log
from .logic import BingeTracker, should_prompt
from .settings import Settings, SettingsMonitor
from .ui import RESULT_CONTINUE, RESULT_SNOOZE, RESULT_STOP, StillWatchingDialog

TICK_SECONDS = 1.0
DIALOG_POLL_SECONDS = 0.25
_UNKNOWN = object()  # "EDL not looked up yet" (None means "looked up, no outro")


class WatcherPlayer(xbmc.Player):
    """Forwards player events to the controller."""

    def __init__(self, controller):
        super(WatcherPlayer, self).__init__()
        self._controller = controller

    def onAVStarted(self):
        self._controller.on_av_started()

    def onPlayBackStopped(self):
        self._controller.on_stopped()

    def onPlayBackEnded(self):
        self._controller.on_ended()

    def onPlayBackError(self):
        self._controller.on_ended()


class WatcherService(object):
    def __init__(self):
        self.settings = Settings()
        self.monitor = SettingsMonitor(self.settings)
        self.tracker = BingeTracker()
        self.player = WatcherPlayer(self)
        self._prompted = False
        self._outro_start = _UNKNOWN

    # ----------------------------------------------------------- player events
    def on_av_started(self):
        self._prompted = False
        self._outro_start = _UNKNOWN
        if not self.settings.enabled or not self.player.isPlayingVideo():
            return
        if not xbmc.getInfoLabel("VideoPlayer.TVShowTitle"):
            self.tracker.stopped()  # a movie or other video: the TV binge is over
            return
        try:
            media_id = self.player.getPlayingFile()
        except RuntimeError:
            return
        log("Episode started (count = %d)" % self.tracker.episode_started(media_id))

    def on_ended(self):
        self.tracker.playback_ended()

    def on_stopped(self):
        self.tracker.stopped()
        self._prompted = False

    # -------------------------------------------------------------- main loop
    def run(self):
        log("Service started")
        while not self.monitor.waitForAbort(TICK_SECONDS):
            try:
                self._tick()
            except Exception:
                log("Unexpected error:\n%s" % traceback.format_exc(), xbmc.LOGERROR)
        log("Service stopped")

    def _tick(self):
        if self._prompted or not self.settings.enabled or self.tracker.is_snoozed():
            return
        if not self.player.isPlayingVideo() or not self.tracker.prompt_due(self.settings.trigger_every):
            return
        try:
            current = self.player.getTime()
            total = self.player.getTotalTime()
            if self._outro_start is _UNKNOWN:
                self._outro_start = self._look_up_outro(self.player.getPlayingFile())
        except RuntimeError:
            return
        if should_prompt(current, total, self._outro_start, self.settings.notify_seconds):
            self._prompted = True
            log("Prompting after episode %d" % self.tracker.count)
            self._prompt()

    @staticmethod
    def _look_up_outro(media_path):
        """Start of the outro from the sidecar EDL, or None. Called once per episode."""
        edl_path = edl.edl_path_for(media_path)
        if not edl_path or not xbmcvfs.exists(edl_path):
            return None
        handle = xbmcvfs.File(edl_path)
        try:
            text = handle.read()
        finally:
            handle.close()
        return edl.first_outro_start(edl.parse_edl(text, on_error=lambda m: log(m, xbmc.LOGWARNING)))

    # ----------------------------------------------------------------- prompt
    def _prompt(self):
        settings = self.settings
        paused_by_us = not xbmc.getCondVisibility("Player.Paused")
        if paused_by_us:
            self.player.pause()  # pause() toggles, so only call it when playing

        dialog = StillWatchingDialog("still_watching.xml", ADDON_PATH, "default", "1080i",
                                     snooze_minutes=settings.snooze_minutes)
        dialog.show()
        result = self._wait_for_answer(dialog, settings.countdown_seconds, settings.stop_on_timeout)
        try:
            dialog.close()
        except Exception:
            pass

        if result is None:  # playback vanished or Kodi is shutting down
            return
        log("Prompt answer: %s" % result)
        if result == RESULT_STOP:
            self.player.stop()
            return
        if result == RESULT_SNOOZE:
            self.tracker.snooze(settings.snooze_minutes)
        if paused_by_us and self.player.isPlayingVideo() and xbmc.getCondVisibility("Player.Paused"):
            self.player.pause()  # resume

    def _wait_for_answer(self, dialog, countdown_seconds, stop_on_timeout):
        """Block until the user answers, the countdown ends or playback goes away."""
        deadline = time.monotonic() + countdown_seconds
        while dialog.result is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return RESULT_STOP if stop_on_timeout else RESULT_CONTINUE
            if not self.player.isPlayingVideo():
                return None
            dialog.set_countdown(int(math.ceil(remaining)), stop_on_timeout)
            if self.monitor.waitForAbort(DIALOG_POLL_SECONDS):
                return None
        return dialog.result
