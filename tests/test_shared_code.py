import os
import unittest

from helpers import ADDONS


class SharedCodeTests(unittest.TestCase):
    def test_edl_module_is_identical_in_both_addons(self):
        paths = [os.path.join(ADDONS, addon, "resources", "lib", "edl.py")
                 for addon in ("service.the.edl.skipper", "service.the.playback.watcher")]
        contents = []
        for path in paths:
            with open(path, "rb") as handle:
                contents.append(handle.read())
        self.assertEqual(contents[0], contents[1],
                         "edl.py differs between the addons - edit one and copy it to the other")


if __name__ == "__main__":
    unittest.main()
