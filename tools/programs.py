"""Protocols as programs. Edit, reassemble, load: no RTL change."""

def uart_tx(div, pin=0): return f"""
    ldp {div}
    set {pin}, 1
top: pull
    tsync
    set {pin}, 0
    ldx 7
bit: tick
    out {pin} lsb
    jmp x-- bit
    tick
    set {pin}, 1
    tick
    jmp top
"""

def uart_rx(div, pin=1): return f"""
    ldp {div}
top: wait {pin} 0
    tsync half
    tick
    ldx 7
bit: tick
    in {pin} lsb
    jmp x-- bit
    tick
    push
    wait {pin} 1
    jmp top
"""

# pins: 0 SCK, 1 MOSI, 2 MISO, 3 CS
def spi_controller(mode):
    cpol, cpha = mode >> 1, mode & 1
    lead, trail = 1 - cpol, cpol
    body = (f"out 1 [3]\n set 0, {lead} [3]\n in 2\n set 0, {trail}" if cpha == 0 else
            f"set 0, {lead}\n out 1 [3]\n set 0, {trail} [3]\n in 2")
    return f"""
    set 0, {cpol}
    set 3, 1
top: pull
    set 3, 0 [7]
    ldx 7
bit: {body}
    jmp x-- bit
    push [7]
    set 3, 1 [7]
    jmp top
"""

def spi_target():                               # mode 0
    return """
top: pull
    wait 3 0
    ldx 7
bit: out 2
    wait 0 1
    in 1
    wait 0 0
    jmp x-- bit
    push
    wait 3 1
    set 2, z
    jmp top
"""

# pins: 0 SCL, 1 SDA (both open drain). div = clocks per quarter bit.
_SUBS = """
clk:  set 0, 1 od         ; one SCL pulse, sampling SDA in the middle
      wait 0 1            ; honour clock stretching
      tsync
      tick
      in 1
      tick
      set 0, 0 od
      tick
      ret
wbyte: ldx 7
wb:   out 1 od
      tick
      call clk
      jmp x-- wb
      set 1, 1 od         ; release SDA for ACK
      tick
      call clk
      ret
"""
_START = "set 1, 0 od\n    tsync\n    tick\n    set 0, 0 od\n    tick"
_STOP = """set 1, 0 od
    tick
    set 0, 1 od
    wait 0 1
    tsync
    tick
    set 1, 1 od
    tick
    halt"""

def i2c_write(div, n):
    """div = clocks per quarter bit. Host supplies: addr+W, then n more bytes."""
    return f"""
    ldp {div}
    ldy {n}
    {_START}
byte: pull
    call wbyte
    jmp 1 nack
    jmp y-- byte
stop: {_STOP}
nack: ldo 0xEE
    mov isr, osr
    push
    jmp stop
{_SUBS}"""

def i2c_read(div):
    """Random read of one byte. Host supplies: addr+W, register, addr+R."""
    return f"""
    ldp {div}
    ldy 1
    {_START}
byte: pull
    call wbyte
    jmp 1 nack
    jmp y-- byte
    set 0, 1 od          ; repeated START
    wait 0 1
    tsync
    tick
    {_START}
    pull
    call wbyte
    jmp 1 nack
    set 1, 1 od
    ldx 7
rd: tick
    call clk
    jmp x-- rd
    push
    tick
    call clk             ; SDA released = NACK, one byte only
stop: {_STOP}
nack: ldo 0xEE
    mov isr, osr
    push
    jmp stop
{_SUBS}"""

# Probe pins: 0 SCK, 1 MOSI, 2 MISO, 3 CS, 4 READY, 5 device reset
_PROBE = """
    set 3, 1
    set 0, 0
word: set 5, 1 [8]
    set 5, 0 [8]
    m start
next: m sym
    jmp 1 done
    call frame
    m t0
    nop [6]
    wait 4 1
    m latch
    ldo 0
    call frame           ; read frame: reply arrives in ISR
{BODY}
done: {DONE}
frame: set 3, 0 [4]
    ldx 7
bit: out 1 [3]
    set 0, 1 [3]
    in 2
    set 0, 0
    jmp x-- bit
    set 3, 1 [12]
    ret
"""

def probe_query():
    """Run one word and report (reply, busy_lo, busy_hi) per command. Used for learning."""
    return _PROBE.replace("{BODY}", "    push\n    m measlo\n    push\n    m meashi\n    push\n    jmp next").replace("{DONE}", "halt")

def probe_test():
    """Check every middle sequence against the table; halt at the first mismatch."""
    return _PROBE.replace("{BODY}", "    m check\n    jmp 1 stop\n    jmp next").replace(
        "{DONE}", "m nextword\n    jmp 0 word\nstop: halt")

def clone():
    """SPI target that answers from the learned table."""
    return """
    set 4, 1
top: m reply
    wait 3 0
    ldx 7
bit: out 2
    wait 0 1
    in 1
    wait 0 0
    jmp x-- bit
    wait 3 1
    set 4, 0
    m look
    jmp 1 skip
    m waitcd
skip: set 4, 1
    set 2, z
    jmp top
"""

# Ordinary SPI (mode 0): no READY or reset wire. Pins: 0 SCK, 1 MOSI, 2 MISO, 3 CS.
# Each command is sent alone (so it takes effect on CS rising), then sent again with a
# second byte to read the reply. This is only valid for commands that are safe to repeat.
# Every word starts with ABh (leave power-down) and 04h (clear write enable).
_FLASH_PROBE = """
    set 3, 1
    set 0, 0
word: ldo 0xAB
    call short
    ldo 0x04
    call short
    m start
next: m sym
    jmp 1 done
    call short
    mov osr, isr         ; ISR holds the command, read back from MOSI
    call long            ; reply arrives in ISR
{BODY}
done: {DONE}
short: set 3, 0 [4]
    ldx 7
sbit: out 1 [3]
    set 0, 1 [3]
    in 1
    set 0, 0
    jmp x-- sbit
    set 3, 1
    ldy 10
gap: nop [15]            ; about 3.7 us for the part to wake or sleep
    jmp y-- gap
    ret
long: set 3, 0 [4]
    call byte
    ldo 0 [15]
    call byte
    set 3, 1 [12]
    ret
byte: ldx 7
bit: out 1 [3]
    set 0, 1 [3]
    in 2
    set 0, 0
    jmp x-- bit
    ret
"""

def flash_query():
    return _FLASH_PROBE.replace("{BODY}", "    push\n    m measlo\n    push\n    m meashi\n    push\n    jmp next").replace("{DONE}", "halt")

def flash_test():
    return _FLASH_PROBE.replace("{BODY}", "    m check\n    jmp 1 stop\n    jmp next").replace(
        "{DONE}", "m nextword\n    jmp 0 word\nstop: halt")

def flash_clone():
    """Answers as the learned part: command byte in, reply during the next byte."""
    return """
top: set 2, z
    wait 3 0
    ldx 7
cmd: wait 0 1
    in 1
    wait 0 0
    jmp x-- cmd
    m look
    m reply
    ldx 7
bit: out 2
poll: in 3             ; CS rose: the frame had no second byte
    jmp 1 top
    in 0
    jmp 0 poll
    wait 0 0
    jmp x-- bit
    wait 3 1
    jmp top
"""

# I2C (experimental). Pins: 0 SCL, 1 SDA, both open drain. The part is at address 50h.
# One symbol is two transactions: write the command byte, then read one byte back.
# m sym runs after the address so the command is still in OSR when it is sent.
_I2C_PROBE = """
    set 0, 1 od
    set 1, 1 od
word: m start
next: call start
    ldo 0xA0
    call wbyte
    m sym
    jmp 1 done
    call wbyte
    call stop
    call start
    ldo 0xA1
    call wbyte
    ldx 7
rd: nop [15]
    call clk
    jmp x-- rd
    set 0, 1 od          ; ninth clock with SDA released: NACK
    wait 0 1
    nop [15]
    set 0, 0 od
    call stop
{BODY}
done: {DONE}
start: set 1, 1 od
    set 0, 1 od
    wait 0 1 [15]
    set 1, 0 od [15]
    set 0, 0 od [15]
    ret
stop: set 1, 0 od [15]
    set 0, 1 od
    wait 0 1 [15]
    set 1, 1 od [15]
    ret
wbyte: ldx 7
wb: out 1 od [15]
    call clk
    jmp x-- wb
    set 1, 1 od [15]     ; release SDA for the ACK clock (the ACK is not checked)
    call clk
    ret
clk: set 0, 1 od
    wait 0 1             ; allows clock stretching
    nop [15]
    in 1
    set 0, 0 od [7]
    ret
"""

def i2c_probe_query():
    return _I2C_PROBE.replace("{BODY}", "    push\n    m measlo\n    push\n    m meashi\n    push\n    jmp next").replace("{DONE}", "halt")

def i2c_probe_test():
    return _I2C_PROBE.replace("{BODY}", "    m check\n    jmp 1 halt\n    jmp next").replace(
        "{DONE}", "m nextword\n    jmp 0 word\nhalt: halt")

def i2c_clone():
    """I2C target that answers from the learned table. Acknowledges ANY address."""
    return """
    set 0, 1 od
    set 1, 1 od
idle: wait 1 1           ; START is SDA falling while SCL is high
    wait 1 0
    in 0
    jmp 0 idle
    wait 0 0
    call rbyte           ; address; the last bit read is R/W
    call ack
    jmp 1 read
    call rbyte
    m look
    call ack
    jmp idle
read: m reply
    ldx 7
tx: out 1 od
    wait 0 1
    wait 0 0
    jmp x-- tx
    set 1, 1 od
    wait 0 1             ; controller's NACK
    wait 0 0
    jmp idle
rbyte: ldx 7
rb: wait 0 1
    in 1
    wait 0 0
    jmp x-- rb
    ret
ack: set 1, 0 od
    wait 0 1
    wait 0 0
    set 1, 1 od
    ret
"""
