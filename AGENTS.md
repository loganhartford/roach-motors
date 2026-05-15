# Repository Guidelines

## Project Structure & Module Organization

This repository collects Roach motor-control documentation and vendor platform examples. Protocol and hardware notes live in `docs/`, including UART and IIC Markdown files plus source PDFs. Platform code lives under `vendor_src/`, grouped by target:

- `vendor_src/Arduino/{IIC,USART}` for Arduino sketches and C++ helpers.
- `vendor_src/ESP32/{IIC,UART}` for ESP-IDF projects with `main/` and component modules.
- `vendor_src/STM32/CarMove_{IIC,USART}` for Keil-style STM32 projects.
- `vendor_src/MSPM0/{CCS,Keil}` for TI MSPM0 examples.
- `vendor_src/{PICO2,RPi5,Jetson NANO,RDK X5}` for Python examples.

Keep platform-specific changes inside the matching target directory. Update `docs/` when command formats, addresses, wiring, or protocol behavior change.

## Build, Test, and Development Commands

There is no repository-wide build command. Use the toolchain for the target you changed:

- `python3 vendor_src/RPi5/IIC/IIC.py` runs a Python IIC example on compatible hardware.
- `idf.py build` from `vendor_src/ESP32/IIC` or `vendor_src/ESP32/UART` builds ESP-IDF examples.
- Open `.ino` files under `vendor_src/Arduino/` in Arduino IDE or Arduino CLI.
- Open STM32 and MSPM0 projects in their matching Keil, CCS, or vendor IDE project directories.

Before committing, parse-check edited Python with `python3 -m py_compile <file>` and build firmware in the appropriate IDE or CLI when available.

## Coding Style & Naming Conventions

Preserve the style of the platform directory you edit. C and C++ examples use compact embedded style, existing `bsp_` and `app_` prefixes, and header/source pairs such as `bsp_motor_iic.c` and `bsp_motor_iic.h`. Python examples use simple script layout and uppercase protocol directories (`IIC`, `USART`). Use spaces consistently with nearby code, avoid broad reformatting, and do not hand-edit generated IDE files unless required.

## Testing Guidelines

No automated test suite is currently present. Validate changes on target hardware or an emulator where possible. Document the board, interface, baud rate or IIC address, and observed motor behavior in the pull request. For protocol updates, compare examples against `docs/UART-communication-protocol.md` and `docs/IIC-communication-protocol.md`.

## Commit & Pull Request Guidelines

History currently contains only `Initial commit`, so use concise imperative commit messages such as `Fix ESP32 UART speed command` or `Document IIC address setup`. Pull requests should include a summary, affected platform paths, test/build evidence, linked issues, and screenshots or serial logs when useful.

## Security & Configuration Tips

Do not commit machine-local IDE state, build outputs, binaries, secrets, or device-specific credentials. Keep generated artifacts ignored unless they are required source examples already tracked by the vendor project.
