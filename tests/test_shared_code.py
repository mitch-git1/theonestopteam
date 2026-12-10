import os
import unittest

from helpers import ADDONS


SHARED_MODULES = ("edl.py", "flags.py", "colour_picker.py")


class SharedCodeTests(unittest.TestCase):
    def test_shared_modules_are_identical_in_both_addons(self):
        for name in SHARED_MODULES:
            contents = []
            for addon in ("service.the.edl.skipper", "service.the.playback.watcher"):
                with open(os.path.join(ADDONS, addon, "resources", "lib", name), "rb") as handle:
                    contents.append(handle.read())
            self.assertEqual(contents[0], contents[1],
                             "%s differs between the addons - edit one and copy it to the other" % name)


if __name__ == "__main__":
    unittest.main()
