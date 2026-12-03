# -*- coding: utf-8 -*-
"""Kodi library / player lookups used to describe the current and next episode."""
import json

import xbmc

from .common import log
from .episodes import find_next_episode


def _rpc(method, params=None):
    request = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params:
        request["params"] = params
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result")
    except (TypeError, ValueError) as exc:
        log("JSON-RPC %s failed: %s" % (method, exc), xbmc.LOGWARNING)
        return None


def current_metadata():
    """Describe what is playing right now (from the player's info labels)."""
    return {
        "showtitle": xbmc.getInfoLabel("VideoPlayer.TVShowTitle"),
        "episodetitle": xbmc.getInfoLabel("VideoPlayer.Title"),
        "season": xbmc.getInfoLabel("VideoPlayer.Season"),
        "episode": xbmc.getInfoLabel("VideoPlayer.Episode"),
        "thumb": xbmc.getInfoLabel("Player.Art(thumb)"),
    }


def next_episode_metadata():
    """Describe the episode after the one playing, or None if unknown.

    Uses the player's own library IDs (not the show title, which can be
    ambiguous) and orders episodes by season then episode number.
    """
    players = _rpc("Player.GetActivePlayers") or []
    player_id = next((p.get("playerid") for p in players if p.get("type") == "video"), None)
    if player_id is None:
        return None

    item = (_rpc("Player.GetItem", {
        "playerid": player_id,
        "properties": ["tvshowid", "showtitle", "season", "episode"],
    }) or {}).get("item") or {}
    tvshow_id = item.get("tvshowid", -1)
    if item.get("type") != "episode" or not isinstance(tvshow_id, int) or tvshow_id <= 0:
        return None  # not an episode from the video library

    result = _rpc("VideoLibrary.GetEpisodes", {
        "tvshowid": tvshow_id,
        "properties": ["title", "season", "episode", "art"],
    }) or {}
    following = find_next_episode(result.get("episodes"), item.get("season"), item.get("episode"))
    if not following:
        return None
    log("Next episode: S%sE%s %s" % (following.get("season"), following.get("episode"), following.get("title")))
    return {
        "showtitle": item.get("showtitle") or xbmc.getInfoLabel("VideoPlayer.TVShowTitle"),
        "episodetitle": following.get("title", ""),
        "season": str(following.get("season", "")),
        "episode": str(following.get("episode", "")),
        "thumb": (following.get("art") or {}).get("thumb", ""),
    }
