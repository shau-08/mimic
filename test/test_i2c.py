"""Learn a small I2C part (cocotbext-i2c handles the bus), catch a variant, check the clone."""
import os
import cocotb
from cocotb.task import bridge
from cocotb.utils import get_sim_time
from cocotbext.i2c import I2cDevice, I2cMaster
import test_learn as T
from tools import programs as P

RESET, STATUS, UNLOCK, ARM = 0xF0, 0x20, 0x5A, 0x31
SHORT = os.environ.get("SHORT") == "1"            # no ARM (2 states), for the gate netlist
T.ALPHABET = [RESET, STATUS, UNLOCK] + ([] if SHORT else [ARM])

class Part(I2cDevice):
    """ARM only works after UNLOCK. A read returns the state after the last command."""
    addr, quirk, state, cmd = 0x50, False, 0, 0

    async def handle_write(self, cmd):
        self.cmd = cmd
        if cmd == RESET:
            self.state = 0
        elif cmd == UNLOCK and self.state == 0:
            self.state = 1
        elif cmd == ARM and (self.state == 1 or self.quirk):
            self.state = 2

    async def handle_read(self):
        return 0x10 | self.state

async def no_spi_device(dut, holder):
    pass

# Every word begins with RESET (there is no reset wire), hidden from the learner.
_query, _test = T.query_chip, T.chip_test

async def query_after_reset(a, word):
    return (await _query(a, (RESET,) + tuple(word)))[1:]

async def test_after_reset(a, u, depth, e):
    bad = await _test(a, (RESET,) + tuple(u), depth, e)
    return bad and bad[1:]

T.query_chip, T.chip_test, T.device_model = query_after_reset, test_after_reset, no_spi_device
P.probe_query, P.probe_test = P.i2c_probe_query, P.i2c_probe_test

async def sweep(a, m, suffixes, depth):
    await a.table(m)
    for u in m.access:
        for e in suffixes:
            bad = await T.chip_test(a, u, depth, e)
            if bad:
                return bad

@cocotb.test()
async def learn_i2c_part(dut):
    a, b, holder = await T.setup(dut, None)
    part = Part(sda=dut.sda, sda_o=dut.dev_sda_o, scl=dut.scl, scl_o=dut.dev_scl_o)
    part.log.setLevel("WARNING")
    probe = T.ChipProbe(a)
    learner = T.OnChip(probe, T.ALPHABET, extra_states=1, max_states=8)
    m = await bridge(learner.learn)()
    cocotb.log.info("LEARNED states=%d queries=%d chip_runs=%d sim_ms=%.1f",
                    len(m), probe.queries, learner.runs, get_sim_time("us") / 1000)
    assert len(m) == (2 if SHORT else 3), len(m)

    if not SHORT:                                   # the variant differs only in ARM
        part.quirk, part.state = True, 0
        found = await sweep(a, m, list(learner.E), 1)
        cocotb.log.info("VARIANT counterexample=%s", found and [hex(c) for c in found])
        assert found

    dut.use_clone.value = 1
    await b.cfg(0, len(T.ALPHABET))
    await b.load(P.i2c_clone()); await b.table(m); await b.start()
    bad = await sweep(a, m, list(learner.E), 1)
    assert not bad, bad
    cocotb.log.info("CLONE matches at depth 1, sim_ms=%.1f", get_sim_time("us") / 1000)

    # an independent controller (cocotbext-i2c) talks to the clone; chip "a" is stopped
    reference = Part.__new__(Part)
    reference.quirk, reference.state = False, 0
    for speed in (100e3, 400e3):
        master = I2cMaster(sda=dut.sda, sda_o=dut.m_sda_o, scl=dut.scl, scl_o=dut.m_scl_o, speed=speed)
        master.log.setLevel("WARNING")
        script = (RESET, STATUS, ARM, STATUS, UNLOCK, STATUS, ARM, STATUS, UNLOCK, RESET, STATUS)
        for cmd in (c for c in script if c in T.ALPHABET):
            await master.write(0x50, [cmd]); await master.send_stop()
            got = (await master.read(0x50, 1))[0]; await master.send_stop()
            await reference.handle_write(cmd)
            want = await reference.handle_read()
            assert got == want, (speed, hex(cmd), hex(got), hex(want))
        cocotb.log.info("CLONE answers third-party controller at %d kHz", speed // 1000)
