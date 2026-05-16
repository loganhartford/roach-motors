#!/usr/bin/env python3
"""USB serial driver/CLI for the Yahboom 4-channel motor controller."""

import argparse
import sys
import time

import serial


DEFAULT_PORT = "/dev/ttyUSB0"
DEFAULT_BAUDRATE = 115200


class RoachMotorUsb:
    def __init__(self, port=DEFAULT_PORT, baudrate=DEFAULT_BAUDRATE, timeout=0.1):
        self.ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            bytesize=serial.EIGHTBITS,
            timeout=timeout,
        )
        self._buffer = ""

    def close(self):
        self.ser.close()

    def send(self, command):
        if not command.startswith("$") or not command.endswith("#"):
            raise ValueError("commands must start with '$' and end with '#'")
        self.ser.write(command.encode("ascii"))
        self.ser.flush()

    def read_frames(self, duration=0.0):
        deadline = time.monotonic() + duration
        frames = []
        while True:
            waiting = self.ser.in_waiting
            if waiting:
                chunk = self.ser.read(waiting).decode("ascii", errors="ignore")
                self._buffer += chunk
                parts = self._buffer.split("#")
                self._buffer = parts[-1]
                frames.extend(part + "#" for part in parts[:-1] if part)
            if duration <= 0 or time.monotonic() >= deadline:
                return frames
            time.sleep(0.01)

    def wait_for_frame(self, predicate, timeout=3.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for frame in self.read_frames(duration=0.05):
                value = predicate(frame)
                if value is not None:
                    return value
        return None

    def query(self, command, wait=0.2):
        self.read_frames()
        self.send(command)
        time.sleep(wait)
        return self.read_frames()

    def stop(self):
        self.send("$pwm:0,0,0,0#")
        self.send("$spd:0,0,0,0#")

    def coast(self):
        self.send("$pwm:0,0,0,0#")

    def pwm(self, speeds):
        self._check_range(speeds, 3600, "PWM")
        self.send("$pwm:{},{},{},{}#".format(*speeds))

    def speed(self, speeds):
        self._check_range(speeds, 1000, "speed")
        self.send("$spd:{},{},{},{}#".format(*speeds))

    def enable_upload(self, total=False, realtime=False, speed=False):
        self.send("$upload:{},{},{}#".format(int(total), int(realtime), int(speed)))

    def configure(self, motor_type=None, deadzone=None, line=None, phase=None, diameter=None):
        if motor_type is not None:
            self.send(f"$mtype:{motor_type}#")
            time.sleep(0.1)
        if deadzone is not None:
            self.send(f"$deadzone:{deadzone}#")
            time.sleep(0.1)
        if line is not None:
            self.send(f"$mline:{line}#")
            time.sleep(0.1)
        if phase is not None:
            self.send(f"$mphase:{phase}#")
            time.sleep(0.1)
        if diameter is not None:
            self.send(f"$wdiameter:{diameter}#")
            time.sleep(0.1)

    @staticmethod
    def _check_range(values, limit, label):
        for value in values:
            if not -limit <= value <= limit:
                raise ValueError(f"{label} values must be between {-limit} and {limit}")


def parse_motor_values(args):
    if args.all is not None:
        return [args.all] * 4
    return [args.m1, args.m2, args.m3, args.m4]


def add_motor_value_args(parser, limit):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", type=int, help=f"Apply one value to M1-M4, {-limit} to {limit}")
    group.add_argument("--m1", type=int, help=f"M1 value, {-limit} to {limit}")
    parser.add_argument("--m2", type=int, default=0, help=f"M2 value, {-limit} to {limit}")
    parser.add_argument("--m3", type=int, default=0, help=f"M3 value, {-limit} to {limit}")
    parser.add_argument("--m4", type=int, default=0, help=f"M4 value, {-limit} to {limit}")
    parser.set_defaults(m1=0)


def build_parser():
    parser = argparse.ArgumentParser(description="Control the motor board over USB serial UART.")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baudrate", type=int, default=DEFAULT_BAUDRATE)
    subparsers = parser.add_subparsers(dest="command", required=True)

    pwm_parser = subparsers.add_parser("pwm", help="Send direct PWM command")
    add_motor_value_args(pwm_parser, 3600)
    pwm_parser.add_argument("--duration", type=float, default=0.0, help="Seconds to run before stopping")

    speed_parser = subparsers.add_parser("speed", help="Send closed-loop speed command")
    add_motor_value_args(speed_parser, 1000)
    speed_parser.add_argument("--duration", type=float, default=0.0, help="Seconds to run before stopping")

    subparsers.add_parser("stop", help="Stop all motors")
    subparsers.add_parser("read-vol", help="Read battery voltage")
    subparsers.add_parser("read-flash", help="Read stored controller config")

    upload_parser = subparsers.add_parser("upload", help="Enable encoder/speed upload stream")
    upload_parser.add_argument("--off", action="store_true", help="Disable upload stream")
    upload_parser.add_argument("--total", action="store_true", help="Report total encoder counts")
    upload_parser.add_argument("--realtime", action="store_true", help="Report 10 ms encoder deltas")
    upload_parser.add_argument("--speed", action="store_true", help="Report calculated wheel speed")

    monitor_parser = subparsers.add_parser("monitor", help="Print upload frames from the controller")
    monitor_parser.add_argument("--seconds", type=float, default=10.0)
    monitor_parser.add_argument("--total", action="store_true", help="Enable total encoder count upload first")
    monitor_parser.add_argument("--realtime", action="store_true", help="Enable 10 ms encoder delta upload first")
    monitor_parser.add_argument("--speed", action="store_true", help="Enable wheel speed upload first")

    config_parser = subparsers.add_parser("configure", help="Write saved motor parameters")
    config_parser.add_argument("--motor-type", type=int, choices=(1, 2, 3, 4, 5))
    config_parser.add_argument("--deadzone", type=int)
    config_parser.add_argument("--line", type=int, help="Encoder magnetic ring line count")
    config_parser.add_argument("--phase", type=int, help="Motor reduction ratio")
    config_parser.add_argument("--diameter", type=float, help="Wheel diameter in mm")

    verify_parser = subparsers.add_parser("verify-encoder", help="Run M1 and print encoder frames")
    verify_parser.add_argument("--mode", choices=("pwm", "speed"), default="pwm")
    verify_parser.add_argument("--value", type=int, default=1000, help="M1 PWM/speed value")
    verify_parser.add_argument("--duration", type=float, default=2.0)

    calibrate_parser = subparsers.add_parser("calibrate-ticks", help="Measure ticks per output revolution")
    calibrate_parser.add_argument("--motor", type=int, choices=(1, 2, 3, 4), default=1)
    calibrate_parser.add_argument("--revs", type=float, default=10.0)

    subparsers.add_parser("coast", help="Send PWM zero only, avoiding speed-hold")

    return parser


def print_frames(frames):
    for frame in frames:
        print(frame.strip())


def verify_encoder(board, mode, value, duration):
    board.enable_upload(total=True, realtime=True, speed=True)
    time.sleep(0.1)
    board.read_frames()
    if mode == "pwm":
        board.pwm([value, 0, 0, 0])
    else:
        board.speed([value, 0, 0, 0])
    try:
        return board.read_frames(duration=duration)
    finally:
        board.stop()
        board.enable_upload()


def parse_mall_frame(frame):
    frame = frame.strip()
    start = frame.find("$MAll:")
    if start == -1:
        return None
    frame = frame[start:]
    end = frame.find("#")
    if end == -1:
        return None
    frame = frame[:end + 1]
    values = frame[len("$MAll:"):-1].split(",")
    if len(values) != 4:
        return None
    return [int(value) for value in values]


def read_total_ticks(board, motor_index, sample_time=0.5):
    board.read_frames()
    board.enable_upload(total=True)
    time.sleep(0.1)
    end_time = time.monotonic() + 5.0
    latest_ticks = None
    while time.monotonic() < end_time and latest_ticks is None:
        sample_end = time.monotonic() + sample_time
        while time.monotonic() < sample_end:
            for frame in board.read_frames(duration=0.05):
                values = parse_mall_frame(frame)
                if values is not None:
                    latest_ticks = values[motor_index]
    if latest_ticks is None:
        raise RuntimeError("timed out waiting for $MAll encoder frame")
    return latest_ticks


def calibrate_ticks(board, motor, revs):
    motor_index = motor - 1
    board.coast()
    board.enable_upload(total=True)
    print(f"Rotate motor M{motor} exactly {revs:g} output revolutions.")
    input("Press Enter when the mark is at the starting position...")
    start = read_total_ticks(board, motor_index)
    print(f"Start ticks: {start}")
    input("Press Enter after rotating the requested revolutions...")
    board.read_frames(duration=0.2)
    end = read_total_ticks(board, motor_index)
    delta = end - start
    ticks_per_rev = abs(delta) / revs
    board.enable_upload()
    print(f"End ticks: {end}")
    print(f"Delta ticks: {delta}")
    print(f"Ticks per output revolution: {ticks_per_rev:.3f}")


def try_coast(board, port):
    try:
        board.coast()
    except (OSError, serial.SerialException) as exc:
        print(f"Could not send coast command on {port}: {exc}", file=sys.stderr)


def main():
    args = build_parser().parse_args()
    board = RoachMotorUsb(port=args.port, baudrate=args.baudrate)
    try:
        if args.command == "pwm":
            board.pwm(parse_motor_values(args))
            if args.duration > 0:
                try:
                    time.sleep(args.duration)
                finally:
                    try_coast(board, args.port)
        elif args.command == "speed":
            board.speed(parse_motor_values(args))
            if args.duration > 0:
                try:
                    time.sleep(args.duration)
                finally:
                    try_coast(board, args.port)
        elif args.command == "stop":
            board.stop()
        elif args.command == "coast":
            board.coast()
        elif args.command == "read-vol":
            print_frames(board.query("$read_vol#"))
        elif args.command == "read-flash":
            print_frames(board.query("$read_flash#"))
        elif args.command == "upload":
            if args.off:
                board.enable_upload()
            else:
                total = args.total or not (args.realtime or args.speed)
                board.enable_upload(total=total, realtime=args.realtime, speed=args.speed)
            print_frames(board.read_frames(duration=0.5))
        elif args.command == "monitor":
            enabled_upload = args.total or args.realtime or args.speed
            if enabled_upload:
                board.enable_upload(total=args.total, realtime=args.realtime, speed=args.speed)
            try:
                print_frames(board.read_frames(duration=args.seconds))
            finally:
                if enabled_upload:
                    board.enable_upload()
        elif args.command == "configure":
            board.configure(
                motor_type=args.motor_type,
                deadzone=args.deadzone,
                line=args.line,
                phase=args.phase,
                diameter=args.diameter,
            )
            print_frames(board.read_frames(duration=0.5))
        elif args.command == "verify-encoder":
            print_frames(verify_encoder(board, args.mode, args.value, args.duration))
        elif args.command == "calibrate-ticks":
            calibrate_ticks(board, args.motor, args.revs)
    finally:
        board.close()


if __name__ == "__main__":
    main()
