# -*- coding: utf-8 -*-
"""Pure helpers for picking the next episode (no Kodi dependencies)."""


def find_next_episode(episodes, season, episode):
    """Return the episode that follows (season, episode), or None.

    ``episodes`` is an iterable of dicts with "season" and "episode" keys, as
    returned by Kodi's VideoLibrary.GetEpisodes. Ordering is by season first and
    episode second regardless of how the list was sorted. Specials (season 0)
    are never returned, and nothing is returned after a special.
    """
    try:
        season = int(season)
        episode = int(episode)
    except (TypeError, ValueError):
        return None
    if season <= 0 or episode < 0:
        return None

    current = (season, episode)
    best = None
    best_key = None
    for item in episodes or []:
        try:
            key = (int(item.get("season", -1)), int(item.get("episode", -1)))
        except (TypeError, ValueError, AttributeError):
            continue
        if key[0] <= 0 or key[1] < 0 or key <= current:
            continue
        if best_key is None or key < best_key:
            best, best_key = item, key
    return best
