#!/bin/sh
# Usage: sh learn_gates.sh [test_learn_small | test_flash]   (use SHORT=1 with test_flash)
# Short learn / clone test on the built gate netlist.
# Needs: yosys, PDK_ROOT, `pip install verilator` (5.036 or later), and
# gate_level_netlist.v (the .v file from the tt_submission artifact) in this folder.
set -e
cd "$(dirname "$0")"
LIB=$(ls "$PDK_ROOT"/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/*typ_1p20V*)
# Replace each cell with its logic function from the library, so Verilator can run it.
[ gate_compact.v -nt gate_level_netlist.v ] || yosys -q -p "read_liberty -ignore_miss_func $LIB; read_verilog gate_level_netlist.v; \
  hierarchy -top tt_um_shau08_mimic; flatten; proc; opt -full; opt_clean -purge; \
  write_verilog -noattr gate_compact.v"
export PATH="$(python3 -c 'import os,verilator;print(os.path.dirname(verilator.__file__))')/bin:$PATH"
rm -f results_learn.xml
make -f Makefile.learn SIM=verilator SIM_BUILD=sim_learn_gates \
  VERILOG_SOURCES="$PWD/gate_compact.v $PWD/tb2.v" \
  EXTRA_ARGS="--timing -Wno-fatal --timescale 1ns/1ps" COCOTB_TEST_MODULES=${1:-test_learn_small}
python3 -m cocotb_tools.check_results results_learn.xml
