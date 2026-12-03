# -*- coding: utf-8 -*-
"""Binge tracking logic for The Playback Watcher (no Kodi dependencies)."""
import time

# Never prompt during the first few seconds of playback.
MIN_ELAPSED_SECONDS = 5.0


def trigger_reference(current, total, outro_start):
    """The point in the video the prompt is timed against.

    That is the start of the outro when an EDL provides one that is still ahead
    of us, otherwise the end of the video.
    """
    if outro_start is not None and current < outro_start:
        return min(outro_start, total)
    return total


def should_prompt(current, total, outro_start, notify_seconds):
    """True when we are inside the "notify_seconds before the end" window."""
    if total <= 0 or current < MIN_ELAPSED_SECONDS:
        return False
    remaining = trigger_reference(current, total, outro_start) - current
    return 0 < remaining <= notify_seconds


class BingeTracker(object):
    """Counts consecutive episodes and handles snoozing.

    The clock is injectable so the behaviour can be tested without sleeping.
    """

    def __init__(self, idle_reset_seconds=30 * 60, clock=time.monotonic):
        self._clock = clock
        self._idle_reset = idle_reset_seconds
        self.count = 0
        self._last_id = None
        self._active = False
        self._ended_at = None
        self._snooze_until = None

    def episode_started(self, media_id):
        """Register a playback start and return the running episode count."""
        now = self._clock()
        if self._ended_at is not None and now - self._ended_at > self._idle_reset:
            self.count = 0  # long break since the last episode: new session
        self._ended_at = None
        if self._active and media_id == self._last_id:
            return self.count  # duplicate start callback for the same playback
        self.count += 1
        self._last_id = media_id
        self._active = True
        return self.count

    def playback_ended(self):
        """An item finished (or failed). The next one may continue the binge."""
        self._active = False
        self._ended_at = self._clock()

    def stopped(self):
        """The user stopped playback: the binge is over."""
        self.count = 0
        self._last_id = None
        self._active = False
        self._ended_at = None

    def reset(self):
        self.stopped()
        self._snooze_until = None

    def prompt_due(self, every):
        return every > 0 and self.count > 0 and self.count % every == 0

    def snooze(self, minutes):
        self._snooze_until = self._clock() + minutes * 60

    def is_snoozed(self):
        return self._snooze_until is not None and self._clock() < self._snooze_until
