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


class PromptWindowTests(unittest.TestCase):
    def test_uses_end_of_video_without_edl(self):
        self.assertFalse(logic.should_prompt(1000, 1440, None, 30))
        self.assertTrue(logic.should_prompt(1411, 1440, None, 30))
        self.assertFalse(logic.should_prompt(1440, 1440, None, 30))

    def test_uses_outro_start_when_still_ahead(self):
        self.assertTrue(logic.should_prompt(1270, 1440, 1290, 30))
        self.assertFalse(logic.should_prompt(1200, 1440, 1290, 30))

    def test_falls_back_to_end_when_already_past_outro_start(self):
        # Resumed inside the outro: the old code never prompted in this situation.
        self.assertEqual(logic.trigger_reference(1300, 1440, 1290), 1440)
        self.assertTrue(logic.should_prompt(1420, 1440, 1290, 30))

    def test_bad_outro_beyond_end_is_clamped(self):
        self.assertEqual(logic.trigger_reference(100, 1440, 99999), 1440)

    def test_not_in_first_seconds_and_needs_duration(self):
        self.assertFalse(logic.should_prompt(2, 20, None, 30))
        self.assertFalse(logic.should_prompt(50, 0, None, 30))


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
