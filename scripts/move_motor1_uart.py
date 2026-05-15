#!/usr/bin/env python3
"""Move motor outputs briefly over the UART protocol, then stop."""

import argparse
import time

import serial


def send_command(port, baudrate, command):
    with serial.Serial(port=port, baudrate=baudrate, timeout=1) as ser:
        ser.write(command.encode("ascii"))
        ser.flush()
        time.sleep(0.02)


def main():
    parser = argparse.ArgumentParser(description="Move motor outputs briefly, then stop.")
    parser.add_argument("--port", default="/dev/ttyUSB0", help="Serial port for the motor board")
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--speed", type=int, default=200, help="Motor speed, -1000 to 1000")
    parser.add_argument("--duration", type=float, default=1.0, help="Seconds to run before stopping")
    parser.add_argument(
        "--all-motors",
        action="store_true",
        help="Apply the same speed to M1-M4 instead of only M1",
    )
    parser.add_argument(
        "--mode",
        choices=("speed", "pwm"),
        default="speed",
        help="Use speed for encoder motors, pwm for non-encoder motors",
    )
    args = parser.parse_args()

    limit = 3600 if args.mode == "pwm" else 1000
    if not -limit <= args.speed <= limit:
        parser.error(f"--speed must be between {-limit} and {limit} for {args.mode} mode")

    prefix = "pwm" if args.mode == "pwm" else "spd"
    speeds = [args.speed] * 4 if args.all_motors else [args.speed, 0, 0, 0]
    move = f"${prefix}:{','.join(str(speed) for speed in speeds)}#"
    stop = f"${prefix}:0,0,0,0#"

    with serial.Serial(port=args.port, baudrate=args.baudrate, timeout=1) as ser:
        ser.write(move.encode("ascii"))
        ser.flush()
        time.sleep(args.duration)
        ser.write(stop.encode("ascii"))
        ser.flush()


if __name__ == "__main__":
    main()
