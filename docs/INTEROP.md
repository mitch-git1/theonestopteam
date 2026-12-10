# INTEROP: how the EDL Skipper and the Playback Watcher work together

**Status: CONFIRMED by the author on 2026-12-05 (bible Q5 and Q15) for 1.2.0. Hand-written file (like DEVELOPMENT.md and EDL_FORMAT.md). It is only changed when a new decision changes the rules.**

Each rule below is marked with where it comes from:

- **[CONFIRMED Qx]** the author answered this in the project bible
- **[CONFIRMED Q15]** rules 4 to 6, first suggested by the assistant and then confirmed by the author

## 1. The one big rule

`service.the.edl.skipper` and `service.the.playback.watcher` must **work alone AND together**. [CONFIRMED D-005]

- Neither addon lists the other in its `addon.xml` `<requires>`.
- Neither addon imports, calls or reads settings from the other.
- The only thing they share is a small status flag (section 2). If no flag is there, the other addon is simply "not installed or not busy", and the addon carries on as normal.
- Both addons ship their own identical copy of `resources/lib/edl.py`. [CONFIRMED Q8]

## 2. The flags

A flag is a Kodi **Home window property** (window id 10000). Both services are Python services, so both can read and write it. Kodi forgets all window properties when it restarts.

| Flag name | Written by | Set while |
|---|---|---|
| `theonestopteam.skipper.busy` | Skipper | any skipper dialog is on screen: the skip popup, the "Skipping in..." notice, the "Now watching / Up next" card |
| `theonestopteam.watcher.busy` | Watcher | its "Are you still watching?" prompt is open |

The value is the time it was last refreshed (`time.time()` as text).

**Short and self-expiring** [CONFIRMED Q5D, author: "as short as it needs, like 5 seconds"]:

- The owner **refreshes** its flag at least once every second while it is busy.
- A reader treats a flag as busy only if it is **less than 5 seconds old**.
- Missing, empty, unreadable or too-old value = **not busy**.
- A time stamp more than 5 seconds in the future (clock change) = **not busy**.
- The owner **clears** its flag when its dialog closes, when playback stops, when the service stops, and once when the service starts.
- So a crash can never leave the other addon waiting for more than 5 seconds.

## 3. The rules

These apply in **all three watcher modes** (near the end / after the intro / fixed time). [CONFIRMED Q5C: the author wants the handshake in every mode as long as it keeps everything working]

**Rule 1: the watcher waits for the skipper.** [CONFIRMED Q5A]
When the watcher's prompt is due and `skipper.busy` is set, the watcher does **not** show the prompt yet. It checks again every loop. As soon as the flag is gone it shows the prompt.

**Rule 2: the 30 second window still applies.** [CONFIRMED D-018 and Q5A]
The prompt may appear up to 30 seconds after its trigger point. If the skipper is still busy when that window ends, there is **no prompt for that episode**.

**Rule 3: the skipper wins if both would be on screen.** [CONFIRMED Q5B]
If the watcher's prompt is open and the skipper starts showing a dialog (`skipper.busy` appears), the watcher **closes its prompt**.
The author expects this to be practically impossible, because the watcher pauses playback while its prompt is open, so playback cannot move into an intro or outro. Rule 3 is only a safety net, for example when the user seeks while the prompt is open.
Closing because of this rule counts as "no answer, carry on": the watcher resumes playback **only if it paused it**, and never stops playback.

**Rule 4: the skipper never waits for the watcher.** [CONFIRMED Q15]
The skipper keeps working exactly as when alone. It never reads `watcher.busy` to hold back; it only shows its dialog and raises its own flag. (Rule 3 is how the watcher steps aside.)

**Rule 5: a prompt that was held back or closed is still owed.** [CONFIRMED Q15]
If the prompt was skipped by Rule 2 or closed by Rule 3, the episode counter is **not** reset. The next episode asks at its trigger point. (The counter still resets when playback is stopped, when a movie starts, and after a 30 minute gap, as in 1.1.0.)

**Rule 6: when the skipper is switched off or set to "do nothing".** [CONFIRMED Q15]
No skipper dialog = no `skipper.busy` flag = the watcher is never held back. A fixed-time prompt landing inside an intro is then shown as normal.

## 4. What this means in each mode

| Watcher mode | Where the two can meet | Result |
|---|---|---|
| After the intro (.edl intro end + 30 s) | Very unlikely: the 30 s gap was chosen so an intro popup or card has gone. Only the fixed-time fallback could land inside an intro. | Rules 1 and 2 cover it |
| Near the end (outro marker; with no outro marker the fixed time, D-025) | The skipper's outro popup or auto-skip notice and the watcher prompt both act around the outro; the fixed-time backup can land inside an intro or outro. | Rules 1 to 3 |
| Fixed time | The set time can land inside an intro or an outro. | Rules 1 to 3 |

## 5. Without the other addon

| Installed | What happens |
|---|---|
| Skipper only | It works as in 1.1.0. It writes its flag; nobody reads it. |
| Watcher only | It works. It never sees a skipper flag, so it is never held back. |
| Both | Rules 1 to 5 apply. |

## 6. How the code should be organised

- The flag logic is one small **pure** module, `resources/lib/flags.py`, with an identical copy in each addon (like `edl.py`; `tests/test_shared_code.py` fails if the copies differ). It holds `is_busy(value, now, max_age=5)`, the two flag names and a small `FlagBoard` helper, so it can be tested on a computer without Kodi.
- The flag names are constants in `flags.py`, so both addons always agree and a name is never typed twice.
- Every wait, skip and close caused by these rules is written to `kodi.log` at debug level with the reason, so a real Kodi test can show which rule fired.

## 7. Tests (tests/ folder, no Kodi needed)

- `is_busy`: missing, empty, garbage text, fresh, exactly 5 s old, older, and a time in the future
- Watcher timing with a busy skipper: gone before the 30 s window ends = prompt shown; still busy when it ends = no prompt, counter kept
- Closing the prompt (Rule 3): resumes only if the watcher paused, never stops playback
- Each addon with the other absent: no errors, no waiting

Real-Kodi checks are in section 14 of the project bible ("Both services together").

## 8. Still open

- Nothing. Bible questions Q16 to Q18 (counting per mode, short episodes, window details) may add a line to rule 5 ("still owed"); this file is updated if they do.
