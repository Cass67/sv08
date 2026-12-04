# Host-side files (not in this config dir on the printer)
Copies of system files changed 2026-12-03/04 to stop "Timer too close" on print start.
Paths mirror the real locations (`home/scripts` = `/home/biqu/scripts`).
Restore on a fresh CB1 image: copy each file back as root, then
`systemctl daemon-reload`, restart klipper/moonraker/crowsnest/octoeverywhere/nginx,
`chmod 755 /usr/local/bin/precache-gcode`, reboot.
Also re-link the Klipper extra:
`ln -sf ~/printer_data/config/klipper_extras/timing_margin.py ~/klipper/klippy/extras/`
Full background: ../timing_margin_README.md
