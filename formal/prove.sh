#!/bin/sh
# Proves the assertions in src/project.v and src/core.v by induction. Needs only yosys.
cd "$(dirname "$0")/.."
yosys -q -l formal/prove.log -p "read_verilog -formal -DFORMAL $1 src/project.v src/core.v formal/model_free.v; \
  prep -top tt_um_shau08_mimic; flatten; memory -nordff; async2sync; opt_clean; \
  sat -tempinduct -prove-asserts -set-assumes -seq 1 -maxsteps 20 -verify" \
  && echo PROVED || { echo FAILED; exit 1; }
