"""Learn an ordinary SPI flash (no extra wires), catch a variant, then check the clone."""
import os
import cocotb
from cocotb.task import bridge
from cocotb.triggers import First, NextTimeStep, ReadOnly, ValueChange
from cocotb.utils import get_sim_time
import test_learn as T
from mimic.flash import Flash, ALPHABET, RDSR, WREN, WRDI, WAKE
from tools import programs as P

SHORT = os.environ.get("SHORT") == "1"            # fewer commands (2 states), for the gate netlist
if SHORT:
    ALPHABET = [RDSR, WREN, WRDI, WAKE]
T.ALPHABET = ALPHABET
P.probe_query, P.probe_test = P.flash_query, P.flash_test     # same harness, SPI programs

async def flash_model(dut, holder):
    while True:                    # only the SPI wires matter, so wake when one changes
        await First(ValueChange(dut.cs), ValueChange(dut.sck))
        await ReadOnly()
        miso = holder[0].tick(int(dut.cs.value), int(dut.sck.value), int(dut.mosi.value))
        await NextTimeStep()
        dut.dev_miso.value = miso

T.device_model = flash_model

async def sweep(a, m, suffixes, depth):
    await a.table(m)
    for u in m.access:
        for e in suffixes:
            bad = await T.chip_test(a, u, depth, e)
            if bad:
                return bad

@cocotb.test()
async def learn_spi_flash(dut):
    a, b, holder = await T.setup(dut, Flash())
    probe = T.ChipProbe(a)
    learner = T.OnChip(probe, ALPHABET, extra_states=1, max_states=8)
    m = await bridge(learner.learn)()
    cocotb.log.info("LEARNED states=%d queries=%d chip_runs=%d sim_ms=%.1f",
                    len(m), probe.queries, learner.runs, get_sim_time("us") / 1000)
    assert len(m) == (2 if SHORT else 4)

    if not SHORT:                                   # the variant differs only around sleep
        holder[0] = Flash(quirk=True)
        found = await sweep(a, m, list(learner.E), 1)
        cocotb.log.info("VARIANT counterexample=%s", found and [hex(c) for c in found])
        assert found

    dut.use_clone.value = 1
    await b.cfg(0, len(ALPHABET))
    await b.load(P.flash_clone()); await b.table(m); await b.start()
    bad = await sweep(a, m, list(learner.E), 1)
    assert not bad, bad
    cocotb.log.info("CLONE matches at depth 1, sim_ms=%.1f", get_sim_time("us") / 1000)
