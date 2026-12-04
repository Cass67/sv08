# timing_margin — wider Klipper scheduling margin (added 2026-12-04)

## Why
The SV08's H616 host freezes Klipper's main loop for 0.1-0.26 s during
PRINT_START (DEMON G28 / eddy macros). Klipper only schedules new moves
0.25 s ahead of the MCU, so a freeze >0.25 s = `MCU 'mcu' shutdown: Timer too close`.
Happened on the first print after long idle (Feb-Nov 2026; last 2026-11-27, 0.258 s).

## What it does
`klipper_extras/timing_margin.py` (symlinked into `~/klipper/klippy/extras/`)
raises three internal Klipper constants at startup:

| constant | file | stock | now |
|---|---|---|---|
| BUFFER_TIME_START | klippy/toolhead.py | 0.25 | 0.5 |
| BGFLUSH_LOW_TIME | klippy/extras/motion_queuing.py | 0.2 | 0.4 |
| BGFLUSH_HIGH_TIME | klippy/extras/motion_queuing.py | 0.4 | 0.8 |

Values are set in printer.cfg `[timing_margin]` (buffer_time_start,
bgflush_low_time, bgflush_high_time). Cost: moves start ~0.25 s later after a
pause/home/dwell; pause/cancel react ~0.25 s slower. No print-quality effect.
Klipper repo stays clean (Moonraker doesn't flag it dirty).

## Check it is active
klippy.log after restart: `timing_margin: {'buffer_time_start': 0.5, ...}`
or Mainsail console: `QUERY... ` -> printer object `timing_margin`.

## Health check (do after the first print following a long idle)
    grep -o "busy for [0-9.]*" ~/printer_data/logs/klippy.log | sort -k3 -n | tail -3
<0.10 fine | 0.10-0.15 ok | 0.15-0.20 thin | >0.20 near failing.
With this module the hard limit is ~0.5 s instead of ~0.25 s.

## If Klipper won't start after an update ("Section 'timing_margin' is not a valid config section")
The symlink got wiped. Restore it:
    ln -sf ~/printer_data/config/klipper_extras/timing_margin.py ~/klipper/klippy/extras/timing_margin.py
    sudo systemctl restart klipper
(~/scripts/sv08_update_mcus.sh does this automatically.)
If the module breaks on a new Klipper (constant renamed), comment out
`[timing_margin]` in printer.cfg to run stock.

## Remove / undo
Delete the `[timing_margin]` section from printer.cfg, restart Klipper.
Disable it before reporting bugs upstream (non-stock internals).

## Related host tweaks (same day, 2026-12-03)
- CPU governor performance @1512 MHz: /etc/default/cpufrequtils
- klipper Nice -10 + realtime IO, CPUs 2-3: /etc/systemd/system/klipper.service.d/
- moonraker/crowsnest/octoeverywhere/nginx on CPUs 0-1, webcam+OE low prio
- eMMC scheduler bfq: /etc/udev/rules.d/60-mmc-bfq.rules + /etc/modules-load.d/bfq.conf
- gcode file pre-read into RAM at print start: /usr/local/bin/precache-gcode,
  hooked via DEMON _CUSTOM_PRE_START (Demon_User_Files/demon_custom_expansion_v2.0.0.cfg)

## Klipper is FROZEN (2026-12-04)
moonraker.conf has `[update_manager klipper]` with `pinned_commit: e6c3e65f...` (v0.14.0-7).
Mainsail "Update all" will NOT move Klipper; OS packages, Moonraker, Mainsail, crowsnest still update.
Reason: reliability over features, and timing_margin.py depends on Klipper internals.
To unfreeze: delete that section (backup moonraker.conf.bak-*), restart moonraker, update,
then check klippy.log still prints `timing_margin: {...}` and re-run a print-start test.
