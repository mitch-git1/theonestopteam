# -*- coding: utf-8 -*-
"""The Playback Watcher: asks "Are you still watching?" during binge sessions."""
import math
import time
import traceback

import xbmc
import xbmcgui
import xbmcvfs

from . import edl
from .common import ADDON_PATH, log
from .flags import SKIPPER_FLAG, WATCHER_FLAG, FlagBoard
from .logic import (MODE_FIXED, STEP_MISSED, STEP_SHOW, STEP_WAIT, BingeTracker,
                    next_step, prompt_state, trigger_window)
from .settings import Settings, SettingsMonitor
from .colour_picker import colour_properties
from .ui import RESULT_CONTINUE, RESULT_SNOOZE, RESULT_STOP, StillWatchingDialog

TICK_SECONDS = 1.0
DIALOG_POLL_SECONDS = 0.25
HOME_WINDOW_ID = 10000
# Extra result: the skipper needed the screen, so the prompt was closed (INTEROP rule 3).
RESULT_YIELD = "yield"
_UNKNOWN = object()  # "EDL not looked up yet" ((None, None) means "looked up, no markers")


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
        self.flags = FlagBoard(xbmcgui.Window(HOME_WINDOW_ID), WATCHER_FLAG, SKIPPER_FLAG)
        self._prompted = False
        self._markers = _UNKNOWN
        self._waiting = False

    # ----------------------------------------------------------- player events
    def on_av_started(self):
        self._prompted = False
        self._markers = _UNKNOWN
        self._waiting = False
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
        self.flags.lower_flag()

    # -------------------------------------------------------------- main loop
    def run(self):
        log("Service started")
        self.flags.lower_flag()  # drop anything left over from an earlier run
        try:
            while not self.monitor.waitForAbort(TICK_SECONDS):
                try:
                    self._tick()
                except Exception:
                    log("Unexpected error:\n%s" % traceback.format_exc(), xbmc.LOGERROR)
        finally:
            self.flags.lower_flag()
        log("Service stopped")

    def _tick(self):
        settings = self.settings
        if self._prompted or not settings.enabled or self.tracker.is_snoozed():
            return
        mode = settings.ask_mode
        if not self.player.isPlayingVideo() or not self.tracker.prompt_due(settings.trigger_every, mode):
            return
        try:
            current = self.player.getTime()
            total = self.player.getTotalTime()
            intro_end, outro_start = self._markers_for(mode)
        except RuntimeError:
            return
        state = prompt_state(mode, current, total, intro_end, outro_start, settings.notify_seconds,
                             settings.fixed_minutes_long, settings.fixed_minutes_short)
        step = next_step(state, self.flags.other_busy())
        if step == STEP_WAIT:
            if not self._waiting:
                self._waiting = True
                log("Prompt is due but the skipper is busy: waiting for it to finish (%s)"
                    % self._where(mode, current, total, intro_end, outro_start))
            return
        if step == STEP_MISSED:
            self._prompted = True
            self.tracker.mark_owed()
            log("No prompt in episode %d (its time has passed); it stays owed (%s)"
                % (self.tracker.count, self._where(mode, current, total, intro_end, outro_start)))
        elif step == STEP_SHOW:
            self._prompted = True
            self.tracker.prompt_shown()
            log("Prompting after episode %d (%s)"
                % (self.tracker.count, self._where(mode, current, total, intro_end, outro_start)))
            self._prompt()

    def _where(self, mode, current, total, intro_end, outro_start):
        """Short text for the log: the mode, the playback position and the prompt window."""
        settings = self.settings
        window = trigger_window(mode, current, total, intro_end, outro_start, settings.notify_seconds,
                                settings.fixed_minutes_long, settings.fixed_minutes_short)
        if window is None:
            return "mode %d, at %.0f s" % (mode, current)
        return "mode %d, at %.0f s, window %.0f-%.0f s from %s" % (mode, current, window[0], window[1], window[2])

    def _markers_for(self, mode):
        """(intro end, outro start) from the sidecar EDL; (None, None) when there is none.

        Fixed-time mode ignores EDL files, so it never reads one. The file is read
        at most once per episode.
        """
        if mode == MODE_FIXED:
            return None, None
        if self._markers is _UNKNOWN:
            self._markers = self._look_up_markers(self.player.getPlayingFile())
        return self._markers

    @staticmethod
    def _look_up_markers(media_path):
        """(intro end, outro start) from the sidecar EDL, each None if missing."""
        edl_path = edl.edl_path_for(media_path)
        if not edl_path or not xbmcvfs.exists(edl_path):
            return None, None
        handle = xbmcvfs.File(edl_path)
        try:
            text = handle.read()
        finally:
            handle.close()
        segments = edl.parse_edl(text, on_error=lambda m: log(m, xbmc.LOGWARNING))
        return edl.first_intro_end(segments), edl.first_outro_start(segments)

    # ----------------------------------------------------------------- prompt
    def _prompt(self):
        settings = self.settings
        paused_by_us = not xbmc.getCondVisibility("Player.Paused")
        if paused_by_us:
            self.player.pause()  # pause() toggles, so only call it when playing

        self.flags.raise_flag()
        dialog = StillWatchingDialog("still_watching.xml", ADDON_PATH, "default", "1080i",
                                     snooze_minutes=settings.snooze_minutes,
                                     colours=colour_properties(settings.colours))
        try:
            dialog.show()
            result = self._wait_for_answer(dialog, settings.countdown_seconds, settings.stop_on_timeout)
        finally:
            try:
                dialog.close()
            except Exception:
                pass
            self.flags.lower_flag()

        if result is None:  # playback vanished or Kodi is shutting down
            return
        log("Prompt answer: %s" % result)
        if result == RESULT_YIELD:
            self.tracker.mark_owed()  # closed for the skipper: still owed (INTEROP rule 5)
        elif result == RESULT_STOP:
            self.player.stop()
            return
        elif result == RESULT_SNOOZE:
            self.tracker.snooze(settings.snooze_minutes)
        if paused_by_us and self.player.isPlayingVideo() and xbmc.getCondVisibility("Player.Paused"):
            self.player.pause()  # resume (only if it was us who paused)

    def _wait_for_answer(self, dialog, countdown_seconds, stop_on_timeout):
        """Block until the user answers, the countdown ends or playback goes away."""
        deadline = time.monotonic() + countdown_seconds
        while dialog.result is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return RESULT_STOP if stop_on_timeout else RESULT_CONTINUE
            if not self.player.isPlayingVideo():
                return None
            self.flags.raise_flag()
            if self.flags.other_busy():
                log("The skipper needs the screen: closing the prompt")
                return RESULT_YIELD
            dialog.set_countdown(int(math.ceil(remaining)), stop_on_timeout)
            if self.monitor.waitForAbort(DIALOG_POLL_SECONDS):
                return None
        return dialog.result
