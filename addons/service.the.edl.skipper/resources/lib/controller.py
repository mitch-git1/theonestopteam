# -*- coding: utf-8 -*-
"""The EDL Skipper: watches playback and skips or offers to skip intros/outros."""
import math
import time
import traceback

import xbmc
import xbmcgui
import xbmcvfs

from . import edl, library
from .common import ADDON_PATH, log, tr
from .settings import MODE_AUTO, MODE_OFF, MODE_POPUP, Settings, SettingsMonitor
from .ui import SkipBannerDialog, TitleCardDialog

POLL_SECONDS = 0.2
AUTO_NOTICE_SECONDS = 3.0      # "Skipping in 3.. 2.. 1.." before an automatic skip
OUTRO_CARD_LEAD_SECONDS = 3.5  # show the "Up next" card this long before an automatic outro skip
TITLE_CARD_SECONDS = 3.0       # how long the card stays after an automatic intro skip
MIN_REMAINING_SECONDS = 1.0    # a segment that is almost over is not worth skipping
SKIN, RESOLUTION = "default", "720p"


class _Popup(object):
    def __init__(self, dialog, segment, deadline):
        self.dialog = dialog
        self.segment = segment
        self.deadline = deadline


class SkipperPlayer(xbmc.Player):
    """Forwards player events to the controller."""

    def __init__(self, controller):
        super(SkipperPlayer, self).__init__()
        self._controller = controller

    def onAVStarted(self):
        self._controller.on_av_started()

    def onPlayBackStopped(self):
        self._controller.on_playback_finished()

    def onPlayBackEnded(self):
        self._controller.on_playback_finished()

    def onPlayBackError(self):
        self._controller.on_playback_finished()


class SkipperService(object):
    def __init__(self):
        self.settings = Settings()
        self.monitor = SettingsMonitor(self.settings)
        self.player = SkipperPlayer(self)
        self._reset()

    # ------------------------------------------------------------------ state
    def _reset(self):
        self.segments = []
        self.handled = set()
        self.notified = set()
        self.meta = {}
        self.next_meta = None
        self.popup = None
        self.outro_card = None
        self.title_card = None  # (dialog, hide_at)

    def _close_dialog(self, dialog):
        if dialog is None:
            return
        try:
            dialog.close()
        except Exception:  # window already gone
            pass

    def _close_all(self):
        if self.popup:
            self._close_dialog(self.popup.dialog)
        self._close_dialog(self.outro_card)
        if self.title_card:
            self._close_dialog(self.title_card[0])

    # ----------------------------------------------------------- player events
    def on_av_started(self):
        self._close_all()
        self._reset()
        if not self.settings.enabled or not self.player.isPlayingVideo():
            return
        try:
            media_path = self.player.getPlayingFile()
        except RuntimeError:
            return
        edl_path = edl.edl_path_for(media_path)
        if not edl_path or not xbmcvfs.exists(edl_path):
            return

        self.segments = edl.parse_edl(self._read_text(edl_path), on_error=lambda m: log(m, xbmc.LOGWARNING))
        if not self.segments:
            return
        log("Segments found: %s" % ", ".join("%s %.1f-%.1f" % s for s in self.segments))
        self.meta = library.current_metadata()
        if any(s.kind == "outro" for s in self.segments) and self.settings.outro_mode != MODE_OFF:
            self.next_meta = library.next_episode_metadata()

    def on_playback_finished(self):
        self._close_all()
        self._reset()

    @staticmethod
    def _read_text(path):
        handle = xbmcvfs.File(path)
        try:
            return handle.read()
        finally:
            handle.close()

    # -------------------------------------------------------------- main loop
    def run(self):
        log("Service started")
        while not self.monitor.waitForAbort(POLL_SECONDS):
            try:
                self._tick()
            except Exception:
                log("Unexpected error:\n%s" % traceback.format_exc(), xbmc.LOGERROR)
        self._close_all()
        log("Service stopped")

    def _tick(self):
        playing = self.player.isPlayingVideo()
        self._update_dialogs(playing)
        if not (playing and self.segments and self.settings.enabled):
            return
        try:
            position = self.player.getTime()
        except RuntimeError:
            return

        for segment in self.segments:
            if segment.key in self.handled:
                continue
            mode = self.settings.mode_for(segment.kind)
            if mode == MODE_OFF:
                continue
            if position >= segment.end - MIN_REMAINING_SECONDS:
                self._mark_done(segment)  # already past it (e.g. resumed late)
            elif mode == MODE_AUTO:
                if position < segment.start:
                    self._prepare_auto_skip(segment, position)
                else:
                    self._auto_skip(segment)
            elif mode == MODE_POPUP and position >= segment.start and self.popup is None:
                self._open_popup(segment)

    def _mark_done(self, segment):
        self.handled.add(segment.key)
        if segment.kind == "outro" and self.outro_card:
            self._close_dialog(self.outro_card)
            self.outro_card = None

    # -------------------------------------------------------------- auto skip
    def _prepare_auto_skip(self, segment, position):
        until = segment.start - position
        if segment.start > AUTO_NOTICE_SECONDS and 0 < until <= AUTO_NOTICE_SECONDS:
            step = max(1, int(math.ceil(until)))
            marker = (segment.key, step)
            if marker not in self.notified:
                self.notified.add(marker)
                heading = tr(30108 if segment.kind == "intro" else 30109)
                xbmcgui.Dialog().notification(heading, tr(30110, step), xbmcgui.NOTIFICATION_INFO, 1000, False)
        if (segment.kind == "outro" and self.settings.title_card and self.outro_card is None
                and 0 < until <= OUTRO_CARD_LEAD_SECONDS):
            self.outro_card = self._show_card("skip_title_outro.xml", self.next_meta or self.meta, tr(30104))

    def _auto_skip(self, segment):
        log("Auto-skipping %s" % segment.kind)
        self._seek_to(segment.end)
        self._mark_done(segment)
        if segment.kind == "intro" and self.settings.title_card:
            card = self._show_card("skip_title_intro.xml", self.meta, tr(30105))
            self.title_card = (card, time.monotonic() + TITLE_CARD_SECONDS)

    def _show_card(self, xml_name, meta, header):
        card = TitleCardDialog(xml_name, ADDON_PATH, SKIN, RESOLUTION, meta=meta, header=header)
        card.show()
        return card

    def _seek_to(self, position):
        try:
            total = self.player.getTotalTime()
            if total > 1 and position > total - 0.5:
                position = total - 0.5  # never seek beyond the end of the file
            self.player.seekTime(position)
        except RuntimeError:
            pass  # playback ended while we were deciding

    # ------------------------------------------------------------------ popup
    def _open_popup(self, segment):
        outro = segment.kind == "outro"
        dialog = SkipBannerDialog(
            "skip_banner_outro.xml" if outro else "skip_banner.xml",
            ADDON_PATH, SKIN, RESOLUTION,
            meta=(self.next_meta or self.meta) if outro else self.meta,
            segment=segment.kind,
        )
        dialog.show()
        self.popup = _Popup(dialog, segment, time.monotonic() + self.settings.popup_timeout)

    def _update_dialogs(self, playing):
        now = time.monotonic()
        if self.title_card and (now >= self.title_card[1] or not playing):
            self._close_dialog(self.title_card[0])
            self.title_card = None

        popup = self.popup
        if popup is None:
            return
        result = popup.dialog.result
        position = None
        if playing:
            try:
                position = self.player.getTime()
            except RuntimeError:
                playing = False
        segment_over = position is not None and position >= popup.segment.end - MIN_REMAINING_SECONDS
        if result is None and playing and not segment_over and now < popup.deadline:
            popup.dialog.set_countdown(max(1, int(math.ceil(popup.deadline - now))))
            return

        self._close_dialog(popup.dialog)
        self.popup = None
        self.handled.add(popup.segment.key)
        if result == "skip" and playing:
            log("Skipping %s on request" % popup.segment.kind)
            self._seek_to(popup.segment.end)
