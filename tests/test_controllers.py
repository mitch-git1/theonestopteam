import importlib
import unittest

import kodi_stubs

state = kodi_stubs.install()
kodi_stubs.load_package("service.the.edl.skipper", "skipper_lib")
kodi_stubs.load_package("service.the.playback.watcher", "watcher_lib")
skipper_controller = importlib.import_module("skipper_lib.controller")
skipper_ui = importlib.import_module("skipper_lib.ui")
watcher_controller = importlib.import_module("watcher_lib.controller")
watcher_ui = importlib.import_module("watcher_lib.ui")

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


def watcher_settings(**overrides):
    values = {"enabled": True, "trigger_every": 3, "notify_seconds": 30, "countdown_seconds": 30,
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
        state.position, state.total = 1420.0, 1440.0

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
        state.files = {"/tv/Show/S01E03.edl": "1300 1400 4\n"}
        service = self.binge(3)
        state.total = 1440.0
        state.position = 1275.0               # 25 s before the outro marker
        self.answer_with(watcher_ui.BUTTON_CONTINUE)
        reads = []
        original = watcher_controller.WatcherService._look_up_outro
        watcher_controller.WatcherService._look_up_outro = staticmethod(lambda p: reads.append(p) or original(p))
        try:
            service._tick()
        finally:
            watcher_controller.WatcherService._look_up_outro = staticmethod(original)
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


if __name__ == "__main__":
    unittest.main()
