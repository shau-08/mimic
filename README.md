# Mimic: a programmable protocol emulator that learns devices

An ASIC for Tiny Tapeout (IHP) that runs protocols as small loaded programs. With learning
software on the host, it can also learn a simple SPI or I2C device, check the learned model itself and
answer in its place. So far this is shown in simulation only; see the
[conditions](docs/architecture.md#learn-check-impersonate).

- [Architecture, results and limits](docs/architecture.md)
- [Instruction set and host port](docs/isa.md)
- [How to run the tests](TESTING.md)
- [The Python model](docs/python-model.md)

## Try a new protocol without changing the chip

`examples/ws2812.mim` drives WS2812 LEDs. Edit it, then assemble and test it:

    pip install -r test/requirements.txt
    python3 -m tools.asm examples/ws2812.mim      # program words and the host load frame
    cd test && make COCOTB_TEST_MODULES=test_example

The test loads the file through the chip's host pins and measures the pulses. If you change the
timing on purpose, update the limits in `test/test_example.py`.

## Demonstrated in simulation

| Protocol | Program |
|---|---|
| UART transmit and receive | `tools/programs.py` |
| SPI controller (modes 0 to 3), target (mode 0) | `tools/programs.py` |
| I2C controller, including clock stretching | `tools/programs.py` |
| Learn and clone over I2C (experimental) | `tools/programs.py`, `test/test_i2c.py` |
| WS2812 LED output | `examples/ws2812.mim` |
| Learn and clone over ordinary SPI (simplified flash model) | `tools/programs.py`, `test/test_flash.py` |
