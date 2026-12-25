"""Every program is loaded through the real host pins and judged by third-party models."""
import random, cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer, RisingEdge, FallingEdge, with_timeout
from cocotbext.uart import UartSource, UartSink
from cocotbext.spi import SpiBus, SpiMaster, SpiSlaveBase, SpiConfig
from cocotbext.i2c import I2cMemory
from tools.asm import assemble
from tools import programs as P

CLK_NS = 20                                        # 50 MHz

async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    dut.rst_n.value = 0; dut.ui_in.value = 0x04
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)

class Host:
    def __init__(self, dut): self.dut, self.run = dut, 0
    async def _pins(self, sck, mosi, cs):
        self.dut.ui_in.value = sck | mosi << 1 | cs << 2 | self.run << 3
        await ClockCycles(self.dut.clk, 4)
    async def frame(self, data):
        got = []
        await self._pins(0, 0, 0)
        for byte in data:
            r = 0
            for i in range(7, -1, -1):
                b = byte >> i & 1
                await self._pins(0, b, 0)
                r = r << 1 | (int(self.dut.uo_out.value) & 1)
                await self._pins(1, b, 0)
            await self._pins(0, 0, 0)
            got.append(r)
        await self._pins(0, 0, 1)
        return got
    async def load(self, src):
        self.run = 0; await self._pins(0, 0, 1)
        words = assemble(src)
        await self.frame([1, 0] + [b for w in words for b in (w >> 8, w & 255)])
    async def start(self): self.run = 1; await self._pins(0, 0, 1)
    async def send(self, *b): await self.frame([2, *b])
    async def recv(self): return (await self.frame([3, 0]))[1]
    async def wait_flag(self, bit):
        for _ in range(100_000):
            if int(self.dut.uo_out.value) >> bit & 1: return
            await ClockCycles(self.dut.clk, 10)
        raise AssertionError(f"status bit {bit} never set")

@cocotb.test()
async def uart_tx(dut):
    for baud in (9600, 115200, 1_000_000):
        await reset(dut); h = Host(dut)
        sink = UartSink(dut.line0, baud=baud)
        await h.load(P.uart_tx(round(50e6 / baud))); await h.start()
        data = [0x00, 0xFF, 0x55, 0xA7]
        await Timer(2 * 10**9 // baud, "ns")
        sink.clear()
        await h.send(*data)
        got = []
        for _ in data:
            got += list(await with_timeout(sink.read(1), 20 * 10**9 // baud, "ns"))
        assert got == data, (baud, got)

@cocotb.test()
async def uart_rx_with_baud_error(dut):
    for err in (0.98, 1.0, 1.02):
        await reset(dut); h = Host(dut)
        src = UartSource(dut.dev1, baud=int(115200 * err))
        await h.load(P.uart_rx(434)); await h.start()
        for b in (0x00, 0xFF, 0x5A, 0xC3):
            await src.write([b]); await src.wait()
            await h.wait_flag(1)
            assert await h.recv() == b, (err, b)

class Peer(SpiSlaveBase):
    def __init__(self, bus, mode, reply):
        self._config = SpiConfig(word_width=8, cpol=bool(mode >> 1), cpha=bool(mode & 1),
                                 msb_first=True, cs_active_low=True, sclk_freq=5e6)
        self.reply, self.got = reply, []
        super().__init__(bus)
    async def _transaction(self, frame_start, frame_end):
        await frame_start
        word = self.reply
        if not self._config.cpha:                  # CPHA=0: MSB must be valid before the first edge
            self._miso.value = word >> 7
            word = word << 1 & 0xFF
        self.got.append(int(await self._shift(8, tx_word=word)))
        await frame_end

@cocotb.test()
@cocotb.parametrize(mode=[0, 1, 2, 3])            # one test per mode: a fresh peer each time
async def spi_controller(dut, mode):
    await reset(dut); h = Host(dut)
    await h.load(P.spi_controller(mode)); await h.start()
    await ClockCycles(dut.clk, 20)
    bus = SpiBus(dut, sclk_name="line0", mosi_name="line1", miso_name="dev2", cs_name="line3")
    peer = Peer(bus, mode, 0x2D)
    for b in (0xA5, 0x01, 0xFE):
        await h.send(b); await h.wait_flag(1)
        r = await h.recv()
        assert r == 0x2D, (mode, hex(r))
    assert peer.got == [0xA5, 0x01, 0xFE], (mode, peer.got)

@cocotb.test()
async def spi_target_mode0(dut):
    await reset(dut); h = Host(dut)
    await h.load(P.spi_target()); await h.start()
    bus = SpiBus(dut, sclk_name="dev0", mosi_name="dev1", miso_name="line2", cs_name="dev3")
    m = SpiMaster(bus, SpiConfig(word_width=8, sclk_freq=4e6, cpol=False, cpha=False,
                                 msb_first=True, cs_active_low=True, frame_spacing_ns=1000))
    for tx, rx in ((0x96, 0x21), (0x00, 0xFF), (0x7E, 0x81)):
        await h.send(tx); await ClockCycles(dut.clk, 20)
        await m.write([rx]); got = await m.read(1)
        assert got[0] == tx, (hex(tx), hex(got[0]))
        await h.wait_flag(1)
        assert await h.recv() == rx

def memory(dut):
    return I2cMemory(sda=dut.line1, sda_o=dut.dev1, scl=dut.line0, scl_o=dut.dev0, addr=0x50, size=256)

@cocotb.test()
async def i2c_write_then_read(dut):
    for khz in (100, 400):
        await reset(dut); h = Host(dut); mem = memory(dut)
        div = 50_000 // (khz * 4) + 1
        await h.load(P.i2c_write(div, 2)); await h.start()
        await h.send(0xA0, 0x10, 0xC9); await h.wait_flag(3)
        assert mem.read_mem(0x10, 1) == b"\xC9", mem.read_mem(0x10, 1)
        mem.write_mem(0x22, b"\x6B")
        await h.load(P.i2c_read(div)); await h.start()
        await h.send(0xA0, 0x22, 0xA1); await h.wait_flag(3)
        assert await h.recv() == 0x6B

@cocotb.test()
async def i2c_nack_is_reported(dut):
    await reset(dut); h = Host(dut); memory(dut)
    await h.load(P.i2c_write(125, 2)); await h.start()
    await h.send(0xB0, 0, 0); await h.wait_flag(3)          # nobody at this address
    assert await h.recv() == 0xEE

@cocotb.test()
async def i2c_clock_stretching(dut):
    await reset(dut); h = Host(dut); mem = memory(dut)
    holds = 0
    async def stretch():
        nonlocal holds
        n = 0
        while True:
            await FallingEdge(dut.line0); n += 1
            if n % 9 == 0:                                   # hold SCL low for 20 us
                dut.stretch0.value = 0; await Timer(20, "us"); dut.stretch0.value = 1; holds += 1
    cocotb.start_soon(stretch())
    await h.load(P.i2c_write(125, 2)); await h.start()
    await h.send(0xA0, 0x33, 0x5D); await h.wait_flag(3)
    assert holds >= 2 and mem.read_mem(0x33, 1) == b"\x5D", (holds, mem.read_mem(0x33, 1))
