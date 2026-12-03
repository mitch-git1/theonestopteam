# -*- coding: utf-8 -*-
"""Avatar Selector window and the logic that applies a chosen avatar."""
import os
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .common import ADDON_PATH, log, tr
from .profiles import display_name, list_images, set_profile_thumbnail

AVATARS_DIR = os.path.join(ADDON_PATH, "resources", "media", "avatars")

EXIT_FORCE_CLOSE = 0
EXIT_QUIT = 1

LIST_ID = 50
CANCEL_ID = 70
OK_ID = 71


class AvatarError(Exception):
    """A problem that should be shown to the user as-is."""


def _exit_method():
    try:
        return xbmcaddon.Addon().getSettingInt("exit_method")
    except Exception:
        return EXIT_FORCE_CLOSE


def apply_avatar(source_path):
    """Make ``source_path`` the avatar of the active profile.

    The image is copied into the profile folder under a unique name (so Kodi's
    texture cache cannot show the old picture) and the profile's <thumbnail>
    in profiles.xml is updated. Nothing is changed unless the profile exists
    and profiles.xml is readable; old avatars are only removed afterwards.
    """
    profile_name = xbmc.getInfoLabel("System.ProfileName") or "Master user"
    profile_dir = xbmcvfs.translatePath("special://profile/")
    profiles_path = xbmcvfs.translatePath("special://masterprofile/profiles.xml")

    if not os.path.isfile(profiles_path):
        raise AvatarError(tr(30107))
    with open(profiles_path, "rb") as handle:
        original_xml = handle.read()

    filename = "avatar_%d_%s" % (int(time.time()), os.path.basename(source_path))
    target_path = os.path.join(profile_dir, filename)
    new_xml, found = set_profile_thumbnail(original_xml, profile_name, os.path.normpath(target_path))
    if not found:
        raise AvatarError(tr(30108, profile_name))

    if not xbmcvfs.copy(source_path, target_path):
        log("Could not copy %s to %s" % (source_path, target_path), xbmc.LOGERROR)
        raise AvatarError(tr(30109))

    # Some setups also look for icon.png in the profile folder, so keep it in sync.
    icon_path = os.path.join(profile_dir, "icon.png")
    if xbmcvfs.exists(icon_path):
        xbmcvfs.delete(icon_path)
    xbmcvfs.copy(source_path, icon_path)

    # Keep a backup of profiles.xml, then replace it in one step so a crash
    # halfway through can never leave a half-written file behind.
    xbmcvfs.copy(profiles_path, profiles_path + ".bak")
    temp_path = profiles_path + ".tmp"
    with open(temp_path, "wb") as handle:
        handle.write(new_xml)
    os.replace(temp_path, profiles_path)

    _remove_old_avatars(profile_dir, keep=filename)
    log("Avatar for profile '%s' set to %s" % (profile_name, filename))


def _remove_old_avatars(profile_dir, keep):
    try:
        for name in os.listdir(profile_dir):
            if name != keep and name.startswith("avatar_") and name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                xbmcvfs.delete(os.path.join(profile_dir, name))
    except OSError as exc:
        log("Could not clean up old avatars: %s" % exc, xbmc.LOGWARNING)


def close_kodi(method):
    """Close Kodi so it re-reads profiles.xml on the next start.

    Kodi keeps profiles.xml in memory and writes it back when it exits normally,
    which can undo our change. Force-closing skips that write-back; it is
    deliberately abrupt (the same effect as killing the process), which is why
    the user has to confirm it first and why "Quit normally" is offered.
    """
    log("Closing Kodi (method %d)" % method)
    if method == EXIT_QUIT:
        xbmc.executebuiltin("Quit")
        return
    xbmc.sleep(300)
    os._exit(0)


class AvatarSelectorWindow(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super(AvatarSelectorWindow, self).__init__(*args)

    def onInit(self):
        self.setProperty("title", tr(30100))
        self.setProperty("btn_cancel", tr(30101))
        self.setProperty("btn_ok", tr(30102))
        self._populate()

    def _populate(self):
        avatar_list = self.getControl(LIST_ID)
        avatar_list.reset()
        try:
            names = list_images(os.listdir(AVATARS_DIR))
        except OSError as exc:
            log("Cannot read %s: %s" % (AVATARS_DIR, exc), xbmc.LOGERROR)
            names = []
        if not names:
            xbmcgui.Dialog().ok(tr(30103), tr(30111))
            self.close()
            return
        items = []
        for name in names:
            path = os.path.join(AVATARS_DIR, name)
            item = xbmcgui.ListItem(label=display_name(name))
            item.setArt({"thumb": path, "icon": path})
            item.setProperty("AvatarPath", path)
            items.append(item)
        avatar_list.addItems(items)
        self.setFocusId(LIST_ID)

    def onClick(self, controlId):
        if controlId == LIST_ID:
            self.setFocusId(OK_ID)  # picked one: move to OK so a second press confirms
        elif controlId == CANCEL_ID:
            self.close()
        elif controlId == OK_ID:
            self._apply_selected()

    def _apply_selected(self):
        item = self.getControl(LIST_ID).getSelectedItem()
        if item is None:
            xbmcgui.Dialog().ok(tr(30103), tr(30106))
            return
        method = _exit_method()
        if not xbmcgui.Dialog().yesno(tr(30103), tr(30104 if method == EXIT_FORCE_CLOSE else 30105)):
            return
        try:
            apply_avatar(item.getProperty("AvatarPath"))
        except AvatarError as exc:
            xbmcgui.Dialog().ok(tr(30103), str(exc))
            return
        except Exception as exc:  # unexpected: show it and keep Kodi running
            log("Applying the avatar failed: %r" % (exc,), xbmc.LOGERROR)
            xbmcgui.Dialog().ok(tr(30103), tr(30110, exc))
            return
        self.close()
        close_kodi(method)


def run():
    window = AvatarSelectorWindow("script-avatar-main.xml", ADDON_PATH, "Default", "1080i")
    window.doModal()
    del window
