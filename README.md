# Serial Device Emulator

Small Linux serial-device emulator backed by a pseudo-terminal.

It creates a fake serial endpoint like `/dev/pts/7` and answers with a `device# ` prompt.

## Usage

Start the emulator:

```bash
python3 serial_device_emulator.py
```

The program prints the pseudo-terminal path:

```text
Serial device emulator listening on: /dev/pts/7
Connect with: minicom -D /dev/pts/7 -b 9600
Device echo: on
```

![Start the emulator](img/emu.png)

Connect from a serial terminal, for example `minicom`:

```bash
minicom -D /dev/pts/7 -b 9600
```

Replace `/dev/pts/7` with the path printed by the emulator.

![Client](img/minicom.png)

If your terminal emulator has the local echo enabled, disable it (in minicom with `Ctrl-A E`); otherwise typed characters may appear twice.

## Commands

```text
help    Show this help
foo     Reply with foo OK
bar     Reply with bar OK
lipsum Print lorem ipsum text
```

Example session:

```text
device# help
Available commands:
  help    Show this help
  foo     Reply with foo OK
  bar     Reply with bar OK
  lipsum Print lorem ipsum text
device# foo
foo OK
device# bar
bar OK
device# unknown
Unknown command: unknown
device# 
```

Stop the emulator with `Ctrl+C` in the terminal where it is running.

## Baud Rate

Default baud rate is `9600`. To use another supported baud rate:

```bash
python3 serial_device_emulator.py --baud 115200
```

## Echo

Device-side echo is enabled by default. This matches common serial consoles like Cisco Catalyst switches: the terminal sends characters and the device sends them back for display.

To disable device-side echo:

```bash
python3 serial_device_emulator.py --no-echo
```
