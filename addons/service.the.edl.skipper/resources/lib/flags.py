# -*- coding: utf-8 -*-
"""Short-lived "I am busy" flags the two services use to avoid each other.

This module has no Kodi dependencies so it can be unit tested on any machine.
It is shared by The EDL Skipper and The Playback Watcher; the two copies are
kept identical by tests/test_shared_code.py. The rules are in docs/INTEROP.md.

A flag is a Kodi Home window property whose value is the time it was last
refreshed. A reader treats it as "busy" only while it is fresh, so a crash can
never leave the other addon waiting for long. A missing flag simply means the
other addon is not installed or not busy.
"""
import math
import time

SKIPPER_FLAG = "theonestopteam.skipper.busy"
WATCHER_FLAG = "theonestopteam.watcher.busy"

# A flag older than this (or this far in the future) counts as "not busy".
FLAG_MAX_AGE_SECONDS = 5.0
# An owner rewrites its flag at least this often while it is busy.
FLAG_REFRESH_SECONDS = 1.0


def make_value(now):
    """The text stored in a flag: the time it was written."""
    return "%.3f" % now


def is_busy(value, now, max_age=FLAG_MAX_AGE_SECONDS):
    """True if ``value`` is a fresh flag.

    Missing, empty, unreadable, too old and too-far-in-the-future values all
    mean "not busy". A value exactly ``max_age`` seconds old is already stale.
    """
    if not value:
        return False
    try:
        written = float(value)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(written):
        return False
    age = now - written
    return -max_age <= age < max_age


class FlagBoard(object):
    """One addon's side of the handshake.

    ``window`` is anything with ``setProperty``, ``getProperty`` and
    ``clearProperty`` (the Kodi Home window in the addons, a fake in tests).
    Nothing here ever raises: if the window misbehaves the other addon is
    simply treated as not busy, and the addon carries on as if alone.
    """

    def __init__(self, window, own_flag, other_flag, clock=time.time):
        self._window = window
        self._own = own_flag
        self._other = other_flag
        self._clock = clock
        self._last_write = None

    def raise_flag(self):
        """Say "I am busy"; call it every loop while busy (it throttles itself)."""
        now = self._clock()
        if self._last_write is not None and 0 <= now - self._last_write < FLAG_REFRESH_SECONDS:
            return
        try:
            self._window.setProperty(self._own, make_value(now))
            self._last_write = now
        except Exception:  # never break the addon because of the handshake
            self._last_write = None

    def lower_flag(self):
        """Say "I am not busy any more" (safe to call at any time)."""
        self._last_write = None
        try:
            self._window.clearProperty(self._own)
        except Exception:
            pass

    def other_busy(self):
        """True while the other addon's flag is fresh."""
        try:
            value = self._window.getProperty(self._other)
        except Exception:
            return False
        return is_busy(value, self._clock())
