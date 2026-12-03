# EDL files for The EDL Skipper and The Playback Watcher

An EDL ("edit decision list") is a plain text file that sits next to a video and has the same name with the extension `.edl`:

```
/TV/Show/Show - S01E01.mkv
/TV/Show/Show - S01E01.edl
```

## Format

One segment per line, separated by spaces or tabs:

```
<start> <end> <action>
```

| Field | Meaning |
|---|---|
| `start`, `end` | Seconds (`95`, `95.5`) or clock time (`1:35`, `0:01:35.5`). Frame numbers (`#1234`) are not supported. |
| `action` | `2` = **intro**, `4` = **outro** |

Lines starting with `#` followed by a non-digit are comments. Blank lines are ignored.

### Example

```
# Show - S01E01
0:00:12 0:01:34 2
22:40.5 24:10 4
```

This offers (or performs) a skip over the intro from 12 s to 1 min 34 s, and over the outro from 22 min 40.5 s to the end of the credits at 24 min 10 s.

## Notes

- All other EDL actions (0 cut, 1 mute, 3 commercial break) are ignored by these addons, so a normal EDL file keeps working. Kodi itself defines actions 0 to 3; **intro = 2 and outro = 4 are this project's convention**, and Kodi may treat action 2 as a scene marker. That is harmless.
- A malformed line is skipped and logged to `kodi.log`; the other lines still work.
- Segments shorter than one second are ignored.
- Sidecar files are looked up next to local files and network shares (`smb://`, `nfs://`, ...). They are not looked up for `plugin://` items, `stack://` items, PVR streams or web URLs with a query string.
- **The Playback Watcher** uses the first outro segment, when there is one, as the moment to ask "Are you still watching?" (otherwise the end of the video).
