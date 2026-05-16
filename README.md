# roach-motors

Roach motor-control notes and vendor examples for the Yahboom 4-channel encoder
motor driver module.

## Current Interface

Use the board's USB-C port from the Raspberry Pi. It enumerates as a CH340 USB
serial adapter, typically:

```bash
/dev/ttyUSB0
```

The USB connection is still the board's UART protocol. Use `115200 8N1` and
ASCII commands ending in `#`.

Do not use I2C and UART control at the same time. I2C is available at address
`0x26`, but USB serial has been the working bring-up path.

## Driver Script

The local USB serial CLI is:

```bash
python3 scripts/roach_motor_usb.py --help
```

Useful commands:

```bash
# Configure the current M1 encoder motor setup.
python3 scripts/roach_motor_usb.py configure --motor-type 3 --line 11 --phase 34 --diameter 68 --deadzone 1250

# Leave outputs in PWM-zero/coast mode. This avoids speed-hold resistance.
python3 scripts/roach_motor_usb.py coast

# Stop all motors, including speed-zero. This can make encoder motors resist backdrive.
python3 scripts/roach_motor_usb.py stop

# Monitor raw cumulative and 10 ms encoder tick frames.
python3 scripts/roach_motor_usb.py monitor --total --realtime --seconds 10

# Verify M1 encoder feedback while running closed-loop speed.
python3 scripts/roach_motor_usb.py verify-encoder --mode speed --value 300 --duration 2

# Calibrate ticks per output revolution by hand.
python3 scripts/roach_motor_usb.py calibrate-ticks --motor 1 --revs 10
```

## PS4 Tank Drive

The DualShock 4 can connect via **USB** or **Bluetooth**. Either way it appears
as `/dev/input/js0`:

```text
Sony Computer Entertainment Wireless controller
```

### Bluetooth pairing (first time)

```bash
bluetoothctl pairable on
bluetoothctl scan on   # hold PS + Share on controller until light bar blinks rapidly
bluetoothctl pair   98:B6:E9:7A:72:32
bluetoothctl trust  98:B6:E9:7A:72:32
bluetoothctl connect 98:B6:E9:7A:72:32
```

Once trusted the controller reconnects automatically on subsequent presses of the
PS button.

### Driving

Use this script to drive a two-track robot with M1 as the left track and M3 as
the right track:

```bash
python3 scripts/tank_drive_ps4.py
```

Controls:

```text
Left stick Y     M1 PWM
Right stick Y    M3 PWM
Cross/X          Coast and exit
```

Defaults are conservative:

```text
max PWM = 1200
joystick deadzone = 3500
update rate = 25 Hz
```

If a track runs backwards, use:

```bash
python3 scripts/tank_drive_ps4.py --invert-left
python3 scripts/tank_drive_ps4.py --invert-right
```

## UART Protocol Notes

Common commands:

```text
$pwm:m1,m2,m3,m4#       Direct PWM, range -3600..3600
$spd:m1,m2,m3,m4#       Closed-loop speed, range -1000..1000
$upload:a,b,c#          Enable reports: total ticks, 10 ms deltas, speed
$upload:0,0,0#          Disable reports
$mtype:x#               Motor type
$mline:n#               Encoder magnetic line count
$mphase:n#              Gear reduction ratio
$wdiameter:mm#          Wheel diameter in mm
$deadzone:n#            PWM deadband
```

Encoder report frames:

```text
$MAll:m1,m2,m3,m4#      Cumulative raw tick counts
$MTEP:m1,m2,m3,m4#      10 ms raw tick deltas
$MSPD:m1,m2,m3,m4#      Board-calculated speed
```

For raw odometry/control, prefer `$MAll` or `$MTEP` and do conversion in host
software. The board does not expose a documented position-control command; it
supports direct PWM and closed-loop speed control.

## Current Motor Calibration

M1 was calibrated by rotating the output shaft/wheel exactly 10 revolutions and
reading `$MAll` before/after:

```text
Start ticks: -18781
End ticks:   -33742
Delta:       -14961
```

Use:

```text
M1 ticks per output revolution: 1496.1
```

The sign depends on rotation direction. Use the signed delta for direction and
`1496.1` as the scale factor.

The current board config was chosen to match this scale:

```text
line = 11
phase = 34
line * phase * 4 = 1496 ticks/output revolution
```

Current config command:

```bash
python3 scripts/roach_motor_usb.py configure --motor-type 3 --line 11 --phase 34 --diameter 68 --deadzone 1250
```

`diameter=68` is still a placeholder from Yahboom's TT encoder motor preset. Set
it to the measured wheel diameter if relying on `$MSPD` in physical units.

## Validation Results

After power-cycling the board and applying the config above, closed-loop speed
mode produced valid M1 encoder frames:

```text
$MTEP:20,0,0,0#
$MTEP:22,0,0,0#
$MSPD:299.88,0.00,0.00,0.00#
```

Direction validation:

```text
$pwm:1250,0,0,0#   M1 delta +3476, MSPD +464.89
$pwm:-1250,0,0,0#  M1 delta -3468, MSPD -467.27
$spd:150,0,0,0#    M1 delta +1080, MSPD +142.80
$spd:-150,0,0,0#   M1 delta -1090, MSPD -146.77
```

Speed tracking was reasonable at lower commands:

```text
spd=100 -> MSPD average about 98
spd=150 -> MSPD average about 143
spd=200 -> MSPD average about 210
```

`spd=300` did not consistently track higher than the low 200s in one isolated
sweep. Treat about `200` as a conservative closed-loop speed target until tested
under real robot load and battery conditions.

## Operational Notes

- `stop` sends both `$pwm:0,0,0,0#` and `$spd:0,0,0,0#`. The final speed-zero
  command can leave encoder motors resisting backdrive because the controller is
  trying to maintain zero speed.
- Use `coast` before hand-spinning or calibration. It sends only
  `$pwm:0,0,0,0#`.
- If upload streaming gets noisy or the board reports repeated
  `fail,Command not found!`, power-cycle the motor board, then configure before
  enabling monitor/upload.
- The board streams encoder data correctly over USB serial; switching to header
  UART is not required for encoder support.
- If using raw ticks in host software, motor `line`, `phase`, and `diameter`
  only need to be good enough to keep board speed mode usable. The host should
  use the measured `1496.1 ticks/output revolution` for odometry.
