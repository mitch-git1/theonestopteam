# The One Stop Team

Kodi addons by The One Stop Team: skip intros and outros, get asked "Are you still watching?" during long binges, and pick a picture for your Kodi profile.

> Not affiliated with or endorsed by Team Kodi. Provided as is, without warranty.

Current version: **1.0.0**. Requires Kodi 19 (Matrix) or newer.

## Install

1. In Kodi, switch on **Settings -> System -> Add-ons -> Unknown sources**.
2. Go to **Settings -> File manager -> Add source**, enter `https://mitch-git1.github.io/theonestopteam/` and name it `onestopteam`.
3. Go to **Add-ons -> Install from zip file -> onestopteam** and choose `repository.theonestopteam-1.0.0.zip`.
4. Go to **Add-ons -> Install from repository -> the one stop repository** and pick an addon.

The repository then keeps your addons up to date automatically.

Prefer a file? [Download repository.theonestopteam-1.0.0.zip](https://raw.githubusercontent.com/mitch-git1/theonestopteam/main/docs/repository.theonestopteam-1.0.0.zip) and pick it in step 3 instead. It installs the same repository and updates the same way.

## Addons

| | Addon | What it does |
|---|---|---|
| <img src="addons/service.the.edl.skipper/icon.png" width="64"> | **The EDL Skipper** | Shows a Skip Intro / Skip Outro popup, or skips automatically, using `.edl` files next to your videos. |
| <img src="addons/service.the.playback.watcher/icon.png" width="64"> | **The Playback Watcher** | After a number of episodes in a row it pauses near the end and asks "Are you still watching?" (continue, stop or snooze). |
| <img src="addons/script.avatar.selector/icon.png" width="64"> | **Avatar Selector** | Pick a profile picture from the bundled avatars. Kodi closes after you confirm so the new picture is applied. |


## EDL files

Put a text file next to the video with the same name and the extension `.edl`. Each line is `start end action`, with times in seconds. Action `2` marks an intro and `4` marks an outro.

```
12 94 2
1360.5 1450 4
```

## Licences

Code: [MIT](LICENSE). The bundled avatar pictures and the screenshots are not covered by the MIT licence.
