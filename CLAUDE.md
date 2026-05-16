# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Roach motor-control scripts and vendor examples for the Yahboom 4-channel encoder motor driver module on a Raspberry Pi. The active work lives in `scripts/`; `vendor_src/` and `docs/` are reference material.

## Hardware Interface

The motor board connects via USB-C, enumerating as a CH340 serial adapter at `/dev/ttyUSB0`. Protocol: `115200 8N1`, ASCII commands framed as `$command:args#`. Do not use I2C (address `0x26`) and UART simultaneously; USB serial is the working path.

## Scripts

`scripts/roach_motor_usb.py` — main driver and CLI. Contains `RoachMotorUsb` class (wraps `pyserial`) plus subcommands for all motor operations.

`scripts/tank_drive_ps4.py` — imports `RoachMotorUsb` from `roach_motor_usb` (run from `scripts/` or ensure it is on `PYTHONPATH`). Reads `/dev/input/js0` directly via `os.read` with `struct` — no external joystick library needed. No deadman; sticks drive directly.

## Common Commands

```bash
# Validate Python edits before committing
python3 -m py_compile scripts/<file>.py

# Apply current M1 encoder calibration to the board (run after power-cycle)
python3 scripts/roach_motor_usb.py configure --motor-type 3 --line 11 --phase 34 --diameter 68 --deadzone 1250

# PWM-zero/coast (preferred stop — avoids encoder motor backdrive resistance)
python3 scripts/roach_motor_usb.py coast

# Hard stop (speed-zero — encoder motors will resist backdrive)
python3 scripts/roach_motor_usb.py stop

# Stream encoder frames for N seconds
python3 scripts/roach_motor_usb.py monitor --total --realtime --seconds 10

# PS4 tank drive (Cross/X to exit)
python3 scripts/tank_drive_ps4.py
```

## Motor Calibration Facts

- M1 ticks per output revolution: **1496.1** (use this for host-side odometry)
- Board config that matches: `line=11`, `phase=34` → `11 × 34 × 4 = 1496`
- `diameter=68` is a placeholder; update if relying on `$MSPD` in physical units
- Conservative closed-loop speed target: ≤ 200 (spd=300 does not reliably track higher than ~200 under test)

## Protocol Quick Reference

```
$pwm:m1,m2,m3,m4#      PWM, range -3600..3600
$spd:m1,m2,m3,m4#      Closed-loop speed, range -1000..1000
$upload:a,b,c#          Enable reports: total ticks, 10 ms deltas, speed
$upload:0,0,0#          Disable reports
$MAll:m1,m2,m3,m4#     Response: cumulative raw tick counts
$MTEP:m1,m2,m3,m4#     Response: 10 ms raw tick deltas
$MSPD:m1,m2,m3,m4#     Response: board-calculated speed
```

Prefer `$MAll` or `$MTEP` for raw odometry; do unit conversion in host software.

## Vendor Source

`vendor_src/` mirrors the Yahboom SDK examples grouped by platform (`Arduino/`, `ESP32/`, `STM32/`, `MSPM0/`, `PICO2/`, `RPi5/`, `Jetson NANO/`, `RDK X5/`). There is no repo-wide build — use the appropriate toolchain per target:

- Python examples: `python3 <file>.py`
- ESP32: `idf.py build` from the project directory
- Arduino: Arduino IDE / Arduino CLI
- STM32 / MSPM0: Keil or CCS IDE

Keep changes inside the matching target directory. There is no automated test suite; validate on hardware or an emulator and document observed behavior in the pull request.
