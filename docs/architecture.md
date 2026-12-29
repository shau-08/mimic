# Architecture

    host (SPI) --> program memory 64 x 16 --> pin engine <--> 8 pins <--> device
               --> byte queues (4 + 4)    <--/     |
               --> model unit: 8 x 8 table, test-word sequencer

- **Pin engine** (`src/core.v`): X and Y counters, input and output shift registers, a two-level
  call stack and a 16-bit bit timer. Protocols are programs, so a new one needs no RTL change.
- **Model unit** (`src/model.v`): a learned Mealy machine with up to 8 states and 8 one-byte
  commands, each entry giving next state, reply and busy time. It also builds test words
  (prefix, up to 3 middle commands, suffix) so checking runs without the host.
- **Top** (`src/project.v`): host port, program memory and queues. Storage is flip-flops.

## Learn, check, impersonate

1. The pin program puts the device in a known state, sends a command sequence and reads replies.
2. Host software (`mimic/learn.py`) builds a state machine from the results.
3. The chip runs further test words itself and halts at the first mismatch.
4. The table is loaded and a clone program answers as the device would.

The check is bounded: it can only guarantee agreement if the real device has at most a stated
number of states beyond the learned model. It does not prove equivalence to any device.

Two program sets use the same chip logic:

| | Ordinary SPI (`flash_*`) | Ready-wire device (`probe_*`, `clone`) |
|---|---|---|
| Wires | SCK, MOSI, MISO, CS | Also READY and device reset |
| Reply | In the second byte of the frame | In the next frame |
| Also learns | Replies only | Replies and busy time |
| Needs | Commands that are safe to send twice | A device built to that interface |

The ordinary SPI test learns a simplified flash model (read ID, read status, write enable and
disable, sleep, wake; 4 states). It is our own model, not checked against a real part. The test
runs near 4.5 MHz SCK. The clone needs a pause between bytes (0.5 us in the test) to choose its
reply; the shortest workable pause is not measured, and many controllers leave none.

### I2C (experimental)

`i2c_probe_*` and `i2c_clone` learn a part that takes a one-byte command and returns one byte on
the next read. No chip change was needed. The test part is our own 3-state model on top of the
third-party `cocotbext-i2c` bus handling; after learning, the same library's controller reads the
clone correctly at 100 and 400 kHz. A short version also passes on the gate netlist.

Limits: the clone acknowledges **any** address, so it cannot share a bus with other targets. The
probe does not check ACKs, the address is fixed at 50h, and reply timing is not learned.

## Formal checks

`sh formal/prove.sh` (needs yosys) proves by induction:

- reset or RUN low releases all pins and clears the program counter and halt;
- pins and program counter change only when an instruction executes, and HALT holds;
- the engine never pops an empty queue or pushes a full one;
- each queue holds at most 4 bytes, and a host read never advances past an empty queue.

Assumptions: reset at the first clock, and programs are loaded (command `01`) only while RUN is
low. The queue properties have not been proven without the second one. The model unit is replaced
by free signals, so nothing is proven about it, and protocol behaviour is not covered.

## Results at commit aa82fba (before this documentation was added)

| Item | Result |
|---|---|
| Clock | 50 MHz; setup slack 6.4 ns (slow corner), hold slack 0.07 ns, estimated maximum 73 MHz |
| Utilisation | About 30% of 8x4 tiles |
| Checks | Precheck and gate-level protocol tests pass |
| Remaining warnings | 4 max slew, 1 max capacitance, 5 max fanout |

## Limits

Learning covers SPI and, experimentally, I2C, and has been tested only on simulated devices. The full tests run on the
source; short ones also pass on the gate netlist.

With the ready wire, the clone cannot answer arbitrarily fast. The tests measure its fixed delay with the first
command; with a 10-cycle device that measurement was wrong and longer delays then mismatched.
With 30 cycles or more for the shortest command, the tests pass. The exact floor is not measured.
Nothing has run on an FPGA or silicon. Replies that depend on the outside world, large memory
contents and secrets cannot be learned.
