"""Learn an unknown device through the chip's pins, then let one chip test another chip's clone."""
import cocotb
from cocotb.clock import Clock
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles, RisingEdge, FallingEdge
from cocotb.utils import get_sim_time
from mimic.device import flash_like, ALPHABET
from mimic.learn import Learner, difference
from tools.asm import assemble
from tools import programs as P

TOL = 3

class Chip:
    def __init__(self, dut, pins, status):
        self.dut, self.pins, self.status, self.run, self.bytes, self.loaded = dut, pins, status, 0, 0, None
    async def _p(self, sck, mosi, cs):
        self.pins.value = sck | mosi << 1 | cs << 2 | self.run << 3
        await ClockCycles(self.dut.clk, 4)
    async def frame(self, data):
        got = []; await self._p(0, 0, 0)
        for byte in data:
            r = 0
            for i in range(7, -1, -1):
                b = byte >> i & 1
                await self._p(0, b, 0); r = r << 1 | (int(self.status.value) & 1); await self._p(1, b, 0)
            await self._p(0, 0, 0); got.append(r); self.bytes += 1
        await self._p(0, 0, 1)
        return got
    async def stop(self): self.run = 0; await self._p(0, 0, 1)
    async def start(self): self.run = 1; await self._p(0, 0, 1)
    async def load(self, src):
        await self.stop()
        if self.loaded != src:
            await self.frame([1, 0] + [b for w in assemble(src) for b in (w >> 8, w & 255)])
            self.loaded = src
    async def cfg(self, addr, *data): await self.frame([4, addr, *data])
    async def table(self, m, offset=0):
        data = []
        for s in range(8):
            for a in range(8):
                nxt, (reply, busy) = m.trans[s][m.alphabet[a]] if s < len(m) and a < len(m.alphabet) else (0, (0, 0))
                busy = max(busy - offset, 0)
                data += [nxt << 5 | busy >> 8, busy & 255, reply]
        await self.frame([6, 0, *data])
    async def word(self, prefix, depth=0, suffix=()):
        idx = [ALPHABET.index(c) for c in prefix], [ALPHABET.index(c) for c in suffix]
        assert len(idx[0]) <= 16 and len(idx[1]) <= 16, "test word longer than the chip holds"
        await self.cfg(0, len(ALPHABET), len(idx[0]), len(idx[1]), depth, TOL)
        if idx[0]: await self.cfg(0x10, *idx[0])
        if idx[1]: await self.cfg(0x20, *idx[1])
    async def halted(self):
        for _ in range(200_000):
            if int(self.status.value) >> 3 & 1: return
            await ClockCycles(self.dut.clk, 20)
        raise AssertionError("never halted")
    async def result(self): return (await self.frame([5, 0, 0, 0, 0, 0]))[1:]

async def device_model(dut, holder):
    """The unknown part. Sees only the wires."""
    while True:
        await FallingEdge(dut.clk)
        dev = holder[0]
        if int(dut.drst.value): dev.reset(); dut.dev_miso.value = 0; dut.dev_ready.value = 1; continue
        if not dut.rst_n.value: continue
        miso, ready = dev.tick(int(dut.cs.value), int(dut.sck.value), int(dut.mosi.value))
        dut.dev_miso.value = miso; dut.dev_ready.value = ready

async def setup(dut, dev):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.rst_n.value = 0; dut.use_clone.value = 0; dut.a_ui.value = 4; dut.b_ui.value = 4
    await ClockCycles(dut.clk, 5); dut.rst_n.value = 1; await ClockCycles(dut.clk, 5)
    holder = [dev]
    cocotb.start_soon(device_model(dut, holder))
    a, b = Chip(dut, dut.a_ui, dut.a_uo), Chip(dut, dut.b_ui, dut.b_uo)
    await a.cfg(8, *ALPHABET); await b.cfg(8, *ALPHABET)
    return a, b, holder

async def query_chip(a, word):
    await a.load(P.probe_query()); await a.word(word); await a.start()
    raw = []
    while len(raw) < 3 * len(word):
        if int(a.status.value) >> 1 & 1: raw.append((await a.frame([3, 0]))[1])
        else: await ClockCycles(a.dut.clk, 20)
    await a.stop()
    return tuple((raw[i], raw[i+1] | raw[i+2] << 8) for i in range(0, len(raw), 3))

async def chip_test(a, u, depth, e):
    """One on-chip run covers len(alphabet)**depth words. Returns a failing word or None."""
    await a.load(P.probe_test()); await a.word(u, depth, e); await a.start(); await a.halted()
    status, pos, *mid = await a.result()
    await a.stop()
    if not status & 1: return None
    word = list(u) + [ALPHABET[i] for i in mid[:depth]] + list(e)
    return tuple(word[:pos])

class ChipProbe:
    """Membership queries. Jittery timings within TOL are snapped to the first value seen."""
    def __init__(self, a): self.a, self.cache, self.queries, self.seen = a, {}, 0, []
    def snap(self, t):
        for v in self.seen:
            if abs(v - t) <= TOL: return v
        self.seen.append(t); return t
    def query(self, word):
        word = tuple(word)
        if word not in self.cache:
            self.queries += 1
            out = tuple((r, self.snap(t)) for r, t in resume(query_chip)(self.a, word))
            for i in range(1, len(word) + 1): self.cache[word[:i]] = out[:i]
        return self.cache[word]

class OnChip(Learner):
    """Same L*, but the chip enumerates the middle of every conformance test itself."""
    runs = 0
    def counterexample(self, h):
        return resume(self._search)(h)
    async def _search(self, h):
        a = self.p.a
        await a.table(h)
        for depth in range(self.k + 2):
            for u in h.access:
                for e in list(self.E):
                    self.runs += 1
                    w = await chip_test(a, u, depth, e)
                    if w: return w
        return None

DEVICE = dict(base=30, erase_cycles=200)

@cocotb.test()
async def learn_clone_and_cross_check(dut):
    a, b, holder = await setup(dut, flash_like(**DEVICE))
    probe = ChipProbe(a)
    learner = OnChip(probe, ALPHABET, extra_states=1, max_states=8)
    t0 = get_sim_time("us")
    m = await bridge(learner.learn)()
    cocotb.log.info("LEARNED states=%d host_queries=%d chip_runs=%d sim_ms=%.1f timings=%s",
                    len(m), probe.queries, learner.runs, (get_sim_time("us") - t0) / 1000, probe.seen)
    assert len(m) == 5

    # the quirk part must be caught by the chip, against the model of the original
    holder[0] = flash_like(quirk=True, **DEVICE)
    await a.table(m)
    found = None
    for u in m.access:
        for e in list(learner.E):
            found = found or await chip_test(a, u, 1, e)
    cocotb.log.info("QUIRK counterexample=%s", found and [hex(c) for c in found])
    assert found

    # chip b becomes the device; chip a tests it exhaustively to depth 2
    dut.use_clone.value = 1
    await b.cfg(0, len(ALPHABET))                 # alphabet size
    await b.cfg(5, 1)                             # honour the reset wire
    overhead = 0
    for attempt in range(2):                      # measure the clone's fixed latency once, then subtract it
        await b.load(P.clone()); await b.table(m, overhead); await b.start()
        got = await query_chip(a, (ALPHABET[0],))
        if attempt == 0:
            overhead = got[0][1] - m.run((ALPHABET[0],))[0][1]
            cocotb.log.info("CLONE fixed latency = %d cycles", overhead)
    await a.table(m)
    bad = []
    for u in m.access:
        for e in list(learner.E):
            w = await chip_test(a, u, 2, e)
            if w: bad.append(w)
    cocotb.log.info("CLONE mismatching runs=%d first=%s", len(bad), bad[:1])
    assert not bad

@cocotb.test()
async def on_chip_versus_host_speed(dut):
    """Same 216 test words, both ways."""
    from itertools import product
    a, _, _ = await setup(dut, flash_like(**DEVICE))
    from mimic.probe import Probe
    ref = Probe(flash_like(**DEVICE))
    m = Learner(ref, ALPHABET, max_states=8).learn()
    first = await query_chip(a, (ALPHABET[0],))
    skew = first[0][1] - m.run((ALPHABET[0],))[0][1]
    words = list(product(ALPHABET, repeat=3))

    t0, n0 = get_sim_time("us"), a.bytes
    seen = []
    for w in words: seen.append(await query_chip(a, w))
    host_us, host_bytes = get_sim_time("us") - t0, a.bytes - n0
    assert all(abs(x[1] - y[1] - skew) <= TOL and x[0] == y[0]
               for w, got in zip(words, seen) for x, y in zip(got, m.run(w)))

    await a.table(m, -skew)
    await a.load(P.probe_test())
    t0, n0 = get_sim_time("us"), a.bytes
    assert await chip_test(a, (), 3, ()) is None
    chip_us, chip_bytes = get_sim_time("us") - t0, a.bytes - n0
    cocotb.log.info("SPEED words=%d host: %.0f us %d bytes | chip: %.0f us %d bytes | x%.1f",
                    len(words), host_us, host_bytes, chip_us, chip_bytes, host_us / chip_us)
