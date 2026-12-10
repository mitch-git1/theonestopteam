import unittest

from helpers import load

flags = load("service.the.edl.skipper", "resources/lib/flags.py", "flags_under_test")


class FakeClock(object):
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class FakeWindow(object):
    def __init__(self):
        self.props = {}
        self.writes = 0

    def setProperty(self, key, value):
        self.props[key] = value
        self.writes += 1

    def getProperty(self, key):
        return self.props.get(key, "")

    def clearProperty(self, key):
        self.props.pop(key, None)


class BrokenWindow(object):
    def setProperty(self, key, value):
        raise RuntimeError("boom")

    def getProperty(self, key):
        raise RuntimeError("boom")

    def clearProperty(self, key):
        raise RuntimeError("boom")


class IsBusyTests(unittest.TestCase):
    def test_missing_empty_and_garbage_are_not_busy(self):
        for value in (None, "", "abc", "nan", "inf", "-inf", "1,5"):
            self.assertFalse(flags.is_busy(value, 1000.0), value)

    def test_fresh_flag_is_busy(self):
        self.assertTrue(flags.is_busy(flags.make_value(1000.0), 1000.0))
        self.assertTrue(flags.is_busy(flags.make_value(1000.0), 1004.9))

    def test_exactly_five_seconds_old_is_stale(self):
        self.assertFalse(flags.is_busy(flags.make_value(1000.0), 1005.0))
        self.assertFalse(flags.is_busy(flags.make_value(1000.0), 1100.0))

    def test_far_future_stamp_is_not_busy(self):
        self.assertFalse(flags.is_busy(flags.make_value(1006.0), 1000.0))
        self.assertTrue(flags.is_busy(flags.make_value(1005.0), 1000.0))  # exactly 5 s ahead

    def test_custom_max_age(self):
        self.assertFalse(flags.is_busy(flags.make_value(1000.0), 1002.0, max_age=2.0))
        self.assertTrue(flags.is_busy(flags.make_value(1000.0), 1001.9, max_age=2.0))

    def test_flag_names_are_namespaced_and_different(self):
        self.assertTrue(flags.SKIPPER_FLAG.startswith("theonestopteam."))
        self.assertTrue(flags.WATCHER_FLAG.startswith("theonestopteam."))
        self.assertNotEqual(flags.SKIPPER_FLAG, flags.WATCHER_FLAG)


class FlagBoardTests(unittest.TestCase):
    def boards(self):
        clock, window = FakeClock(), FakeWindow()
        skipper = flags.FlagBoard(window, flags.SKIPPER_FLAG, flags.WATCHER_FLAG, clock)
        watcher = flags.FlagBoard(window, flags.WATCHER_FLAG, flags.SKIPPER_FLAG, clock)
        return clock, window, skipper, watcher

    def test_nobody_busy_to_start_with(self):
        _, _, skipper, watcher = self.boards()
        self.assertFalse(skipper.other_busy())
        self.assertFalse(watcher.other_busy())

    def test_each_addon_sees_only_the_other_ones_flag(self):
        _, _, skipper, watcher = self.boards()
        skipper.raise_flag()
        self.assertTrue(watcher.other_busy())
        self.assertFalse(skipper.other_busy())

    def test_lowering_clears_the_flag(self):
        _, _, skipper, watcher = self.boards()
        skipper.raise_flag()
        skipper.lower_flag()
        self.assertFalse(watcher.other_busy())

    def test_a_flag_nobody_refreshes_expires_after_five_seconds(self):
        clock, _, skipper, watcher = self.boards()
        skipper.raise_flag()
        clock.advance(4.9)
        self.assertTrue(watcher.other_busy())
        clock.advance(0.2)
        self.assertFalse(watcher.other_busy())  # a crashed skipper cannot block the watcher

    def test_refreshing_keeps_the_flag_alive(self):
        clock, _, skipper, watcher = self.boards()
        for _ in range(30):
            skipper.raise_flag()
            clock.advance(0.5)
            self.assertTrue(watcher.other_busy())

    def test_writes_are_throttled_to_about_once_a_second(self):
        clock, window, skipper, _ = self.boards()
        for _ in range(10):
            skipper.raise_flag()
            clock.advance(0.1)          # one second in total
        self.assertEqual(window.writes, 1)
        skipper.raise_flag()            # a full second has passed
        self.assertEqual(window.writes, 2)

    def test_raising_again_right_after_lowering_writes_at_once(self):
        _, window, skipper, watcher = self.boards()
        skipper.raise_flag()
        skipper.lower_flag()
        skipper.raise_flag()
        self.assertEqual(window.writes, 2)
        self.assertTrue(watcher.other_busy())

    def test_lowering_twice_is_harmless(self):
        _, _, skipper, _ = self.boards()
        skipper.lower_flag()
        skipper.lower_flag()

    def test_a_broken_window_never_raises_and_means_not_busy(self):
        board = flags.FlagBoard(BrokenWindow(), flags.SKIPPER_FLAG, flags.WATCHER_FLAG, FakeClock())
        board.raise_flag()
        board.lower_flag()
        self.assertFalse(board.other_busy())

    def test_clock_going_backwards_still_writes(self):
        clock, window, skipper, _ = self.boards()
        skipper.raise_flag()
        clock.advance(-60)
        skipper.raise_flag()
        self.assertEqual(window.writes, 2)


if __name__ == "__main__":
    unittest.main()
