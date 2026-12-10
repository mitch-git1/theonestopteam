import importlib
import time
import unittest

import kodi_stubs

state = kodi_stubs.install()
kodi_stubs.load_package("service.the.edl.skipper", "skipper_lib")
kodi_stubs.load_package("service.the.playback.watcher", "watcher_lib")
skipper_controller = importlib.import_module("skipper_lib.controller")
skipper_ui = importlib.import_module("skipper_lib.ui")
watcher_controller = importlib.import_module("watcher_lib.controller")
watcher_ui = importlib.import_module("watcher_lib.ui")
flags_module = importlib.import_module("watcher_lib.flags")

EDL_PATH = "/tv/Show/S01E01.edl"


def skipper_settings(**overrides):
    values = {"enabled": True, "intro_mode": 2, "outro_mode": 2, "popup_timeout": 5, "title_card": True}
    values.update(overrides)
    state.settings = values


class SkipperTests(unittest.TestCase):
    def setUp(self):
        state.reset()
        skipper_settings()

    def start(self, edl_text="10 90 2\n1300 1440 4\n", position=0.0):
        state.files = {EDL_PATH: edl_text}
        service = skipper_controller.SkipperService()
        state.position = position
        service.on_av_started()
        return service

    def test_auto_skip_intro_seeks_to_end_once_and_shows_title_card(self):
        service = self.start()
        state.position = 5
        service._tick()
        self.assertEqual(state.seeks, [])
        state.position = 12
        service._tick()
        service._tick()
        self.assertEqual(state.seeks, [90.0])
        self.assertEqual(len(state.shown), 1)
        self.assertEqual(state.shown[0].props["header"], "NOW WATCHING")

    def test_title_card_can_be_disabled(self):
        skipper_settings(title_card=False)
        service = self.start()
        state.position = 12
        service._tick()
        self.assertEqual(state.seeks, [90.0])
        self.assertEqual(state.shown, [])

    def test_resuming_after_the_intro_never_seeks_backwards(self):
        service = self.start(position=200)
        service._tick()
        self.assertEqual(state.seeks, [])
        self.assertEqual(state.shown, [])

    def test_resuming_after_the_intro_shows_no_stale_popup(self):
        skipper_settings(intro_mode=1)
        service = self.start(position=200)
        service._tick()
        self.assertEqual(state.shown, [])

    def test_outro_seek_never_goes_past_the_end(self):
        service = self.start()
        state.position = 1350
        service._tick()
        self.assertEqual(state.seeks, [1439.5])

    def test_auto_countdown_notifications(self):
        service = self.start()
        state.position = 8.5  # 1.5 s before the intro
        service._tick()
        service._tick()
        self.assertEqual(len(state.notifications), 1)

    def test_outro_card_shown_just_before_auto_skip(self):
        service = self.start()
        state.position = 1297.0
        service._tick()
        self.assertEqual(len(state.shown), 1)
        self.assertEqual(state.shown[0].props["header"], "UP NEXT")

    def test_popup_skip_button_seeks_and_closes(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        popup = state.shown[0]
        self.assertEqual(popup.props["btn_skip"], "SKIP INTRO")
        popup.onClick(skipper_ui.BUTTON_SKIP)
        service._tick()
        self.assertEqual(state.seeks, [90.0])
        self.assertIn(popup, state.closed)
        service._tick()
        self.assertEqual(len(state.shown), 1)  # not reopened

    def test_popup_cancel_and_back_do_not_seek(self):
        skipper_settings(intro_mode=1)
        for answer in ("button", "back"):
            state.reset()
            skipper_settings(intro_mode=1)
            service = self.start()
            state.position = 12
            service._tick()
            popup = state.shown[0]
            if answer == "button":
                popup.onClick(skipper_ui.BUTTON_CANCEL)
            else:
                popup.onAction(kodi_stubs.sys.modules["xbmcgui"].Action(92))
            service._tick()
            self.assertEqual(state.seeks, [])
            self.assertIn(popup, state.closed)

    def test_popup_hides_itself_after_the_timeout(self):
        skipper_settings(intro_mode=1, popup_timeout=1)
        service = self.start()
        state.position = 12
        service._tick()
        popup = state.shown[0]
        service.popup.deadline -= 5  # pretend time passed
        service._tick()
        self.assertIn(popup, state.closed)
        self.assertEqual(state.seeks, [])
        self.assertTrue(service.handled)

    def test_popup_closes_when_playback_stops(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        popup = state.shown[0]
        state.playing = False
        service.on_playback_finished()
        self.assertIn(popup, state.closed)

    def test_popup_closes_when_the_segment_ends_on_its_own(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        popup = state.shown[0]
        state.position = 95
        service._tick()
        self.assertIn(popup, state.closed)
        self.assertEqual(state.seeks, [])

    def test_stop_key_in_popup_stops_playback(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        state.shown[0].onAction(kodi_stubs.sys.modules["xbmcgui"].Action(13))
        self.assertEqual(state.stopped, 1)

    def test_off_mode_and_disabled_do_nothing(self):
        skipper_settings(intro_mode=0, outro_mode=0)
        service = self.start()
        state.position = 12
        service._tick()
        self.assertEqual((state.seeks, state.shown), ([], []))
        state.reset()
        skipper_settings(enabled=False)
        service = self.start()
        state.position = 12
        service._tick()
        self.assertEqual(state.seeks, [])

    def test_no_edl_file_means_no_segments(self):
        state.files = {}
        service = skipper_controller.SkipperService()
        service.on_av_started()
        self.assertEqual(service.segments, [])

    def test_bad_line_does_not_disable_the_good_ones(self):
        service = self.start("garbage\n10 90 2\n")
        self.assertEqual(len(service.segments), 1)

    def test_next_episode_used_for_the_outro_card(self):
        state.jsonrpc = {
            "Player.GetActivePlayers": [{"playerid": 1, "type": "video"}],
            "Player.GetItem": {"item": {"type": "episode", "tvshowid": 7, "showtitle": "Show", "season": 1, "episode": 2}},
            "VideoLibrary.GetEpisodes": {"episodes": [
                {"season": 1, "episode": 1, "title": "One", "art": {}},
                {"season": 2, "episode": 1, "title": "Premiere", "art": {}},
                {"season": 1, "episode": 3, "title": "Three", "art": {"thumb": "t.jpg"}}]},
        }
        service = self.start()
        self.assertEqual(service.next_meta["episodetitle"], "Three")
        self.assertEqual(service.next_meta["thumb"], "t.jpg")

    def test_movie_in_library_has_no_next_episode(self):
        state.jsonrpc = {"Player.GetActivePlayers": [{"playerid": 1, "type": "video"}],
                         "Player.GetItem": {"item": {"type": "movie"}}}
        self.assertIsNone(self.start().next_meta)


class SkipperHandshakeTests(unittest.TestCase):
    """The skipper's side of docs/INTEROP.md: a short-lived "busy" flag, nothing else."""

    def setUp(self):
        state.reset()
        skipper_settings()

    def start(self, edl_text="10 90 2\n1300 1440 4\n", position=0.0):
        state.files = {EDL_PATH: edl_text}
        service = skipper_controller.SkipperService()
        state.position = position
        service.on_av_started()
        return service

    def busy(self):
        return flags_module.SKIPPER_FLAG in state.home_props

    def test_not_busy_when_nothing_is_on_screen(self):
        service = self.start()
        state.position = 5
        service._tick()
        self.assertFalse(self.busy())

    def test_busy_while_the_popup_is_open_and_not_after_it_closes(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        self.assertTrue(self.busy())
        state.shown[0].onClick(skipper_ui.BUTTON_CANCEL)
        service._tick()
        self.assertFalse(self.busy())

    def test_busy_while_the_popup_waits_and_stays_fresh(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        first = state.home_props[flags_module.SKIPPER_FLAG]
        self.assertTrue(flags_module.is_busy(first, time.time()))

    def test_busy_during_the_auto_skip_countdown_notice(self):
        service = self.start()
        state.position = 8.5
        service._tick()
        self.assertEqual(len(state.notifications), 1)
        self.assertTrue(self.busy())
        service.notice_until = 0.0         # the one second notification is over
        service._tick()
        self.assertFalse(self.busy())

    def test_busy_while_the_title_card_shows_after_an_auto_skip(self):
        service = self.start()
        state.position = 12
        service._tick()
        self.assertTrue(self.busy())
        service.title_card = (service.title_card[0], 0.0)   # its three seconds are over
        service._tick()
        self.assertFalse(self.busy())

    def test_busy_while_the_up_next_card_shows(self):
        service = self.start()
        state.position = 1297.0
        service._tick()
        self.assertTrue(self.busy())

    def test_flag_is_lowered_when_playback_stops(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        self.assertTrue(self.busy())
        state.playing = False
        service.on_playback_finished()
        self.assertFalse(self.busy())

    def test_a_new_episode_clears_the_flag(self):
        skipper_settings(intro_mode=1)
        service = self.start()
        state.position = 12
        service._tick()
        service.on_av_started()
        self.assertFalse(self.busy())

    def test_skipper_ignores_a_busy_watcher(self):  # INTEROP rule 4
        skipper_settings(intro_mode=1)
        state.home_props[flags_module.WATCHER_FLAG] = flags_module.make_value(time.time())
        service = self.start()
        state.position = 12
        service._tick()
        self.assertEqual(len(state.shown), 1)        # popup opens as usual
        state.shown[0].onClick(skipper_ui.BUTTON_SKIP)
        service._tick()
        self.assertEqual(state.seeks, [90.0])
        self.assertIn(flags_module.WATCHER_FLAG, state.home_props)   # and never touches it

    def test_only_the_first_intro_and_outro_are_handled(self):  # D-023
        service = self.start("10 90 2\n100 200 2\n1300 1400 4\n1410 1440 4\n")
        state.position = 12
        service._tick()
        self.assertEqual(state.seeks, [90.0])
        state.seeks[:] = []
        state.position = 150                          # inside the ignored second intro line
        service._tick()
        self.assertEqual(state.seeks, [])
        self.assertEqual(len(service.segments), 2)


def watcher_settings(**overrides):
    values = {"enabled": True, "ask_mode": 0, "trigger_every": 3, "notify_seconds": 30,
              "fixed_minutes_long": 5, "fixed_minutes_short": 5, "countdown_seconds": 30,
              "stop_on_timeout": True, "snooze_minutes": 60}
    values.update(overrides)
    state.settings = values


class WatcherTests(unittest.TestCase):
    def setUp(self):
        state.reset()
        watcher_settings()

    def binge(self, episodes):
        service = watcher_controller.WatcherService()
        for number in range(1, episodes + 1):
            state.path = "/tv/Show/S01E0%d.mkv" % number
            state.playing = True
            service.on_av_started()
            if number < episodes:
                service.on_ended()
        return service

    def answer_with(self, control_id):
        state.on_wait = lambda: state.shown[-1].onClick(control_id)

    def near_end(self):
        # An outro marker at 1300 s: near-end mode asks in the 30 s before it.
        state.files = {"/tv/Show/S01E03.edl": "1300 1400 4\n"}
        state.position, state.total = 1275.0, 1440.0

    def test_no_prompt_before_the_third_episode(self):
        service = self.binge(2)
        self.near_end()
        service._tick()
        self.assertEqual(state.shown, [])

    def test_prompts_on_the_third_episode_and_continue_resumes(self):
        service = self.binge(3)
        self.near_end()
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        service._tick()
        self.assertEqual(len(state.shown), 1)
        self.assertEqual(state.pauses, 2)       # paused for the dialog, resumed afterwards
        self.assertFalse(state.paused)
        self.assertEqual(state.stopped, 0)

    def test_prompts_only_once_per_episode(self):
        service = self.binge(3)
        self.near_end()
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        service._tick()
        service._tick()
        self.assertEqual(len(state.shown), 1)

    def test_stop_button_stops_playback(self):
        service = self.binge(3)
        self.near_end()
        self.answer_with(watcher_ui.BUTTON_STOP)
        service._tick()
        self.assertEqual(state.stopped, 1)

    def test_snooze_silences_later_prompts(self):
        service = self.binge(3)
        self.near_end()
        self.answer_with(watcher_ui.BUTTON_SNOOZE)
        service._tick()
        self.assertTrue(service.tracker.is_snoozed())
        self.assertFalse(state.paused)
        # six episodes in: would prompt again, but we are snoozed
        state.shown[:] = []
        service._prompted = False
        service._tick()
        self.assertEqual(state.shown, [])

    def test_timeout_stops_or_continues_depending_on_setting(self):
        for stop_on_timeout, expected_stops in ((True, 1), (False, 0)):
            state.reset()
            watcher_settings(stop_on_timeout=stop_on_timeout)
            service = self.binge(3)
            self.near_end()
            clock = [0.0]
            real = watcher_controller.time.monotonic
            watcher_controller.time.monotonic = lambda: clock[0]
            state.on_wait = lambda: clock.__setitem__(0, clock[0] + 100)
            try:
                service._tick()
            finally:
                watcher_controller.time.monotonic = real
            self.assertEqual(state.stopped, expected_stops, stop_on_timeout)

    def test_back_means_continue_and_stop_key_means_stop(self):
        Action = kodi_stubs.sys.modules["xbmcgui"].Action
        for action_id, expected_stops in ((92, 0), (13, 1)):
            state.reset()
            watcher_settings()
            service = self.binge(3)
            self.near_end()
            state.on_wait = lambda a=action_id: state.shown[-1].onAction(Action(a))
            service._tick()
            self.assertEqual(state.stopped, expected_stops, action_id)

    def test_already_paused_playback_is_left_paused_by_continue(self):
        service = self.binge(3)
        self.near_end()
        state.paused = True
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        service._tick()
        self.assertEqual(state.pauses, 0)
        self.assertTrue(state.paused)

    def test_user_stopping_during_the_dialog_aborts_cleanly(self):
        service = self.binge(3)
        self.near_end()

        def vanish():
            state.playing = False
        state.on_wait = vanish
        service._tick()
        self.assertEqual(state.stopped, 0)
        self.assertIn(state.shown[0], state.closed)

    def test_uses_edl_outro_start_and_reads_the_file_once(self):
        service = self.binge(3)
        self.near_end()
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        reads = []
        original = watcher_controller.WatcherService._look_up_markers
        watcher_controller.WatcherService._look_up_markers = staticmethod(lambda p: reads.append(p) or original(p))
        try:
            service._tick()
        finally:
            watcher_controller.WatcherService._look_up_markers = staticmethod(original)
        self.assertEqual(len(state.shown), 1)
        self.assertEqual(len(reads), 1)

    def test_movies_reset_the_binge(self):
        service = self.binge(2)
        state.infolabels["VideoPlayer.TVShowTitle"] = ""
        service.on_av_started()
        self.assertEqual(service.tracker.count, 0)

    def test_stopping_resets_the_counter(self):
        service = self.binge(2)
        service.on_stopped()
        self.assertEqual(service.tracker.count, 0)




def skipper_is_busy(busy=True):
    """Pretend the skipper has (or has not) a dialog on screen."""
    if busy:
        state.home_props[flags_module.SKIPPER_FLAG] = flags_module.make_value(time.time())
    else:
        state.home_props.pop(flags_module.SKIPPER_FLAG, None)


class WatcherModeTests(unittest.TestCase):
    """The three ask modes, the fixed times and the handshake (D-017 to D-028, docs/INTEROP.md)."""

    def setUp(self):
        state.reset()
        watcher_settings()

    def binge(self, episodes, edl_for=None):
        service = watcher_controller.WatcherService()
        for number in range(1, episodes + 1):
            state.path = "/tv/Show/S01E0%d.mkv" % number
            state.playing = True
            service.on_av_started()
            if number < episodes:
                service.on_ended()
        if edl_for:
            state.files = {"/tv/Show/S01E0%d.edl" % episodes: edl_for}
        return service

    def answer_with(self, control_id):
        state.on_wait = lambda: state.shown[-1].onClick(control_id)

    def tick_at(self, service, position, total=1440.0):
        state.position, state.total = float(position), float(total)
        service._tick()

    # --------------------------------------------------------------- near end
    def test_near_end_without_an_edl_asks_at_the_fixed_time_in_episode_n(self):  # D-025, D-026
        watcher_settings(fixed_minutes_long=5)
        service = self.binge(3)
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 100)
        self.assertEqual(state.shown, [])
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)

    def test_near_end_with_an_edl_but_no_outro_line_also_uses_the_fixed_time(self):
        service = self.binge(3, edl_for="10 90 2\n")
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)

    # ------------------------------------------------------------ after intro
    def test_after_intro_asks_30_seconds_after_the_intro_in_episode_n_plus_1(self):
        watcher_settings(ask_mode=1)
        service = self.binge(3, edl_for="10 90 2\n")
        self.tick_at(service, 125)
        self.assertEqual(state.shown, [], "episode 3 must not ask in this mode")
        service = self.binge(4, edl_for="10 90 2\n")
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 119)
        self.assertEqual(state.shown, [])
        self.tick_at(service, 121)
        self.assertEqual(len(state.shown), 1)

    def test_after_intro_without_an_intro_line_uses_the_fixed_time(self):
        watcher_settings(ask_mode=1, fixed_minutes_long=7)
        service = self.binge(4, edl_for="1300 1400 4\n")   # outro-only .edl
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 300)
        self.assertEqual(state.shown, [])
        self.tick_at(service, 425)
        self.assertEqual(len(state.shown), 1)

    # ------------------------------------------------------------- fixed time
    def test_fixed_mode_ignores_edl_files_and_never_reads_them(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4, edl_for="10 90 2\n1300 1400 4\n")
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        reads = []
        original = watcher_controller.WatcherService._look_up_markers
        watcher_controller.WatcherService._look_up_markers = staticmethod(lambda p: reads.append(p) or original(p))
        try:
            self.tick_at(service, 125)    # intro end + 30 s would be now, but .edl files are ignored
            self.assertEqual(state.shown, [])
            self.tick_at(service, 305)
        finally:
            watcher_controller.WatcherService._look_up_markers = staticmethod(original)
        self.assertEqual(len(state.shown), 1)
        self.assertEqual(reads, [])

    def test_fixed_mode_asks_in_episode_n_plus_1_only(self):
        watcher_settings(ask_mode=2)
        service = self.binge(3)
        self.tick_at(service, 305)
        self.assertEqual(state.shown, [])

    def test_short_episodes_use_the_short_fixed_time(self):  # D-027
        watcher_settings(ask_mode=2, fixed_minutes_long=10, fixed_minutes_short=2)
        service = self.binge(4)
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 125, total=600)      # 10 minute episode: short time = 120 s
        self.assertEqual(len(state.shown), 1)

    def test_long_episodes_use_the_long_fixed_time(self):
        watcher_settings(ask_mode=2, fixed_minutes_long=10, fixed_minutes_short=2)
        service = self.binge(4)
        self.tick_at(service, 125, total=1440)
        self.assertEqual(state.shown, [])
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 605, total=1440)
        self.assertEqual(len(state.shown), 1)

    # --------------------------------------------------------- window / owed
    def test_late_start_gets_no_prompt_and_it_stays_owed(self):  # D-018, D-028 c
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        self.tick_at(service, 400)                 # 70 s past the trigger point
        self.assertEqual(state.shown, [])
        self.assertTrue(service.tracker.owed)
        self.tick_at(service, 305)                 # nothing more this episode
        self.assertEqual(state.shown, [])

    def test_owed_prompt_is_asked_in_the_next_episode(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        self.tick_at(service, 400)
        self.assertTrue(service.tracker.owed)
        service.on_ended()
        state.path = "/tv/Show/S01E05.mkv"
        state.playing = True
        service.on_av_started()                    # episode 5 is not N+1, but the prompt is owed
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)
        self.assertFalse(service.tracker.owed)

    def test_the_log_says_mode_position_and_window(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        self.tick_at(service, 400)
        lines = [m for m in state.logs if "No prompt in episode 4" in m]
        self.assertEqual(len(lines), 1)
        self.assertIn("mode 2, at 400 s, window 300-330 s from fixed", lines[0])

    def test_trigger_point_beyond_a_short_episode_is_owed(self):  # D-027
        watcher_settings(ask_mode=1)
        service = self.binge(4, edl_for="10 90 2\n")
        self.tick_at(service, 10, total=100)       # intro end + 30 s = 120 s, episode is 100 s
        self.assertEqual(state.shown, [])
        self.assertTrue(service.tracker.owed)

    # ---------------------------------------------------- handshake (INTEROP)
    def test_waits_while_the_skipper_is_busy_then_asks(self):   # rule 1
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        skipper_is_busy(True)
        self.tick_at(service, 305)
        self.assertEqual(state.shown, [])
        self.assertFalse(service.tracker.owed)
        skipper_is_busy(False)
        self.tick_at(service, 310)
        self.assertEqual(len(state.shown), 1)

    def test_skipper_still_busy_when_the_window_ends_means_no_prompt_and_owed(self):  # rules 2 and 5
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        for position in (305, 315, 325):
            skipper_is_busy(True)
            self.tick_at(service, position)
        skipper_is_busy(True)
        self.tick_at(service, 335)
        self.assertEqual(state.shown, [])
        self.assertTrue(service.tracker.owed)

    def test_prompt_is_closed_when_the_skipper_needs_the_screen(self):  # rule 3
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        state.on_wait = lambda: skipper_is_busy(True)
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)
        self.assertIn(state.shown[0], state.closed)
        self.assertEqual(state.stopped, 0)          # never stops playback
        self.assertEqual(state.pauses, 2)           # paused by us, resumed by us
        self.assertFalse(state.paused)
        self.assertTrue(service.tracker.owed)

    def test_closed_prompt_does_not_resume_playback_the_user_paused(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        state.paused = True
        state.on_wait = lambda: skipper_is_busy(True)
        self.tick_at(service, 305)
        self.assertEqual(state.pauses, 0)
        self.assertTrue(state.paused)

    def test_watcher_flag_is_up_only_while_the_prompt_is_open(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        seen = []

        def peek():
            seen.append(flags_module.WATCHER_FLAG in state.home_props)
            state.shown[-1].onClick(watcher_ui.BUTTON_CONTINUE)
        state.on_wait = peek
        self.assertNotIn(flags_module.WATCHER_FLAG, state.home_props)
        self.tick_at(service, 305)
        self.assertEqual(seen, [True])
        self.assertNotIn(flags_module.WATCHER_FLAG, state.home_props)

    def test_works_when_the_skipper_is_not_installed(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        self.assertNotIn(flags_module.SKIPPER_FLAG, state.home_props)
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)

    def test_a_stale_skipper_flag_does_not_block_the_prompt(self):
        watcher_settings(ask_mode=2)
        service = self.binge(4)
        state.home_props[flags_module.SKIPPER_FLAG] = flags_module.make_value(time.time() - 60)
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        self.tick_at(service, 305)
        self.assertEqual(len(state.shown), 1)

    def test_stopping_playback_lowers_the_flag(self):
        service = self.binge(1)
        state.home_props[flags_module.WATCHER_FLAG] = flags_module.make_value(time.time())
        service.on_stopped()
        self.assertNotIn(flags_module.WATCHER_FLAG, state.home_props)


if __name__ == "__main__":
    unittest.main()
