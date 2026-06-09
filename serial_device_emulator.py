#!/usr/bin/env python3
"""Simple serial device emulator backed by a Linux pseudo-terminal."""

from __future__ import annotations

import argparse
import errno
import os
import pty
import select
import signal
import sys
import termios
from dataclasses import dataclass
from pathlib import Path


PROMPT = "device# "
BASE_DIR = Path(__file__).resolve().parent
LIPSUM_FILE = BASE_DIR / "lipsum.txt"


@dataclass(frozen=True)
class Command:
    name: str
    description: str
    response: str


COMMANDS = {
    "help": Command("help", "Show this help", ""),
    "foo": Command("foo", "Reply with foo OK", "foo OK"),
    "bar": Command("bar", "Reply with bar OK", "bar OK"),
    "lipsum": Command("lipsum", "Print lorem ipsum text", ""),
}


BAUD_RATES = {
    9600: termios.B9600,
    19200: termios.B19200,
    38400: termios.B38400,
    57600: termios.B57600,
    115200: termios.B115200,
}


def build_help() -> str:
    rows = ["Available commands:"]
    for command in COMMANDS.values():
        rows.append(f"  {command.name:<7} {command.description}")
    return "\r\n".join(rows)


def read_lipsum() -> str:
    try:
        content = LIPSUM_FILE.read_text(encoding="utf-8")
    except OSError as exc:
        return f"Unable to read {LIPSUM_FILE.name}: {exc}"
    return content.rstrip().replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")


def handle_command(line: str) -> str:
    command_name = line.strip()

    if not command_name:
        return ""
    if command_name == "help":
        return build_help()
    if command_name == "lipsum":
        return read_lipsum()

    command = COMMANDS.get(command_name)
    if command is None:
        return f"Unknown command: {command_name}"
    return command.response


def configure_serial(fd: int, baud: int) -> None:
    baud_constant = BAUD_RATES.get(baud)
    if baud_constant is None:
        supported = ", ".join(str(rate) for rate in sorted(BAUD_RATES))
        raise ValueError(f"unsupported baud rate {baud}; supported: {supported}")

    attrs = termios.tcgetattr(fd)
    attrs[0] = attrs[0] & ~(
        termios.IGNBRK
        | termios.BRKINT
        | termios.PARMRK
        | termios.ISTRIP
        | termios.INLCR
        | termios.IGNCR
        | termios.ICRNL
        | termios.IXON
        | termios.IXOFF
        | termios.IXANY
    )
    attrs[1] = attrs[1] & ~termios.OPOST
    attrs[2] = attrs[2] & ~termios.PARENB
    attrs[2] = attrs[2] & ~termios.CSTOPB
    attrs[2] = attrs[2] & ~termios.CSIZE
    attrs[2] = attrs[2] | termios.CS8 | termios.CREAD | termios.CLOCAL
    attrs[3] = attrs[3] & ~(termios.ICANON | termios.ECHO | termios.ECHOE | termios.ISIG)
    attrs[4] = baud_constant
    attrs[5] = baud_constant
    attrs[6][termios.VMIN] = 0
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)


def write_text(fd: int, text: str) -> None:
    os.write(fd, text.encode("utf-8"))


def run_server(baud: int, echo: bool) -> None:
    master_fd, slave_fd = pty.openpty()
    slave_name = os.ttyname(slave_fd)
    configure_serial(slave_fd, baud)

    print(f"Serial device emulator listening on: {slave_name}")
    print(f"Connect with: minicom -D {slave_name} -b {baud}")
    print(f"Device echo: {'on' if echo else 'off'}")
    print("Press Ctrl+C here to stop the emulator.")
    sys.stdout.flush()

    buffer = bytearray()
    prompt_written = False

    try:
        while True:
            readable, _, _ = select.select([master_fd], [], [], 0.2)
            if not readable:
                if not prompt_written:
                    write_text(master_fd, PROMPT)
                    prompt_written = True
                continue

            try:
                chunk = os.read(master_fd, 1024)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    prompt_written = False
                    buffer.clear()
                    continue
                raise

            if not chunk:
                prompt_written = False
                buffer.clear()
                continue

            if not prompt_written:
                write_text(master_fd, PROMPT)
                prompt_written = True

            for byte in chunk:
                if byte in (ord("\r"), ord("\n")):
                    line = buffer.decode("utf-8", errors="replace")
                    buffer.clear()
                    if echo:
                        write_text(master_fd, "\r\n")
                    response = handle_command(line)
                    if response:
                        write_text(master_fd, f"{response}\r\n")
                    write_text(master_fd, PROMPT)
                elif byte in (0x08, 0x7F):
                    if buffer:
                        buffer.pop()
                        if echo:
                            write_text(master_fd, "\b \b")
                else:
                    buffer.append(byte)
                    if echo:
                        os.write(master_fd, bytes([byte]))
    finally:
        os.close(master_fd)
        os.close(slave_fd)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Emulate a small serial device using a Linux pseudo-terminal."
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=9600,
        help="baud rate to configure on the pseudo-terminal, default: 9600",
    )
    parser.add_argument(
        "--no-echo",
        action="store_true",
        help="disable device-side echo of typed characters",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        run_server(args.baud, echo=not args.no_echo)
    except KeyboardInterrupt:
        print("\nStopped.")
        return signal.SIGINT
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
