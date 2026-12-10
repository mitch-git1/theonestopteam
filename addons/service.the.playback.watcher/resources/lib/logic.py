# -*- coding: utf-8 -*-
"""Decision logic for The Playback Watcher (no Kodi dependencies)."""
import time

# Never prompt during the first few seconds of playback.
MIN_ELAPSED_SECONDS = 5.0

# Ask modes (the "ask_mode" setting, D-017).
MODE_NEAR_END = 0      # shortly before the outro marker (1.1.0 behaviour)
MODE_AFTER_INTRO = 1   # a little after the intro has ended
MODE_FIXED = 2         # at a fixed time into the episode, .edl files ignored

# After the intro ends the prompt waits this long so any intro card has gone (D-011).
AFTER_INTRO_DELAY_SECONDS = 30.0
# A prompt may appear this long after its trigger point, no later (D-018).
PROMPT_WINDOW_SECONDS = 30.0

# Two fixed times by episode length (D-027). Episodes of this length or less
# use the SHORT time, longer ones the LONG time.
SHORT_EPISODE_SECONDS = 15 * 60
LONG_FIXED_MINUTES_RANGE = (1, 15)
SHORT_FIXED_MINUTES_RANGE = (1, 5)
DEFAULT_FIXED_MINUTES = 5

# Result of prompt_state().
STATE_UNKNOWN = "unknown"  # cannot tell yet (no duration)
STATE_WAIT = "wait"        # the trigger point has not been reached yet
STATE_NOW = "now"          # inside the window: the prompt may be shown
STATE_MISSED = "missed"    # window over (or unreachable): no prompt this episode


def _clamp(value, low, high):
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = DEFAULT_FIXED_MINUTES
    return max(low, min(high, value))


def fixed_seconds(total, long_minutes, short_minutes):
    """The fixed time (seconds into the episode) for an episode of ``total`` seconds.

    Episodes of 15 minutes or less use the short time, longer ones (and
    episodes whose length is not known) the long time (D-027).
    """
    long_seconds = _clamp(long_minutes, *LONG_FIXED_MINUTES_RANGE) * 60
    short_seconds = _clamp(short_minutes, *SHORT_FIXED_MINUTES_RANGE) * 60
    if 0 < total <= SHORT_EPISODE_SECONDS:
        return short_seconds
    return long_seconds


def trigger_window(mode, current, total, intro_end, outro_start, notify_seconds,
                   long_minutes=DEFAULT_FIXED_MINUTES, short_minutes=DEFAULT_FIXED_MINUTES):
    """Where the prompt may appear: ``(start, end, source)`` in seconds, or None.

    ``source`` says which marker decided it: "outro", "end", "intro" or "fixed".
    ``intro_end`` / ``outro_start`` come from the .edl (None when there is no
    usable line) and are ignored in fixed-time mode (D-017, D-025, D-028).
    """
    if total <= 0:
        return None
    fixed = fixed_seconds(total, long_minutes, short_minutes)
    if mode == MODE_FIXED:
        return fixed, fixed + PROMPT_WINDOW_SECONDS, "fixed"
    if mode == MODE_AFTER_INTRO:
        if intro_end is not None:
            start = intro_end + AFTER_INTRO_DELAY_SECONDS
            return start, start + PROMPT_WINDOW_SECONDS, "intro"
        return fixed, fixed + PROMPT_WINDOW_SECONDS, "fixed"
    # near the end (also the fallback for any unknown mode value)
    if outro_start is None:
        return fixed, fixed + PROMPT_WINDOW_SECONDS, "fixed"
    if current < outro_start:
        reference, source = min(outro_start, total), "outro"
    else:
        reference, source = total, "end"  # outro already behind us: the end of the video
    return max(0.0, reference - notify_seconds), reference, source


def prompt_state(mode, current, total, intro_end, outro_start, notify_seconds,
                 long_minutes=DEFAULT_FIXED_MINUTES, short_minutes=DEFAULT_FIXED_MINUTES):
    """Where playback is compared with the prompt window (see the STATE_ constants)."""
    window = trigger_window(mode, current, total, intro_end, outro_start,
                            notify_seconds, long_minutes, short_minutes)
    if window is None:
        return STATE_UNKNOWN
    start, end, _source = window
    end = min(end, total)
    if start >= total:
        return STATE_MISSED  # the trigger point is beyond the episode (D-027)
    if current < MIN_ELAPSED_SECONDS or current < start:
        return STATE_WAIT
    if current < end:
        return STATE_NOW
    return STATE_MISSED


# What the controller does on a tick (see next_step).
STEP_IDLE = "idle"      # nothing to do yet
STEP_WAIT = "wait"      # the prompt is due but the skipper is busy: check again
STEP_SHOW = "show"      # show the prompt now
STEP_MISSED = "missed"  # no prompt this episode; it stays owed


def next_step(state, other_busy):
    """The controller's decision from prompt_state() and the skipper's flag.

    Rule 1 of docs/INTEROP.md: when the prompt is due and the skipper is busy
    the watcher waits. Rule 2: if the 30 s window ends while it waits, the
    state turns "missed" and there is no prompt for that episode.
    """
    if state == STATE_NOW:
        return STEP_WAIT if other_busy else STEP_SHOW
    if state == STATE_MISSED:
        return STEP_MISSED
    return STEP_IDLE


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
        self.owed = False  # a prompt was due but could not be shown (D-028 c)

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
        self.owed = False

    def reset(self):
        self.stopped()
        self._snooze_until = None

    def prompt_due(self, every, mode=MODE_NEAR_END):
        """True when this episode should ask (D-026).

        Near-end mode asks in episode N, the other two modes in episode N+1
        (after N full episodes). A prompt that was missed earlier stays owed.
        """
        if every <= 0 or self.count <= 0:
            return False
        if self.owed:
            return True
        if mode in (MODE_AFTER_INTRO, MODE_FIXED):
            return self.count > 1 and (self.count - 1) % every == 0
        return self.count % every == 0

    def mark_owed(self):
        """The prompt was due but missed (window over, skipper busy, ...)."""
        if self.count > 0:
            self.owed = True

    def prompt_shown(self):
        """The prompt was shown: nothing is owed any more."""
        self.owed = False

    def snooze(self, minutes):
        self._snooze_until = self._clock() + minutes * 60

    def is_snoozed(self):
        return self._snooze_until is not None and self._clock() < self._snooze_until
