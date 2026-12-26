# Instruction set

Programs hold up to 64 words of 16 bits: `[15:12]` opcode, `[11:8]` delay or condition,
`[7:0]` argument. The assembler is `tools/asm.py`; `;` starts a comment and `name:` is a label.

An instruction takes one clock, plus `[n]` (0 to 15) extra clocks if written after it.
`jmp`, `call` and `ldp` use the delay field for other things, so they take no delay.

| Op | Assembly | Effect |
|---|---|---|
| 0 | `nop` | Nothing |
| 1 | `set p, 0\|1\|z [od]` | Drive pin p low or high, or release it. With `od`, 1 releases it |
| 2 | `out p [od] [lsb]` | Shift one bit of OSR to pin p, MSB first unless `lsb` |
| 3 | `in p [lsb]` | Shift pin p into ISR |
| 4 | `wait p 0\|1` | Stall until pin p has that level |
| 5 | `tsync [half]` | Restart the bit timer, optionally half a period in |
| 6 | `tick` | Stall until the bit timer fires |
| 7, 8 | `ldx n`, `ldy n` | Load a loop counter |
| 9 | `jmp [cond] label`, `call label` | Branch, or call (two levels deep) |
| 10 | `pull` | Next host byte to OSR; stalls if none |
| 11 | `push` | ISR to the host; stalls if the queue is full |
| 12 | `ldo n` | Load OSR with a constant |
| 13 | `ldp n` | Set the 16-bit timer period in clocks (assembles to two words) |
| 14 | `mov a, b`, `ret`, `m op` | Register moves, return, model unit |
| 15 | `halt` | Stop until RUN goes low |

**Conditions:** none, `x--` (jump if X is not 0, then decrement), `y--`, `1` or `0` (last bit
read by `in`, or the last model flag), `txempty`.

**Moves:** `mov osr, isr`, `mov x, isr`, `mov osr, x`, `mov y, isr`, `mov isr, osr`.

**Model unit (`m op`):** `sym` load the next command of the test word; `check` compare reply and
delay with the table; `look` answer a received command; `start` restart the word; `nextword` step
to the next word; `reply` load the pending reply; `t0` and `latch` time an event; `measlo` and
`meashi` read that time; `waitcd` stall for the learned delay.

**Pins** are `uio[7:0]`, read through a two-stage synchroniser (two clocks of latency).

**LATE** (`uo[4]`) stays set if the timer fires again before the previous tick was consumed.
It can also be set while a program waits at `pull`.

# Host port

SPI mode 0: `ui[0]` SCK (at most clock/8), `ui[1]` MOSI, `ui[2]` CS_N, `uo[0]` MISO.
`ui[3]` is RUN; while low, the engine is reset and the pins are released.
Status: `uo[1]` byte to read, `uo[2]` room to send, `uo[3]` halted, `uo[4]` late.

| Frame | Meaning |
|---|---|
| `01 addr hi lo ...` | Load program words (also empties both queues). Do this with RUN low |
| `02 b ...` | Queue bytes for `pull` (4 deep; extra bytes are dropped) |
| `03 00` | Read one byte from `push` |
| `04 addr data ...` | Write model settings |
| `05 00 ...` | Read status, position and the three middle symbols of the test word |
| `06 entry b0 b1 reply ...` | Write table entries, where entry = state x 8 + command |

A table entry is `b0 = next_state[7:5], busy[11:8] in [3:0]`, `b1 = busy[7:0]`, then the reply.

Settings addresses: `00` number of commands, `01` prefix length, `02` suffix length, `03` middle
depth (0 to 3), `04` timing tolerance, `05` clone mode, `08-0F` command bytes, `10-1F` prefix,
`20-2F` suffix. Command byte 0 is reserved for reading a reply.
