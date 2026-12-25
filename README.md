# Mimic: learn, clone and check a device

A programmable protocol emulator ASIC. See [TESTING.md](TESTING.md) and [docs/info.md](docs/info.md). The first section below is the Python model.

    python3 -m unittest tests/test_mimic.py     # 7 tests
    python3 experiments.py                      # about 5 minutes

## Results
- Demo flash-like part: 5 states, 6738 queries, 0 of 2000 random 40-command sessions differ (replies and busy time).
- A variant part is told apart by: UNLOCK1, STATUS, UNLOCK2 (reply 0x00 vs 0xFF).
- Random devices with up to 4/8/16/32 states, 6 commands: 20/20 exact on 200 random sessions each.
- Combination lock: secrets of length 2-4 found, length 6 MISSED (deeper than the tester's bound).

## Not shown yet
- All devices are simulated, written by us, deterministic, with a free and perfect reset.
- Wire times exclude reset time and host latency. A 10 ms real reset adds about 67 s to 6738 queries.
- The command alphabet and SPI framing are given, not discovered.
- Busy time is matched to the exact clock; real parts jitter and need tolerance bands.

# Core RTL (first version)
`src/` is a one-engine pin processor: 16-bit instructions, 64 words, two-level call stack, bit timer,
open-drain support, host port over SPI. Protocols are programs in `tools/programs.py`.

    cd test && make        # needs iverilog, cocotb, cocotbext-uart, cocotbext-spi, cocotbext-i2c

Simulated at 50 MHz against third-party protocol models: UART TX (9600, 115200, 1M), UART RX (115200, +/-2%),
SPI controller modes 0-3, SPI target mode 0 (4 MHz), I2C controller write and random read (100/400 kHz),
NACK report, clock stretching.

Not done: place and route, timing closure, precheck, gate-level simulation, SRAM, I2C target, a second engine.

# Model unit: playback and on-chip tester (`src/model.v`)

    cd test && make -f Makefile.learn      # about 4 minutes

RTL simulation, two chips, simulated device:
- Learned a 5-state device through the chip's pins: 186 host queries plus 90 on-chip test runs.
- The chip found the variant part's difference: 0xAA, 0x05, 0x55.
- Chip B served the clone; chip A's tests (up to 2 free commands between prefix and suffix) found 0 mismatches, timing within +/-3 cycles.
- 216 three-command words: 10454 us host-driven, 3296 us on chip (3.2x); 6480 vs 13 host bytes.

Limits: 8 states, 8 one-byte commands, SPI only so far, device response times of 19 and 189 cycles,
clone cannot answer as fast as a very quick device, conformance assumes at most 1 extra state here.
The host model has no software latency, so the real speed gain is unmeasured.
