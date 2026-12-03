import unittest

from helpers import load

episodes = load("service.the.edl.skipper", "resources/lib/episodes.py", "episodes_under_test")


def ep(season, number, title=""):
    return {"season": season, "episode": number, "title": title or "S%dE%d" % (season, number)}


class NextEpisodeTests(unittest.TestCase):
    def test_next_in_same_season(self):
        eps = [ep(1, 1), ep(1, 2), ep(1, 3)]
        self.assertEqual(episodes.find_next_episode(eps, 1, 2)["episode"], 3)

    def test_wraps_to_next_season_even_when_list_is_sorted_by_episode_number(self):
        # Sorting by episode number alone interleaves seasons; the result must still be S1E4.
        eps = [ep(1, 1), ep(2, 1), ep(3, 1), ep(1, 2), ep(2, 2), ep(1, 3), ep(1, 4)]
        nxt = episodes.find_next_episode(eps, 1, 3)
        self.assertEqual((nxt["season"], nxt["episode"]), (1, 4))

    def test_season_finale_goes_to_next_season_premiere(self):
        eps = [ep(1, 1), ep(1, 2), ep(2, 1), ep(2, 2)]
        nxt = episodes.find_next_episode(eps, 1, 2)
        self.assertEqual((nxt["season"], nxt["episode"]), (2, 1))

    def test_last_episode_has_no_next(self):
        self.assertIsNone(episodes.find_next_episode([ep(1, 1), ep(1, 2)], 1, 2))

    def test_specials_are_skipped_and_have_no_next(self):
        eps = [ep(0, 1), ep(1, 1), ep(1, 2)]
        self.assertEqual(episodes.find_next_episode(eps, 1, 1)["episode"], 2)
        self.assertIsNone(episodes.find_next_episode(eps, 0, 1))

    def test_gaps_in_numbering(self):
        self.assertEqual(episodes.find_next_episode([ep(1, 1), ep(1, 5), ep(1, 3)], 1, 1)["episode"], 3)

    def test_bad_input(self):
        self.assertIsNone(episodes.find_next_episode([ep(1, 2)], "", ""))
        self.assertIsNone(episodes.find_next_episode(None, 1, 1))
        self.assertIsNone(episodes.find_next_episode([{"season": "x"}, None, {}], 1, 1))


if __name__ == "__main__":
    unittest.main()
