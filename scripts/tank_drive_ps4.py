#!/usr/bin/env python3
"""Drive a two-track robot with a USB PS4 controller.

Default mapping:
  - Left stick Y drives M4.
  - Right stick Y drives M2.
  - Press Cross/X to coast and exit.
"""

import argparse
import os
import select
import struct
import sys
import time

import serial

from roach_motor_usb import DEFAULT_BAUDRATE, DEFAULT_PORT, RoachMotorUsb


JS_EVENT_BUTTON = 0x01
JS_EVENT_AXIS = 0x02
JS_EVENT_INIT = 0x80

AXIS_LEFT_Y = 1
AXIS_RIGHT_Y = 4

BUTTON_CROSS = 0


def clamp(value, low, high):
    return max(low, min(high, value))


class Joystick:
    def __init__(self, path):
        self.path = path
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.axes = {}
        self.buttons = {}

    def close(self):
        os.close(self.fd)

    def read_events(self):
        events = []
        while True:
            readable, _, _ = select.select([self.fd], [], [], 0)
            if not readable:
                return events
            try:
                data = os.read(self.fd, 8)
            except BlockingIOError:
                return events
            if len(data) != 8:
                return events
            _time_ms, value, event_type, number = struct.unpack("IhBB", data)
            event_type &= ~JS_EVENT_INIT
            if event_type == JS_EVENT_AXIS:
                self.axes[number] = value
            elif event_type == JS_EVENT_BUTTON:
                self.buttons[number] = value
            events.append((event_type, number, value))

    def axis(self, number):
        return self.axes.get(number, 0)

    def button(self, number):
        return self.buttons.get(number, 0) != 0


def axis_to_pwm(raw, max_pwm, deadzone):
    if abs(raw) < deadzone:
        return 0
    normalized = -raw / 32767.0
    return int(clamp(normalized * max_pwm, -max_pwm, max_pwm))


def read_battery_voltage(board):
    for frame in board.query("$read_vol#", wait=0.05):
        frame = frame.strip()
        start = frame.find("$Battery:")
        if start == -1:
            continue
        frame = frame[start:]
        end = frame.find("#")
        if end == -1:
            continue
        return frame[len("$Battery:"):end]
    return None


def build_parser():
    parser = argparse.ArgumentParser(description="Tank-drive M2/M4 with a PS4 controller.")
    parser.add_argument("--controller", default="/dev/input/js0")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baudrate", type=int, default=DEFAULT_BAUDRATE)
    parser.add_argument("--max-pwm", type=int, default=3600)
    parser.add_argument("--deadzone", type=int, default=3500, help="Joystick axis deadzone")
    parser.add_argument("--rate-hz", type=float, default=25.0)
    parser.add_argument("--voltage-interval", type=float, default=5.0, help="Seconds between battery voltage prints; use 0 to disable")
    parser.add_argument("--invert-left", action="store_true")
    parser.add_argument("--invert-right", action="store_true")
    return parser


def main():
    args = build_parser().parse_args()
    js = None
    board = None
    last_command = None
    period = 1.0 / args.rate_hz
    next_voltage_time = time.monotonic()

    try:
        js = Joystick(args.controller)
        board = RoachMotorUsb(port=args.port, baudrate=args.baudrate)
        print("Tank drive ready: left stick -> M4, right stick -> M2, Cross/X exits.")

        while True:
            js.read_events()
            if js.button(BUTTON_CROSS):
                break

            left = axis_to_pwm(js.axis(AXIS_LEFT_Y), args.max_pwm, args.deadzone)
            right = axis_to_pwm(js.axis(AXIS_RIGHT_Y), args.max_pwm, args.deadzone)

            if args.invert_left:
                left = -left
            if args.invert_right:
                right = -right

            command = (0, right, 0, left)
            if command != last_command:
                try:
                    board.pwm(command)
                except (OSError, serial.SerialException) as exc:
                    print(f"Motor serial write failed on {args.port}: {exc}", file=sys.stderr)
                    print("The motor controller USB serial link likely reset or disconnected.", file=sys.stderr)
                    break
                last_command = command

            if args.voltage_interval > 0 and time.monotonic() >= next_voltage_time:
                try:
                    voltage = read_battery_voltage(board)
                except (OSError, serial.SerialException) as exc:
                    print(f"Motor serial read failed on {args.port}: {exc}", file=sys.stderr)
                    print("The motor controller USB serial link likely reset or disconnected.", file=sys.stderr)
                    break
                if voltage is not None:
                    print(f"Battery: {voltage}")
                next_voltage_time = time.monotonic() + args.voltage_interval

            time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        if board is not None:
            try:
                board.coast()
                print("Coast command sent.")
            except (OSError, serial.SerialException) as exc:
                print(f"Could not send coast command on {args.port}: {exc}", file=sys.stderr)
            finally:
                board.close()
        if js is not None:
            js.close()


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as exc:
        print(f"Missing device: {exc}", file=sys.stderr)
        sys.exit(1)
