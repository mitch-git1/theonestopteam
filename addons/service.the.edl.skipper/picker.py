# -*- coding: utf-8 -*-
"""Script entry point, started from the addon settings (and by the Run button).

    RunScript(<addon id>,pick,<colour setting id>)
    RunScript(<addon id>,reset)
With no arguments it simply opens the addon settings.
"""
import sys

from resources.lib.colour_picker import main

if __name__ == "__main__":
    main(sys.argv[1:])
