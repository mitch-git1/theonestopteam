import unittest

from helpers import load

edl = load("service.the.edl.skipper", "resources/lib/edl.py", "edl_under_test")


class ParseEdlTests(unittest.TestCase):
    def test_parses_intro_and_outro(self):
        segments = edl.parse_edl("12.5 95 2\n1300 1400.25 4\n")
        self.assertEqual([(s.kind, s.start, s.end) for s in segments],
                         [("intro", 12.5, 95.0), ("outro", 1300.0, 1400.25)])

    def test_ignores_other_actions_comments_and_blank_lines(self):
        text = "# comment\n\n10 20 0\n30 40 1\n50 60 3\n70 80 2\n"
        self.assertEqual([s.kind for s in edl.parse_edl(text)], ["intro"])

    def test_one_bad_line_does_not_lose_the_rest(self):
        errors = []
        text = "abc def 2\n10 20 2\n5 x 4\n100 200 4\n"
        segments = edl.parse_edl(text, on_error=errors.append)
        self.assertEqual([(s.kind, s.start) for s in segments], [("intro", 10.0), ("outro", 100.0)])
        self.assertEqual(len(errors), 2)

    def test_clock_times(self):
        segments = edl.parse_edl("1:30 2:00.5 2\n0:20:00 0:21:30 4\n")
        self.assertEqual([(s.start, s.end) for s in segments], [(90.0, 120.5), (1200.0, 1290.0)])

    def test_rejects_negative_zero_length_and_non_finite(self):
        errors = []
        self.assertEqual(edl.parse_edl("-5 10 2\n10 10 2\n10 10.5 2\nnan 20 2\ninf 20 2\n", errors.append), [])
        self.assertEqual(len(errors), 5)

    def test_frame_based_lines_are_reported_not_treated_as_comments(self):
        errors = []
        self.assertEqual(edl.parse_edl("#100 #200 2\n", errors.append), [])
        self.assertEqual(len(errors), 1)

    def test_accepts_bytes_bom_tabs_and_crlf(self):
        data = "\ufeff10\t20\t2\r\n30\t40\t4\r\n".encode("utf-8")
        self.assertEqual(len(edl.parse_edl(data)), 2)

    def test_sorted_by_start(self):
        segments = edl.parse_edl("500 600 4\n10 20 2\n")
        self.assertEqual([s.kind for s in segments], ["intro", "outro"])

    def test_first_outro_start(self):
        self.assertEqual(edl.first_outro_start(edl.parse_edl("10 20 2\n500 600 4\n700 800 4\n")), 500.0)
        self.assertIsNone(edl.first_outro_start(edl.parse_edl("10 20 2\n")))

    def test_segment_key_is_unique_per_kind_and_start(self):
        a, b = edl.parse_edl("10 20 2\n10 20 4\n")
        self.assertNotEqual(a.key, b.key)

    # --- 1.2.0 (D-023): only the first valid intro and the first valid outro count ---

    def test_only_the_first_intro_and_first_outro_are_used(self):
        errors = []
        text = "10 20 2\n30 40 2\n500 600 4\n700 800 4\n"
        segments = edl.parse_edl(text, on_error=errors.append)
        self.assertEqual([(s.kind, s.start) for s in segments], [("intro", 10.0), ("outro", 500.0)])
        self.assertEqual(len(errors), 2)  # the two extra lines are reported

    def test_first_means_first_in_the_file_not_the_earliest_time(self):
        segments = edl.parse_edl("300 400 2\n10 20 2\n")
        self.assertEqual([(s.kind, s.start) for s in segments], [("intro", 300.0)])

    def test_a_bad_first_line_does_not_block_the_next_valid_one(self):
        segments = edl.parse_edl("abc def 2\n10 20 2\n")
        self.assertEqual([(s.kind, s.start) for s in segments], [("intro", 10.0)])

    def test_intro_2_with_old_outro_3_keeps_the_intro_only(self):
        segments = edl.parse_edl("10 20 2\n500 600 3\n")
        self.assertEqual([s.kind for s in segments], ["intro"])

    def test_intro_with_another_code_keeps_the_outro_only(self):
        segments = edl.parse_edl("10 20 3\n500 600 4\n")
        self.assertEqual([s.kind for s in segments], ["outro"])

    def test_other_actions_are_not_reported_as_errors(self):
        errors = []
        edl.parse_edl("10 20 0\n30 40 3\n", on_error=errors.append)
        self.assertEqual(errors, [])

    def test_first_intro_end(self):
        self.assertEqual(edl.first_intro_end(edl.parse_edl("12.5 95 2\n500 600 4\n")), 95.0)
        self.assertIsNone(edl.first_intro_end(edl.parse_edl("500 600 4\n")))
        self.assertIsNone(edl.first_intro_end([]))


class EdlPathTests(unittest.TestCase):
    def test_sidecar_paths(self):
        self.assertEqual(edl.edl_path_for("/tv/Show/S01E01.mkv"), "/tv/Show/S01E01.edl")
        self.assertEqual(edl.edl_path_for("smb://nas/tv/S01E01.mp4"), "smb://nas/tv/S01E01.edl")
        self.assertEqual(edl.edl_path_for("C:\\TV\\Show.S01E01.mkv"), "C:\\TV\\Show.S01E01.edl")

    def test_unsupported_locations(self):
        for path in ("plugin://plugin.video.x/?id=1.mkv", "stack://a.mkv , b.mkv", "pvr://channels/tv/1.pvr",
                     "https://host/video.mkv?token=1", "", None, "/tv/noextension"):
            self.assertIsNone(edl.edl_path_for(path), path)

    def test_plain_http_allowed(self):
        self.assertEqual(edl.edl_path_for("http://host/tv/ep.mkv"), "http://host/tv/ep.edl")


if __name__ == "__main__":
    unittest.main()
