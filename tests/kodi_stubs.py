"""Minimal fake Kodi Python API so the addons' controller code can run in tests."""
import importlib.util
import os
import sys
import types

from helpers import ADDONS


class State(object):
    """What the fake player is doing; tests mutate this."""

    def reset(self):
        self.playing = True
        self.position = 0.0
        self.total = 1440.0
        self.path = "/tv/Show/S01E01.mkv"
        self.paused = False
        self.infolabels = {"VideoPlayer.TVShowTitle": "Show", "VideoPlayer.Title": "Title",
                           "VideoPlayer.Season": "1", "VideoPlayer.Episode": "1", "Player.Art(thumb)": ""}
        self.files = {}              # path -> text
        self.seeks = []
        self.stopped = 0
        self.pauses = 0
        self.notifications = []
        self.settings = {}
        self.shown = []              # dialogs passed to show()
        self.closed = []
        self.on_wait = None          # called from Monitor.waitForAbort
        self.jsonrpc = {}            # method -> result
        self.paths = {}              # special:// prefix -> real directory
        self.builtins = []
        self.messages = []           # texts shown with Dialog().ok
        self.browse_result = ""      # what the file browser returns
        self.logs = []               # messages written with xbmc.log
        self.home_props = {}         # Home window properties (the handshake flags)

    def __init__(self):
        self.reset()


state = State()
PACKAGE_ADDON = {}
_STRINGS = {}


def strings_for(addon_id):
    """The addon's real en_gb strings.po, so tests exercise the real format strings."""
    if addon_id not in _STRINGS:
        table = {}
        path = os.path.join(ADDONS, addon_id, "resources", "language", "resource.language.en_gb", "strings.po")
        if os.path.isfile(path):
            import re
            with open(path, encoding="utf-8") as handle:
                for number, text in re.findall(r'msgctxt "#(\d+)"\nmsgid "(.*)"', handle.read()):
                    table[int(number)] = text.replace('\\"', '"').replace("\\\\", "\\")
        _STRINGS[addon_id] = table
    return _STRINGS[addon_id]


def install():
    """Register fake xbmc* modules (idempotent) and return the shared State."""
    xbmc = types.ModuleType("xbmc")
    xbmc.LOGDEBUG, xbmc.LOGINFO, xbmc.LOGWARNING, xbmc.LOGERROR = 0, 1, 2, 3
    xbmc.log = lambda message, level=1: state.logs.append(message)
    xbmc.sleep = lambda ms: None
    xbmc.getInfoLabel = lambda label: state.infolabels.get(label, "")

    def cond(expression):
        return state.paused if expression == "Player.Paused" else False
    xbmc.getCondVisibility = cond
    xbmc.executebuiltin = lambda command, *a, **k: state.builtins.append(command)

    def rpc(request):
        import json
        method = json.loads(request)["method"]
        return json.dumps({"result": state.jsonrpc.get(method)})
    xbmc.executeJSONRPC = rpc

    class Player(object):
        def isPlayingVideo(self):
            return state.playing

        def getPlayingFile(self):
            if not state.playing:
                raise RuntimeError("not playing")
            return state.path

        def getTime(self):
            if not state.playing:
                raise RuntimeError("not playing")
            return state.position

        def getTotalTime(self):
            return state.total

        def seekTime(self, seconds):
            state.seeks.append(seconds)
            state.position = seconds

        def stop(self):
            state.stopped += 1
            state.playing = False

        def pause(self):
            state.pauses += 1
            state.paused = not state.paused

    class Monitor(object):
        def waitForAbort(self, timeout=0):
            if state.on_wait:
                state.on_wait()
            return False

        def onSettingsChanged(self):
            pass

    xbmc.Player, xbmc.Monitor = Player, Monitor

    xbmcgui = types.ModuleType("xbmcgui")
    xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_STOP = 10, 92, 13
    xbmcgui.NOTIFICATION_INFO = "info"

    class _Window(object):
        def __init__(self, *args, **kwargs):
            self.props, self.focus, self.controls = {}, None, {}

        def show(self):
            state.shown.append(self)
            self.onInit()

        def close(self):
            state.closed.append(self)

        def setProperty(self, key, value):
            self.props[key] = value

        def setFocusId(self, control_id):
            self.focus = control_id

        def getControl(self, control_id):
            return self.controls.setdefault(control_id, _FakeList())

        def onInit(self):
            pass

    class _FakeList(object):
        """A list control: holds ListItems and remembers which one is selected."""
        def __init__(self):
            self.items, self.selected = [], 0

        def reset(self):
            self.items, self.selected = [], 0

        def addItems(self, items):
            self.items.extend(items)

        def selectItem(self, index):
            self.selected = index

        def getSelectedItem(self):
            return self.items[self.selected] if self.items else None

    class _ListItem(object):
        def __init__(self, label=""):
            self.label, self.art, self.props = label, {}, {}

        def setArt(self, art):
            self.art = art

        def setProperty(self, key, value):
            self.props[key] = value

        def getProperty(self, key):
            return self.props.get(key, "")
    xbmcgui.ListItem = _ListItem

    class _HomeWindow(object):
        """xbmcgui.Window(10000): every instance shares the same properties."""
        def __init__(self, window_id=None):
            pass

        def setProperty(self, key, value):
            state.home_props[key] = value

        def getProperty(self, key):
            return state.home_props.get(key, "")

        def clearProperty(self, key):
            state.home_props.pop(key, None)

    xbmcgui.Window = _HomeWindow
    xbmcgui.WindowXMLDialog = type("WindowXMLDialog", (_Window,), {})
    xbmcgui.WindowXML = type("WindowXML", (_Window,), {})

    class Dialog(object):
        def notification(self, heading, message, icon=None, time=0, sound=True):
            state.notifications.append((heading, message))

        def yesno(self, *args, **kwargs):
            return True

        def ok(self, *args, **kwargs):
            state.messages.append(args)
            return True

        def browseSingle(self, *args, **kwargs):
            return state.browse_result
    xbmcgui.Dialog = Dialog

    class Action(object):
        def __init__(self, action_id):
            self._id = action_id

        def getId(self):
            return self._id
    xbmcgui.Action = Action

    xbmcaddon = types.ModuleType("xbmcaddon")

    class Addon(object):
        def __init__(self):
            # Which addon is asking? Derived from the importing package's name.
            package = sys._getframe(1).f_globals.get("__name__", "").split(".")[0]
            self._id = PACKAGE_ADDON.get(package, "test.addon")

        def getAddonInfo(self, key):
            return {"id": self._id, "path": "/addon/"}.get(key, "")

        def getLocalizedString(self, string_id):
            return strings_for(self._id).get(string_id, "MISSING%d" % string_id)

        def _get(self, key):
            return state.settings[key]
        getSettingBool = getSettingInt = getSetting = _get
    xbmcaddon.Addon = Addon

    xbmcvfs = types.ModuleType("xbmcvfs")
    def translate(path):
        for prefix, real in state.paths.items():
            if path.startswith(prefix):
                return real + path[len(prefix):]
        return path
    xbmcvfs.translatePath = translate

    def exists(path):
        return path in state.files or os.path.exists(path)
    xbmcvfs.exists = exists

    def copy(source, target):
        import shutil
        try:
            shutil.copyfile(source, target)
            return True
        except OSError:
            return False
    xbmcvfs.copy = copy

    def delete(path):
        try:
            os.remove(path)
            return True
        except OSError:
            return False
    xbmcvfs.delete = delete

    class File(object):
        def __init__(self, path):
            self._path = path

        def read(self):
            return state.files[self._path]

        def readBytes(self, count):
            with open(self._path, "rb") as handle:
                return bytearray(handle.read(count))

        def close(self):
            pass
    xbmcvfs.File = File

    class Stat(object):
        def __init__(self, path):
            self._path = path

        def st_size(self):
            return os.path.getsize(self._path)
    xbmcvfs.Stat = Stat

    for module in (xbmc, xbmcgui, xbmcaddon, xbmcvfs):
        sys.modules[module.__name__] = module
    return state


def load_package(addon_id, package_name):
    """Import addons/<id>/resources/lib as package ``package_name``."""
    PACKAGE_ADDON[package_name] = addon_id
    lib_dir = os.path.join(ADDONS, addon_id, "resources", "lib")
    spec = importlib.util.spec_from_file_location(
        package_name, os.path.join(lib_dir, "__init__.py"), submodule_search_locations=[lib_dir])
    package = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = package
    spec.loader.exec_module(package)
    return package
