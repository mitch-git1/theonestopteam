# The One Stop Team

Kodi addons by The One Stop Team: skip intros and outros, get asked "Are you still watching?" during long binges, and pick a picture for your Kodi profile.

> Not affiliated with or endorsed by Team Kodi. Provided as is, without warranty.

Current version: **1.1.0**. Requires Kodi 19 (Matrix) or newer.

## Install

1. In Kodi, switch on **Settings -> System -> Add-ons -> Unknown sources**.
2. Go to **Settings -> File manager -> Add source**, enter `https://mitch-git1.github.io/theonestopteam/` and name it `onestopteam`.
3. Go to **Add-ons -> Install from zip file -> onestopteam** and choose `repository.theonestopteam-1.1.0.zip`.
4. Go to **Add-ons -> Install from repository -> The One Stop Team Repository** and pick an addon.

The repository then keeps your addons up to date automatically.

Prefer a file? [Download repository.theonestopteam-1.1.0.zip](https://raw.githubusercontent.com/mitch-git1/theonestopteam/main/docs/repository.theonestopteam-1.1.0.zip) and pick it in step 3 instead. It installs the same repository and updates the same way.

## Addons

| | Addon | What it does |
|---|---|---|
| <img src="addons/service.the.edl.skipper/icon.png" width="64"> | **The EDL Skipper** | Shows a Skip Intro / Skip Outro popup, or skips automatically, using `.edl` files next to your videos. Shows an "Up next" card for the following episode. |
| <img src="addons/service.the.playback.watcher/icon.png" width="64"> | **The Playback Watcher** | Every few episodes it pauses near the end and asks "Are you still watching?". Continue, stop or snooze; if nobody answers it stops (or carries on, your choice). |
| <img src="addons/script.avatar.selector/icon.png" width="64"> | **Avatar Selector** | Pick a profile picture from 185 bundled avatars with a live preview. |


## EDL files

Put a text file next to the video with the same name and the extension `.edl`. Each line is `start end action`. Times are seconds (`94.5`) or clock times (`1:34`). Action `2` marks an intro and `4` marks an outro.

```
0:12 1:34 2
22:40 24:10 4
```

All other EDL actions are ignored, so normal EDL files keep working. Full details are in [docs/EDL_FORMAT.md](docs/EDL_FORMAT.md).

## Avatar Selector: please read

Kodi keeps your profile list in memory and may write it back when it exits normally, which can undo the change. To make the new picture stick, Avatar Selector closes Kodi immediately after you confirm (the same effect as killing the process), so anything unsaved is lost. A backup of `profiles.xml` is kept as `profiles.xml.bak`. In the addon's settings you can switch to **Quit Kodi normally**, which is gentler but may not stick on every setup.

## Licences

Code: [MIT](LICENSE). The bundled avatar pictures and the screenshots are not covered by the MIT licence.
