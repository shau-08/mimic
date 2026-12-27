"""Short version of test_learn.py, small enough to run on the gate netlist:
learn a 3-state device, catch a variant, then check a second chip's clone."""
import cocotb
from cocotb.task import bridge
from cocotb.utils import get_sim_time
import test_learn as T
from mimic.device import Device
from tools import programs as P

A, B, C = 0x9F, 0xAA, 0xC7
T.ALPHABET = [A, B, C]

def part(quirk=False):
    t = {(s, a): (s, 0x10 + s, 30) for s in range(3) for a in T.ALPHABET}
    t[0, B] = (1, 0x00, 30)
    t[1, C] = (2, 0x00, 200)             # a slow command
    t[2, B] = (0, 0x00, 30)
    if quirk:
        t[1, A] = (0, 0x11, 30)         # the variant forgets its progress
    return Device(t)

@cocotb.test()
async def learn_small_device(dut):
    a, b, holder = await T.setup(dut, part())
    probe = T.ChipProbe(a)
    learner = T.OnChip(probe, T.ALPHABET, extra_states=1, max_states=8)
    m = await bridge(learner.learn)()
    cocotb.log.info("LEARNED states=%d queries=%d chip_runs=%d sim_ms=%.1f",
                    len(m), probe.queries, learner.runs, get_sim_time("us") / 1000)
    assert len(m) == 3

    holder[0] = part(quirk=True)
    await a.table(m)
    found = None
    for u in m.access:
        for e in list(learner.E):
            found = found or await T.chip_test(a, u, 1, e)
    cocotb.log.info("VARIANT counterexample=%s", found and [hex(c) for c in found])
    assert found

    dut.use_clone.value = 1
    await b.cfg(0, len(T.ALPHABET))
    await b.cfg(5, 1)
    overhead = 0
    for attempt in range(2):
        await b.load(P.clone()); await b.table(m, overhead); await b.start()
        got = await T.query_chip(a, (A,))
        if attempt == 0:
            overhead = got[0][1] - m.run((A,))[0][1]
    await a.table(m)
    for u in m.access:
        for e in list(learner.E):
            bad = await T.chip_test(a, u, 1, e)
            assert not bad, bad
    cocotb.log.info("CLONE matches at depth 1")
