# roach-motors

Roach motor-control notes and vendor examples for the Yahboom 4-channel encoder
motor driver module.

## Codex Chat Handoff

There are two separate Codex chat threads for this robot:

- Drive platform setup: the earlier chat that starts with "read Agents.md and
  see if you can see the motoro controller". Use that chat for the Yahboom
  motor controller, Roach drive base, PS4 tank drive, encoder calibration, and
  `/dev/ttyUSB0` motor-board work.
- Remote SO-101 arm setup: the later chat that starts with "We are setting up
  this Raspberry Pi only as a remote SO-101 follower-arm controller". Use that
  chat for the LeRobot SO-101 follower server on this Pi, the leader client on
  another machine, calibration files, and TCP control on `robot1.local:5555`.

Keep these workflows separate. The drive platform uses the Roach/Yahboom motor
controller. The arm workflow uses LeRobot and the SO-101 follower connected to
the Pi.

## Remote SO-101 Arm Control Over LAN

This Raspberry Pi can also run as a remote SO-101 follower-arm controller. In
this mode the Pi does not run cameras, datasets, training, or policies. A
separate leader machine reads a leader SO-101 arm and streams target joint
positions to the Pi over TCP.

```text
Leader machine
  - leader SO-101 arm connected by USB
  - runs pi_leader_client.py
  - reads leader joint positions
  - streams actions over TCP to robot1.local:5555

Raspberry Pi follower machine
  - hostname: robot1.local
  - user: robot
  - follower SO-101 arm connected by USB
  - runs /home/robot/robot/pi_follower_server.py
  - receives actions and moves the follower
```

Only run one leader client and one follower server at a time. Multiple clients
or servers can fight over the same serial device.

### Files On This Pi

The known-good runtime files live outside this repo in `/home/robot/robot/`:

```text
/home/robot/robot/pi_follower_server.py
/home/robot/robot/pi_leader_client.py
/home/robot/robot/pi_follower_server.log
/home/robot/robot/calibrations/robots/so_follower/so_101_1.json
```

The follower server uses:

```text
calibration id:        so_101_1
calibration directory: /home/robot/robot/calibrations/robots/so_follower
TCP listen address:    0.0.0.0:5555
follower USB port:     usually /dev/ttyACM0
cameras:               none
max_relative_target:   None
```

`max_relative_target=None` means the server does not clamp relative target
changes. Keep the leader arm motions smooth and controlled.

### Pi Follower Setup

These steps are for `robot1.local`, logged in as user `robot`.

1. Check Miniconda:

   ```bash
   test -x ~/miniconda3/bin/conda && ~/miniconda3/bin/conda --version
   ```

   If Miniconda is missing on this aarch64 Pi:

   ```bash
   mkdir -p ~/Downloads
   curl -L -o ~/Downloads/Miniconda3-latest-Linux-aarch64.sh https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-aarch64.sh
   bash ~/Downloads/Miniconda3-latest-Linux-aarch64.sh -b -p ~/miniconda3
   ```

2. Create or use the LeRobot environment:

   ```bash
   ~/miniconda3/bin/conda create -y -n lerobot python=3.10
   ~/miniconda3/bin/conda run -n lerobot python -m pip install "lerobot[feetech]"
   ```

3. Make sure `robot` has serial access:

   ```bash
   id -nG robot
   ```

   The output must include `dialout`. If it does not:

   ```bash
   sudo usermod -aG dialout robot
   ```

   Then log out and back in, or reboot, before using the arm.

4. Connect and power the follower arm. Check the serial ports:

   ```bash
   ls -l /dev/ttyACM* /dev/ttyUSB* /dev/serial/by-id/* 2>/dev/null
   ```

   The follower currently appears as `/dev/ttyACM0` on this Pi. If unsure, run
   LeRobot's interactive port finder:

   ```bash
   ~/miniconda3/bin/conda run -n lerobot --no-capture-output lerobot-find-port
   ```

5. Confirm the follower calibration exists:

   ```bash
   test -f /home/robot/robot/calibrations/robots/so_follower/so_101_1.json
   ```

   If it is missing, create the directory:

   ```bash
   mkdir -p /home/robot/robot/calibrations/robots/so_follower
   ```

   Then copy the calibration file from the machine that has it. From a Mac or
   Linux machine, for example:

   ```bash
   scp /path/to/so_101_1.json robot@robot1.local:/home/robot/robot/calibrations/robots/so_follower/so_101_1.json
   ```

6. Start the follower server:

   ```bash
   source /home/robot/miniconda3/etc/profile.d/conda.sh
   conda activate lerobot
   python -u /home/robot/robot/pi_follower_server.py --port /dev/ttyACM0
   ```

   To start it detached in the background:

   ```bash
   cd /home/robot/robot
   : > /home/robot/robot/pi_follower_server.log
   setsid -f bash -lc 'source /home/robot/miniconda3/etc/profile.d/conda.sh && conda activate lerobot && exec python -u /home/robot/robot/pi_follower_server.py --port /dev/ttyACM0 >> /home/robot/robot/pi_follower_server.log 2>&1'
   ```

7. Verify the server:

   ```bash
   pgrep -af /home/robot/robot/pi_follower_server.py
   ss -ltnp | grep ':5555'
   fuser -v /dev/ttyACM0
   sed -n '1,120p' /home/robot/robot/pi_follower_server.log
   ```

   A healthy log includes:

   ```text
   Connected follower so_101_1 with max_relative_target=None
   Listening on 0.0.0.0:5555
   ```

8. Ping the server without moving the arm:

   ```bash
   python3 -c "import socket; s=socket.create_connection(('127.0.0.1',5555),timeout=5); s.sendall(b'{\"type\":\"ping\"}\n'); print(s.recv(4096).decode().strip()); s.close()"
   ```

   Expected response:

   ```json
   {"ok":true,"type":"pong"}
   ```

### Leader Machine Setup

These steps are for the separate Linux machine that has the leader SO-101 arm
connected by USB. The Pi follower server must already be running and reachable
at `robot1.local:5555`.

1. Install Miniconda if needed.

   For x86_64 Linux:

   ```bash
   mkdir -p ~/miniconda3
   wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -O /tmp/miniconda.sh
   bash /tmp/miniconda.sh -b -u -p ~/miniconda3
   ~/miniconda3/bin/conda init bash
   ```

   Restart the terminal after `conda init`.

2. Create the LeRobot environment:

   ```bash
   ~/miniconda3/bin/conda create -y -n lerobot python=3.10
   ~/miniconda3/bin/conda run -n lerobot pip install "lerobot[feetech]"
   ```

3. Enable serial access:

   ```bash
   sudo usermod -aG dialout "$USER"
   ```

   Log out and back in, or reboot. Then verify:

   ```bash
   id -nG
   ```

   The output should include `dialout`.

4. Connect the leader arm and find its USB port:

   ```bash
   ls -l /dev/ttyACM* /dev/serial/by-id/* 2>&1
   ```

   Usually the leader appears as `/dev/ttyACM0`. If multiple serial devices are
   present, use LeRobot's interactive port finder:

   ```bash
   ~/miniconda3/bin/conda run -n lerobot --no-capture-output lerobot-find-port
   ```

5. Copy the leader calibration file.

   Expected path:

   ```text
   ~/robot/calibrations/teleoperators/so_leader/so_101_teleop_1.json
   ```

   Create the directory if needed:

   ```bash
   mkdir -p ~/robot/calibrations/teleoperators/so_leader
   ```

   Copy `so_101_teleop_1.json` into that directory.

6. Install the leader client script:

   ```bash
   mkdir -p ~/robot
   ```

   Copy `pi_leader_client.py` from this Pi or from another known-good machine
   into:

   ```text
   ~/robot/pi_leader_client.py
   ```

   Verify syntax:

   ```bash
   ~/miniconda3/envs/lerobot/bin/python3 -m py_compile ~/robot/pi_leader_client.py
   ```

7. Verify the Pi is reachable:

   ```bash
   getent hosts robot1.local
   ping -c 3 robot1.local
   ```

   Check the follower server port without moving the arm:

   ```bash
   ~/miniconda3/envs/lerobot/bin/python3 - <<'PY'
   import json
   import socket

   host = "robot1.local"
   port = 5555

   s = socket.create_connection((host, port), timeout=3)
   f = s.makefile("rw", encoding="utf-8", newline="\n")
   f.write(json.dumps({"type": "ping"}) + "\n")
   f.flush()
   print(f.readline().strip())
   s.close()
   PY
   ```

   Expected response:

   ```json
   {"ok":true,"type":"pong"}
   ```

8. Dry-run the leader. This reads the leader arm but does not send commands to
   the Pi:

   ```bash
   ~/miniconda3/bin/conda run -n lerobot --no-capture-output python3 -u ~/robot/pi_leader_client.py \
     --leader-port=/dev/ttyACM0 \
     --dry-run \
     --fps=2
   ```

   Expected output should show leader joint positions. Stop with `Ctrl-C`.

9. Run leader-to-Pi control:

   Start with a conservative update rate:

   ```bash
   ~/miniconda3/bin/conda run -n lerobot --no-capture-output python3 -u ~/robot/pi_leader_client.py \
     --leader-port=/dev/ttyACM0 \
     --host=robot1.local \
     --tcp-port=5555 \
     --fps=10
   ```

   If stable, try 20 Hz:

   ```bash
   ~/miniconda3/bin/conda run -n lerobot --no-capture-output python3 -u ~/robot/pi_leader_client.py \
     --leader-port=/dev/ttyACM0 \
     --host=robot1.local \
     --tcp-port=5555 \
     --fps=20
   ```

   Stop with `Ctrl-C`.

### Remote Arm Troubleshooting

- `/dev/ttyACM0` does not exist on the leader machine: replug the leader arm and
  check `ls -l /dev/ttyACM* /dev/serial/by-id/* 2>&1`.
- Permission denied on a serial port: make sure the user is in `dialout` with
  `id -nG`. If the user was just added, log out and back in, or reboot.
- `robot1.local` does not resolve: confirm the Pi is on the same LAN and try its
  IP address instead of `robot1.local`.
- Port `5555` refuses connection: the Pi follower server is not running.
  Restart it on the Pi.
- Connection resets while streaming: restart the Pi follower server and try a
  lower rate such as `--fps=10`.
- Serial errors on the Pi such as `device disconnected or multiple access on
  port`: make sure only one follower server is running with
  `pgrep -af /home/robot/robot/pi_follower_server.py`, then stop duplicates and
  restart the server.
- Do not run camera, dataset, training, or policy commands for this workflow.
  This setup is only remote follower-arm control.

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
