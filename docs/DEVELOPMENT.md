# Development notes

Everything Kodi downloads is generated from the sources in `addons/` by one script, so the repository can never drift out of sync with the code. (Current version: 1.0.0.)

## Repository layout

```
addons/                      <- the source of every addon (edit these)
  repository.theonestopteam/
  service.the.edl.skipper/
  service.the.playback.watcher/
  script.avatar.selector/
docs/                        <- Kodi file-source listing + repository zip (generated)
repo/zips/                   <- what Kodi downloads: addons.xml, addons.xml.md5, zips, artwork (generated)
tools/build_repo.py          <- validates the addons and generates repo/ and docs/
tests/                       <- unit tests
.github/workflows/ci.yml     <- runs the tests and rebuilds repo/ on every push to main
```

`repo/` and `docs/index.html` are generated. Never edit them by hand.

## Commands (Python 3.8+)

```bash
python -m unittest discover -s tests -v     # tests
python tools/build_repo.py                  # validate + rebuild repo/ and docs/
python tools/build_repo.py --check          # exit 1 if repo/ is stale (used by CI)
```

## Releasing a new version

1. Change the code under `addons/<id>/`.
2. Bump `version` in all four `addon.xml` files (they share one version number), update `<news>` and each `changelog.txt`.
3. Update the zip name in `README.md`, then run `python tools/build_repo.py` and commit everything.
4. Tag the commit (`vMAJOR.MINOR.PATCH`) and push. If CI committed a rebuild, pull before your next push.

Kodi only offers an update when an addon's version number is higher, and it never downgrades. Zips of earlier versions stay in `repo/zips/<id>/` for a manual **Install from zip**.

## One-time GitHub setup

- **Settings -> Pages**: deploy from branch `main`, folder `/docs`. This serves `https://mitch-git1.github.io/theonestopteam/`, which is the source Kodi users add in the File manager.
- **Settings -> Actions -> General -> Workflow permissions**: *Read and write*, so CI can commit the rebuilt `repo/`.

## About docs/index.html

Kodi's file browser only understands links written as `<a href="...">`, one per line, and shows every one of them as an entry. The page therefore contains exactly one link (the repository zip). Do not add other links to it; a test enforces this.
