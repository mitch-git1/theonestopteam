import unittest

from helpers import load

logic = load("service.the.playback.watcher", "resources/lib/logic.py", "logic_under_test")


class FakeClock(object):
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def reference_1_1_0(current, total, outro_start, notify_seconds):
    """The 1.1.0 "near the end" rule, kept here only to prove near-end mode still matches it."""
    if total <= 0 or current < 5.0:
        return False
    reference = outro_start if outro_start is not None and current < outro_start else total
    reference = min(reference, total)
    return 0 < reference - current <= notify_seconds


class BingeTrackerTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.tracker = logic.BingeTracker(idle_reset_seconds=600, clock=self.clock)

    def test_counts_consecutive_episodes_and_prompts_every_n(self):
        due = []
        for index in range(1, 7):
            self.tracker.episode_started("ep%d" % index)
            due.append(self.tracker.prompt_due(3))
            self.tracker.playback_ended()
            self.clock.advance(5)
        self.assertEqual(due, [False, False, True, False, False, True])

    def test_duplicate_start_callback_is_not_double_counted(self):
        self.tracker.episode_started("a")
        self.tracker.episode_started("a")
        self.assertEqual(self.tracker.count, 1)

    def test_rewatching_the_same_file_after_it_ended_counts_again(self):
        self.tracker.episode_started("a")
        self.tracker.playback_ended()
        self.tracker.episode_started("a")
        self.assertEqual(self.tracker.count, 2)

    def test_stop_ends_the_binge(self):
        self.tracker.episode_started("a")
        self.tracker.playback_ended()
        self.tracker.episode_started("b")
        self.tracker.stopped()
        self.assertEqual(self.tracker.count, 0)
        self.tracker.episode_started("c")
        self.assertEqual(self.tracker.count, 1)

    def test_long_idle_gap_starts_a_new_session(self):
        self.tracker.episode_started("a")
        self.tracker.playback_ended()
        self.clock.advance(601)
        self.assertEqual(self.tracker.episode_started("b"), 1)

    def test_short_gap_continues_the_session(self):
        self.tracker.episode_started("a")
        self.tracker.playback_ended()
        self.clock.advance(30)
        self.assertEqual(self.tracker.episode_started("b"), 2)

    def test_snooze_expires(self):
        self.assertFalse(self.tracker.is_snoozed())
        self.tracker.snooze(60)
        self.clock.advance(59 * 60)
        self.assertTrue(self.tracker.is_snoozed())
        self.clock.advance(2 * 60)
        self.assertFalse(self.tracker.is_snoozed())

    def test_snooze_survives_stop_but_not_reset(self):
        self.tracker.snooze(60)
        self.tracker.stopped()
        self.assertTrue(self.tracker.is_snoozed())
        self.tracker.reset()
        self.assertFalse(self.tracker.is_snoozed())

    def test_prompt_due_never_with_zero_interval_or_count(self):
        self.assertFalse(self.tracker.prompt_due(3))
        self.tracker.episode_started("a")
        self.assertFalse(self.tracker.prompt_due(0))


if __name__ == "__main__":
    unittest.main()


# --------------------------------------------------------------------------
# 1.2.0: ask modes, fixed times, window, counting (D-017 .. D-028)
# --------------------------------------------------------------------------

NEAR, INTRO, FIXED = logic.MODE_NEAR_END, logic.MODE_AFTER_INTRO, logic.MODE_FIXED


def state(mode, current, total=1440, intro_end=None, outro_start=None, notify=30, long_min=5, short_min=5):
    return logic.prompt_state(mode, current, total, intro_end, outro_start, notify, long_min, short_min)


class FixedSecondsTests(unittest.TestCase):
    def test_long_episode_uses_the_long_time(self):
        self.assertEqual(logic.fixed_seconds(1440, 10, 2), 600)

    def test_short_episode_uses_the_short_time(self):
        self.assertEqual(logic.fixed_seconds(600, 10, 2), 120)

    def test_boundary_is_fifteen_minutes(self):
        self.assertEqual(logic.fixed_seconds(900, 10, 2), 120)   # exactly 15 min: short
        self.assertEqual(logic.fixed_seconds(901, 10, 2), 600)   # longer: long
        self.assertEqual(logic.fixed_seconds(1500, 10, 2), 600)  # 25 min: long

    def test_unknown_length_uses_the_long_time(self):
        self.assertEqual(logic.fixed_seconds(0, 10, 2), 600)

    def test_settings_are_kept_inside_their_ranges(self):
        self.assertEqual(logic.fixed_seconds(1440, 99, 1), 15 * 60)
        self.assertEqual(logic.fixed_seconds(1440, 0, 1), 60)
        self.assertEqual(logic.fixed_seconds(600, 5, 99), 5 * 60)
        self.assertEqual(logic.fixed_seconds(600, 5, 0), 60)

    def test_junk_setting_falls_back_to_the_default(self):
        self.assertEqual(logic.fixed_seconds(1440, "x", None), 300)
        self.assertEqual(logic.fixed_seconds(600, None, "x"), 300)

    def test_equal_values_behave_as_one_time(self):
        self.assertEqual(logic.fixed_seconds(600, 5, 5), logic.fixed_seconds(1440, 5, 5))


class TriggerWindowTests(unittest.TestCase):
    def window(self, mode, current=10, total=1440, intro_end=None, outro_start=None, notify=30, long_min=5, short_min=5):
        return logic.trigger_window(mode, current, total, intro_end, outro_start, notify, long_min, short_min)

    def test_unknown_duration_gives_no_window(self):
        for mode in (NEAR, INTRO, FIXED):
            self.assertIsNone(self.window(mode, total=0))

    def test_near_end_before_the_outro(self):
        self.assertEqual(self.window(NEAR, outro_start=1300), (1270, 1300, "outro"))

    def test_near_end_outro_beyond_the_end_is_clamped(self):
        self.assertEqual(self.window(NEAR, outro_start=9999), (1410, 1440, "outro"))

    def test_near_end_already_past_the_outro_uses_the_end(self):
        self.assertEqual(self.window(NEAR, current=1350, outro_start=1300), (1410, 1440, "end"))

    def test_near_end_without_an_outro_uses_the_fixed_time(self):
        self.assertEqual(self.window(NEAR), (300, 330, "fixed"))

    def test_near_end_window_near_the_start_never_goes_negative(self):
        self.assertEqual(self.window(NEAR, outro_start=20)[0], 0.0)

    def test_after_intro_is_intro_end_plus_30_seconds(self):
        self.assertEqual(self.window(INTRO, intro_end=95), (125, 155, "intro"))

    def test_after_intro_without_an_intro_uses_the_fixed_time(self):
        self.assertEqual(self.window(INTRO), (300, 330, "fixed"))
        self.assertEqual(self.window(INTRO, outro_start=1300), (300, 330, "fixed"))  # outro-only .edl

    def test_fixed_mode_ignores_the_edl(self):
        self.assertEqual(self.window(FIXED, intro_end=95, outro_start=1300), (300, 330, "fixed"))

    def test_fixed_time_depends_on_the_episode_length(self):
        self.assertEqual(self.window(FIXED, total=600, long_min=10, short_min=2), (120, 150, "fixed"))
        self.assertEqual(self.window(FIXED, total=1440, long_min=10, short_min=2), (600, 630, "fixed"))

    def test_unknown_mode_behaves_like_near_end(self):
        self.assertEqual(self.window(99, outro_start=1300), self.window(NEAR, outro_start=1300))


class PromptStateTests(unittest.TestCase):
    def test_unknown_without_a_duration(self):
        self.assertEqual(state(FIXED, 100, total=0), logic.STATE_UNKNOWN)

    def test_near_end_wait_now_missed(self):
        self.assertEqual(state(NEAR, 1000, outro_start=1300), logic.STATE_WAIT)
        self.assertEqual(state(NEAR, 1270, outro_start=1300), logic.STATE_NOW)
        self.assertEqual(state(NEAR, 1299.9, outro_start=1300), logic.STATE_NOW)

    def test_near_end_matches_1_1_0_when_an_outro_is_known(self):
        for outro in (1300, 9999, 20):
            for current in range(0, 1445, 3):
                old = reference_1_1_0(current, 1440, outro, 30)
                new = state(NEAR, current, outro_start=outro) == logic.STATE_NOW
                self.assertEqual(old, new, (outro, current))

    def test_after_intro_wait_now_missed(self):
        self.assertEqual(state(INTRO, 100, intro_end=95), logic.STATE_WAIT)
        self.assertEqual(state(INTRO, 125, intro_end=95), logic.STATE_NOW)
        self.assertEqual(state(INTRO, 154.9, intro_end=95), logic.STATE_NOW)
        self.assertEqual(state(INTRO, 155, intro_end=95), logic.STATE_MISSED)

    def test_late_start_gets_no_prompt_for_that_episode(self):
        # resumed 31 seconds after the trigger point (D-018)
        self.assertEqual(state(FIXED, 331), logic.STATE_MISSED)
        self.assertEqual(state(FIXED, 329.9), logic.STATE_NOW)

    def test_never_in_the_first_seconds(self):
        self.assertEqual(state(NEAR, 2, total=100, outro_start=20, notify=30), logic.STATE_WAIT)
        self.assertEqual(state(NEAR, 5, total=100, outro_start=20, notify=30), logic.STATE_NOW)

    def test_trigger_point_beyond_the_episode_is_missed_at_once(self):
        # 11 minute episode, fixed time 15 minutes is not possible (short range is 1-5)
        # but the intro end + 30 s can still be later than the episode
        self.assertEqual(state(INTRO, 10, total=100, intro_end=95), logic.STATE_MISSED)

    def test_window_is_cut_at_the_end_of_the_video(self):
        # trigger at 310 s in a 320 s video: the window ends with the video
        self.assertEqual(state(FIXED, 319, total=320), logic.STATE_NOW)
        self.assertEqual(state(FIXED, 320, total=320), logic.STATE_MISSED)

    def test_fixed_mode_short_and_long_episodes(self):
        self.assertEqual(state(FIXED, 125, total=600, long_min=10, short_min=2), logic.STATE_NOW)
        self.assertEqual(state(FIXED, 125, total=1440, long_min=10, short_min=2), logic.STATE_WAIT)


class CountingPerModeTests(unittest.TestCase):
    def tracker(self, episodes):
        tracker = logic.BingeTracker(clock=FakeClock())
        for index in range(episodes):
            tracker.episode_started("ep%d" % index)
            tracker.playback_ended()
        return tracker

    def due(self, mode, every, episodes):
        tracker = logic.BingeTracker(clock=FakeClock())
        result = []
        for index in range(episodes):
            tracker.episode_started("ep%d" % index)
            result.append(tracker.prompt_due(every, mode))
            tracker.playback_ended()
        return result

    def test_near_end_asks_in_episode_n(self):
        self.assertEqual(self.due(NEAR, 3, 7), [False, False, True, False, False, True, False])

    def test_after_intro_asks_in_episode_n_plus_1(self):
        self.assertEqual(self.due(INTRO, 3, 8), [False, False, False, True, False, False, True, False])

    def test_fixed_mode_asks_in_episode_n_plus_1(self):
        self.assertEqual(self.due(FIXED, 2, 6), [False, False, True, False, True, False])

    def test_default_mode_is_the_1_1_0_rule(self):
        tracker = self.tracker(3)
        self.assertTrue(tracker.prompt_due(3))

    def test_every_one_asks_in_every_episode_after_the_first_in_new_modes(self):
        self.assertEqual(self.due(INTRO, 1, 3), [False, True, True])
        self.assertEqual(self.due(NEAR, 1, 3), [True, True, True])

    def test_never_with_zero_interval(self):
        for mode in (NEAR, INTRO, FIXED):
            self.assertEqual(self.due(mode, 0, 3), [False, False, False])


class OwedPromptTests(unittest.TestCase):
    def test_missed_prompt_is_owed_to_the_next_episode(self):
        tracker = logic.BingeTracker(clock=FakeClock())
        for index in range(3):
            tracker.episode_started("ep%d" % index)
            tracker.playback_ended()
        self.assertTrue(tracker.prompt_due(3, NEAR))      # episode 3 is due ...
        tracker.mark_owed()                                # ... but it was missed
        tracker.episode_started("ep3")
        self.assertTrue(tracker.prompt_due(3, NEAR))       # episode 4 asks (owed)

    def test_showing_the_prompt_clears_what_was_owed(self):
        tracker = logic.BingeTracker(clock=FakeClock())
        tracker.episode_started("a")
        tracker.mark_owed()
        tracker.prompt_shown()
        self.assertFalse(tracker.owed)
        self.assertFalse(tracker.prompt_due(3, NEAR))

    def test_stop_and_reset_clear_what_was_owed(self):
        tracker = logic.BingeTracker(clock=FakeClock())
        tracker.episode_started("a")
        tracker.mark_owed()
        tracker.stopped()
        self.assertFalse(tracker.owed)
        tracker.episode_started("b")
        tracker.mark_owed()
        tracker.reset()
        self.assertFalse(tracker.owed)

    def test_nothing_is_owed_before_any_episode(self):
        tracker = logic.BingeTracker(clock=FakeClock())
        tracker.mark_owed()
        self.assertFalse(tracker.owed)
        self.assertFalse(tracker.prompt_due(1, FIXED))

    def test_a_long_idle_gap_starts_a_new_session_but_keeps_nothing_due_by_count(self):
        clock = FakeClock()
        tracker = logic.BingeTracker(clock=clock)
        tracker.episode_started("a")
        tracker.playback_ended()
        clock.advance(31 * 60)
        tracker.episode_started("b")
        self.assertEqual(tracker.count, 1)


class NextStepTests(unittest.TestCase):
    def test_now_and_skipper_free_shows_the_prompt(self):
        self.assertEqual(logic.next_step(logic.STATE_NOW, False), logic.STEP_SHOW)

    def test_now_and_skipper_busy_waits(self):  # INTEROP rule 1
        self.assertEqual(logic.next_step(logic.STATE_NOW, True), logic.STEP_WAIT)

    def test_missed_is_missed_even_if_the_skipper_is_busy(self):  # INTEROP rule 2
        self.assertEqual(logic.next_step(logic.STATE_MISSED, True), logic.STEP_MISSED)
        self.assertEqual(logic.next_step(logic.STATE_MISSED, False), logic.STEP_MISSED)

    def test_wait_and_unknown_do_nothing(self):
        for busy in (True, False):
            self.assertEqual(logic.next_step(logic.STATE_WAIT, busy), logic.STEP_IDLE)
            self.assertEqual(logic.next_step(logic.STATE_UNKNOWN, busy), logic.STEP_IDLE)

    def test_waiting_ends_in_a_prompt_or_in_missed(self):
        # A fixed prompt due at 300 s while the skipper is busy for a while.
        states = [state(FIXED, second) for second in (299, 300, 310, 329, 330)]
        busy_until_320 = [logic.next_step(s, second < 320) for s, second in zip(states, (299, 300, 310, 329, 330))]
        self.assertEqual(busy_until_320, [logic.STEP_IDLE, logic.STEP_WAIT, logic.STEP_WAIT,
                                          logic.STEP_SHOW, logic.STEP_MISSED])
        always_busy = [logic.next_step(s, True) for s in states]
        self.assertEqual(always_busy, [logic.STEP_IDLE, logic.STEP_WAIT, logic.STEP_WAIT,
                                       logic.STEP_WAIT, logic.STEP_MISSED])
