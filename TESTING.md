# Testing Mimic

In a GitHub Codespace or any Linux machine with Python 3 and Icarus Verilog:

    pip install -r test/requirements.txt
    python3 -m unittest tests/test_mimic.py                    # Python model, 7 tests
    cd test && make clean && make                              # UART, SPI, I2C, WS2812: 11 tests
    python3 -m cocotb_tools.check_results results.xml
    make -f Makefile.learn                                     # learn and clone: 2 tests, about 5 minutes
    python3 -m cocotb_tools.check_results results_learn.xml

`make` can exit successfully even when a test fails, so run the check_results lines.

Not covered: the full learning test at gate level, timing on silicon, real devices.

Learn and clone, short version (also run on the gate netlist):

    cd test && make -f Makefile.learn COCOTB_TEST_MODULES=test_learn_small
    sh learn_gates.sh      # gate netlist; see the top of the script for what it needs

Ordinary SPI flash (full run is slow in Icarus; needs `pip install verilator`, 5.036 or later):

    cd test
    export PATH="$(python3 -c 'import os,verilator;print(os.path.dirname(verilator.__file__))')/bin:$PATH"
    make -f Makefile.learn SIM=verilator SIM_BUILD=sim_vl COCOTB_TEST_MODULES=test_flash \
        EXTRA_ARGS="--timing -Wno-fatal --timescale 1ns/1ps"
    python3 -m cocotb_tools.check_results results_learn.xml

Formal proofs (yosys only):

    sh formal/prove.sh

I2C learn and clone (experimental):

    cd test && make -f Makefile.i2c
    python3 -m cocotb_tools.check_results results_i2c.xml
