# -*- coding: utf-8 -*-
"""EDL parsing helpers.

This module has no Kodi dependencies so it can be unit tested on any machine.
It is shared by The EDL Skipper and The Playback Watcher; the two copies are
kept identical by tests/test_shared_code.py.

File format (one segment per line, whitespace separated)::

    <start> <end> <action>

``start`` / ``end`` are seconds (``95``, ``95.5``) or clock times
(``1:35``, ``0:01:35.5``). ``action`` 2 marks an intro and 4 an outro. Every
other action is ignored, line by line, so ordinary EDL files (cuts, mutes,
commercial breaks) keep working. Only the FIRST valid intro line and the
FIRST valid outro line of a file are used; further lines of the same kind are
ignored. Lines starting with ``#`` are comments.
"""
import math
import os
import re
from collections import namedtuple

ACTION_INTRO = 2
ACTION_OUTRO = 4
KIND_BY_ACTION = {ACTION_INTRO: "intro", ACTION_OUTRO: "outro"}

# Segments shorter than this are not worth skipping.
MIN_SEGMENT_SECONDS = 1.0

# Locations where a sidecar .edl file cannot sensibly exist.
_UNSUPPORTED_SCHEMES = (
    "plugin", "stack", "pvr", "upnp", "videodb", "musicdb", "bluray",
    "dvd", "udf", "rtmp", "rtsp", "pipe",
)

_CLOCK = re.compile(r"^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)$")


class Segment(namedtuple("Segment", "kind start end")):
    """A skippable region of a video: ``kind`` is "intro" or "outro"."""

    __slots__ = ()

    @property
    def key(self):
        return "%s_%.3f" % (self.kind, self.start)


def edl_path_for(media_path):
    """Return the sidecar .edl path for ``media_path`` or None if not applicable."""
    if not media_path:
        return None
    scheme = media_path.split("://", 1)[0].lower() if "://" in media_path else ""
    if scheme in _UNSUPPORTED_SCHEMES:
        return None
    if scheme in ("http", "https") and ("?" in media_path or "#" in media_path):
        return None
    base, ext = os.path.splitext(media_path)
    if not ext:
        return None
    return base + ".edl"


def _parse_time(token):
    token = token.strip()
    if token.startswith("#"):
        raise ValueError("frame based times are not supported")
    match = _CLOCK.match(token)
    if match:
        hours = int(match.group(1) or 0)
        return hours * 3600 + int(match.group(2)) * 60 + float(match.group(3))
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("time is not a finite number")
    return value


def parse_edl(text, on_error=None):
    """Parse EDL text and return at most one intro and one outro Segment.

    The first valid intro line (action 2) and the first valid outro line
    (action 4), in file order, are used; the list is sorted by start. Lines
    with any other action are skipped, and so are malformed lines and extra
    intro/outro lines (all reported through ``on_error`` if given, except other
    actions) so a single typo never discards the rest of the file.
    """
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    text = text.lstrip("\ufeff")

    segments = []
    seen_kinds = set()
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#") and not line[1:2].isdigit():
            continue  # comment ("#123" is a frame number, not a comment)
        parts = line.split()
        try:
            if len(parts) < 3:
                raise ValueError("expected '<start> <end> <action>'")
            kind = KIND_BY_ACTION.get(int(parts[2]))
            if kind is None:
                continue  # some other EDL action: not ours
            start = _parse_time(parts[0])
            end = _parse_time(parts[1])
            if start < 0 or end - start < MIN_SEGMENT_SECONDS:
                raise ValueError("segment must be at least %.0f second long" % MIN_SEGMENT_SECONDS)
        except ValueError as exc:
            if on_error:
                on_error("EDL line %d ignored (%s): %r" % (number, exc, raw))
            continue
        if kind in seen_kinds:
            if on_error:
                on_error("EDL line %d ignored (only the first %s line is used): %r" % (number, kind, raw))
            continue
        seen_kinds.add(kind)
        segments.append(Segment(kind, start, end))

    segments.sort(key=lambda segment: segment.start)
    return segments


def first_outro_start(segments):
    """Start time (seconds) of the first outro segment, or None."""
    for segment in segments:
        if segment.kind == "outro":
            return segment.start
    return None


def first_intro_end(segments):
    """End time (seconds) of the first intro segment, or None."""
    for segment in segments:
        if segment.kind == "intro":
            return segment.end
    return None
