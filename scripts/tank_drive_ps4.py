#!/usr/bin/env python3
"""Drive a two-track robot with a USB PS4 controller.

Default mapping:
  - Left stick Y drives M1.
  - Right stick Y drives M3.
  - Press Cross/X to coast and exit.
"""

import argparse
import os
import select
import struct
import sys
import time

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


def build_parser():
    parser = argparse.ArgumentParser(description="Tank-drive M1/M3 with a USB PS4 controller.")
    parser.add_argument("--controller", default="/dev/input/js0")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baudrate", type=int, default=DEFAULT_BAUDRATE)
    parser.add_argument("--max-pwm", type=int, default=1200)
    parser.add_argument("--deadzone", type=int, default=3500, help="Joystick axis deadzone")
    parser.add_argument("--rate-hz", type=float, default=25.0)
    parser.add_argument("--invert-left", action="store_true")
    parser.add_argument("--invert-right", action="store_true")
    return parser


def main():
    args = build_parser().parse_args()
    js = Joystick(args.controller)
    board = RoachMotorUsb(port=args.port, baudrate=args.baudrate)
    last_command = None
    period = 1.0 / args.rate_hz

    print("Tank drive ready: left stick -> M1, right stick -> M3, Cross/X exits.")
    try:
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

            command = (left, 0, right, 0)
            if command != last_command:
                board.pwm(command)
                last_command = command

            time.sleep(period)
    except KeyboardInterrupt:
        pass
    finally:
        board.coast()
        board.close()
        js.close()
        print("Coast command sent.")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as exc:
        print(f"Missing device: {exc}", file=sys.stderr)
        sys.exit(1)
