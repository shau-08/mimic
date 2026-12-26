# Testing Mimic

In a GitHub Codespace or any Linux machine with Python 3 and Icarus Verilog:

    pip install -r test/requirements.txt
    python3 -m unittest tests/test_mimic.py                    # Python model, 7 tests
    cd test && make clean && make                              # UART, SPI, I2C, WS2812: 11 tests
    python3 -m cocotb_tools.check_results results.xml
    make -f Makefile.learn                                     # learn and clone: 2 tests, about 5 minutes
    python3 -m cocotb_tools.check_results results_learn.xml

`make` can exit successfully even when a test fails, so run the check_results lines.

Not covered: gate-level simulation of the learning tests, timing on silicon, real devices.
