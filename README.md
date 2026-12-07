# Sovol SV08: Klipper config

Live config from my SV08 (`~/printer_data/config` on the printer). Stock Sovol board
(Allwinner H616 host + STM32F103 MCU), Sovol toolhead board, BTT Eddy USB probe,
mainline Klipper with DEMON Klipper Essentials + KAMP_LiTE.

**Status: frozen.** Reliable since the December 2026 fix below. No Klipper, DEMON, config
or host changes unless something actually breaks. OS updates are optional.

---

## The fix: "MCU 'mcu' shutdown: Timer too close" on print start (Dec 2026)

### Symptom
The first print after the printer had been idle a while often died a few seconds into
`PRINT_START` with `Timer too close`. Rebooting and printing again almost always worked.
Job history shows it from Feb to Nov 2026 (last on 2026-11-27).

### Cause
Not a memory leak, not the eMMC, not the USB link. Klipper's host loop is single
threaded. During `PRINT_START`, DEMON's G28 override and the eddy probe macros keep it busy
for **0.10-0.26 s** (logged as `Reactor ... busy for X`). Klipper only queues new moves
**0.25 s** ahead of the MCU, so any freeze over ~0.25 s starved the MCU and it shut down.
The H616 (4x Cortex-A53) is slow enough that this happened at nearly every start. After a
long idle the `ondemand` governor had dropped the CPU to 480 MHz, which tipped it over
more often. Nov 27 died at **0.258 s**.

### What was done

| Change | Where | Why |
|---|---|---|
| Wider Klipper scheduling margin: `BUFFER_TIME_START` 0.25→**0.5**, `BGFLUSH_LOW/HIGH_TIME` 0.2/0.4→**0.4/0.8** | `klipper_extras/timing_margin.py` (symlinked into `~/klipper/klippy/extras/`), enabled by `[timing_margin]` in `printer.cfg` | **The main fix.** Raises the freeze limit from ~0.25 s to ~0.5 s. Cost: moves start ~0.25 s later after a home/pause. No quality effect. Details: [`timing_margin_README.md`](timing_margin_README.md) |
| CPU governor `performance`, pinned 1512 MHz (H616 max) | `/etc/default/cpufrequtils` (was `ENABLE=false`, so never applied) | No slow ramp-up from 480 MHz when a print starts after idle |
| Klipper: nice -10, realtime IO, CPUs 2-3 only | `/etc/systemd/system/klipper.service.d/{priority,affinity}.conf` | Klipper gets its own cores and wins any contention |
| Moonraker, crowsnest, OctoEverywhere, nginx on CPUs 0-1; webcam + OE nice 10, idle IO | `/etc/systemd/system/<svc>.service.d/` | Keeps them off Klipper's cores |
| eMMC IO scheduler `bfq` | `/etc/udev/rules.d/60-mmc-bfq.rules` + `/etc/modules-load.d/bfq.conf` | Only scheduler that honours the IO priorities above |
| gcode file read into RAM at print start | `/usr/local/bin/precache-gcode`, called from DEMON `_CUSTOM_PRE_START` in `Demon_User_Files/demon_custom_expansion_v2.0.0.cfg` | Klipper never waits on the eMMC mid-print |
| Klipper frozen at `v0.14.0-7` (`e6c3e65f`) | `moonraker.conf` → `[update_manager klipper] pinned_commit` | Reliability over features. `timing_margin.py` depends on Klipper internals |
| TRSYNC_TIMEOUT sed retired | `~/scripts/sv08_update_mcus.sh` | Stock has been 0.05 since 2025; also a different error |

Copies of every file outside this folder are in [`host/`](host/), laid out by their real
paths.

### Result

| | Before | After |
|---|---|---|
| Freeze limit | ~0.25 s | ~0.5 s |
| Worst freeze at print start | 0.19-0.26 s | 0.11 s (cold dry run), 0.149 s (benchy) |
| First print after 93 h idle, no reboot (2026-12-07) | used to fail | **0.152 s, clean start** |

### Health check
After a print following a long idle:

```bash
grep -o "busy for [0-9.]*" ~/printer_data/logs/klippy.log | sort -k3 -n | tail -3
```

| Worst freeze | Meaning |
|---|---|
| < 0.25 s | fine (normal is ~0.15 s) |
| 0.25-0.35 s | watch it |
| > 0.35 s | close to failing again |

If it climbs, the real fix is a faster host. The H616 is soldered to the Sovol board, so
that means a new mainboard, e.g. BTT Manta M8P V2 + Raspberry Pi CM4. The Sovol toolhead
board can stay: it's USB, so it only needs an adapter cable.

---

## Versions (deliberately pinned)

| Part | Version | Notes |
|---|---|---|
| Klipper (host) | v0.14.0-7 `e6c3e65f` | pinned in `moonraker.conf` |
| MCU firmware (`mcu`, `extra_mcu`, `eddy`) | v0.13.0-745 `f0892d82` (built 2026-09-02) | lags the host on purpose: same 149-command set, and the firmware diff only touches hardware this printer doesn't use. Reflash all three with `~/scripts/sv08_update_mcus.sh` only if Klipper is ever unpinned |
| DEMON Klipper Essentials | `a7fd49d` (config v2.3.7) | Moonraker update entry commented out. Recorded here as a gitlink (no `.gitmodules`) |
| OS | Armbian (trixie), kernel 6.18.65 | the only part still updated |

---

## Restore onto a freshly flashed board

1. Flash the BTT CB1 Armbian image to the eMMC and install Klipper, Moonraker, Mainsail
   and crowsnest with KIAUH. Check out Klipper `e6c3e65f`.
2. Clone this repo to `~/printer_data/config`. Clone DEMON into
   `Demon_Klipper_Essentials_Unified/` and `git checkout a7fd49d`.
3. Install the `gcode_shell_command` extension. DEMON needs it; restore it from
   `~/kiauh/kiauh/extensions/gcode_shell_cmd/assets/`, or install it from KIAUH's
   extensions menu.
4. Link the extra:
   `ln -sf ~/printer_data/config/klipper_extras/timing_margin.py ~/klipper/klippy/extras/`
5. Copy the `host/` files back to their real paths as root,
   `chmod 755 /usr/local/bin/precache-gcode`, run `systemctl daemon-reload`, and reboot.
   See [`host/README.md`](host/README.md).
6. Check: `klippy.log` shows `timing_margin: {...}`, `scaling_governor` reads
   `performance`, and `/sys/block/mmcblk2/queue/scheduler` shows `[bfq]`.

---

## Gotchas (learned the hard way)

- **A Klipper update deletes `klippy/extras/gcode_shell_command.py`** and the
  `timing_margin.py` symlink. The update script re-links `timing_margin`, and if the link is
  missing Klipper refuses to start with a `[timing_margin]` config error.
- **DEMON's `demon_user_files_handler_v1.0.7.cfg`** upstream has literal `/home/$USER/`
  paths. Klipper doesn't expand those, so the copy in `Demon_User_Files/` has `$USER`
  substituted. Redo that after any DEMON update.
- **After a DEMON update**, check `_CUSTOM_PRE_START` still runs `precache_gcode` and
  `pre_start: True` is still set. DEMON's updaters can swap the user files.
- **DEMON v3 renamed `eddy_ng_*` settings to `eddy_*`.** The migration tool silently
  reverts them to defaults, so check `eddy_tap_bed_off` by hand.
- **QGL `horizontal_move_z` must be above the probe's `descend_z`** (5.0 here vs 2.0).
  Otherwise you get "Probe triggered prior to movement".
- **Mainsail "Error updating system packages"** usually means the Armbian mirror it was
  sent to is mid-sync and missing a file. Retry later.
- Don't hand-edit files in `~/klipper`. Moonraker marks the repo dirty and updates fight
  it. Use an extra like `timing_margin.py` instead.
