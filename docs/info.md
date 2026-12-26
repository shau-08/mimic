## How it works

Mimic is a small programmable pin processor (16-bit instructions, 64 words, two-level call stack,
bit timer, open-drain support). A host loads a program over SPI on `ui[2:0]`; the program drives
the bidirectional pins. A model unit holds a learned state machine (up to 8 states and 8 one-byte
commands) so the chip can impersonate an SPI device and run test sequences against the real one.
Model learning runs on the host.

## How to test

Set the clock to 50 MHz, reset, load a program from `tools/programs.py` (assembled with
`tools/asm.py`) through the host port, then raise `ui[3]` (RUN). Simulation instructions are in
`TESTING.md`.

## External hardware

A host microcontroller (the demo board's RP2350), a device to talk to, and pull-ups for I2C.

See [architecture](architecture.md) and [instruction set](isa.md).
