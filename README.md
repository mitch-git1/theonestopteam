# The One Stop Team

Kodi addons by The One Stop Team: skip intros and outros, get asked "Are you still watching?" during long binges, and pick a picture for your Kodi profile.

> Not affiliated with or endorsed by Team Kodi. Provided as is, without warranty.

Current version: **1.2.0**. Works on Kodi 19 and newer.

## Install

1. In Kodi, switch on **Settings -> System -> Add-ons -> Unknown sources**.
2. Go to **Settings -> File manager -> Add source**, enter `https://mitch-git1.github.io/theonestopteam/` and name it `onestopteam`.
3. Go to **Add-ons -> Install from zip file -> onestopteam** and choose `repository.theonestopteam-1.2.0.zip`.
4. Go to **Add-ons -> Install from repository -> The One Stop Team Repository** and pick an addon.

The repository then keeps your addons up to date automatically.

Prefer a file? [Download repository.theonestopteam-1.2.0.zip](https://raw.githubusercontent.com/mitch-git1/theonestopteam/main/docs/repository.theonestopteam-1.2.0.zip) and pick it in step 3 instead. It installs the same repository and updates the same way.

## Addons

| | Addon | What it does |
|---|---|---|
| <img src="addons/service.the.edl.skipper/icon.png" width="64"> | **The EDL Skipper** | Shows a Skip Intro / Skip Outro popup, or skips automatically, using `.edl` files next to your videos. Shows an "Up next" card for the following episode. Popup and title card colours can be changed. |
| <img src="addons/service.the.playback.watcher/icon.png" width="64"> | **The Playback Watcher** | Every few episodes it asks "Are you still watching?": near the end of the episode, a little after the intro, or at a fixed time. Continue, stop or snooze; if nobody answers it stops (or carries on, your choice). Prompt colours can be changed. Works alone or together with The EDL Skipper. |
| <img src="addons/script.avatar.selector/icon.png" width="64"> | **Avatar Selector** | Pick a profile picture from 120 bundled avatars, or choose a picture of your own (PNG, JPG or WebP), with a live preview. |


## EDL files

Put a text file next to the video with the same name and the extension `.edl`. Each line is `start end action`. Times are seconds (`94.5`) or clock times (`1:34`). Action `2` marks an intro and `4` marks an outro. The first valid line of each type is used.

```
0:12 1:34 2
22:40 24:10 4
```

All other EDL actions are ignored, so normal EDL files keep working. Full details are in [docs/EDL_FORMAT.md](docs/EDL_FORMAT.md).

## Avatar Selector: please read

Kodi keeps your profile list in memory and may write it back when it exits normally, which can undo the change. To make the new picture stick, Avatar Selector closes Kodi immediately after you confirm (the same effect as killing the process), so anything unsaved is lost. Reopen Kodi afterwards. A backup of `profiles.xml` is kept as `profiles.xml.bak`.

## Licences

- **Code:** [GPL-3.0-or-later](LICENSE). You are free to use, copy and modify it; if you share a modified version, it must stay under the same licence.
- **Icons and fanart:** made for this project, released under the same licence as the code. The lettering in the icons is set in [Inter](https://rsms.me/inter/) (SIL Open Font License 1.1).
- **Avatar pictures:** CC0 1.0 (see Credits below).
- **Screenshots:** not covered by the GPL. They contain frames from *Pioneer One* (see Credits below) and keep that series' licence.

## Credits

The 120 bundled avatar pictures were generated with [DiceBear](https://www.dicebear.com/) in six styles: Thumbs, Shape Face, Bears, Cats and Pixel Art by DiceBear, and Notionists by Zoish. All six are released under [CC0 1.0 Universal (Public Domain Dedication)](https://creativecommons.org/publicdomain/zero/1.0/), free for personal and commercial use, modification and redistribution without restrictions. Credit is not required, but is given here with thanks. Details: [addons/script.avatar.selector/CREDITS.txt](addons/script.avatar.selector/CREDITS.txt).

The screenshots contain frames from *Pioneer One* (2010), created by Josh Bernhard and Bracey Smith and released under a Creative Commons Attribution-NonCommercial-ShareAlike (CC BY-NC-SA) licence. The screenshots are shared under the same CC BY-NC-SA terms and are not to be used commercially. They also show Kodi and its Estuary skin; Kodi is a trademark of the Kodi Foundation, and this project is not affiliated with Team Kodi.
