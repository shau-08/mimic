"""Assembles examples/ws2812.mim, loads it through the host pins and times the output."""
from pathlib import Path
import cocotb
from cocotb.triggers import RisingEdge, FallingEdge, with_timeout
from cocotb.utils import get_sim_time
from test_protocols import Host, reset

SOURCE = Path(__file__).resolve().parent.parent / "examples" / "ws2812.mim"

@cocotb.test()
async def ws2812_example(dut):
    await reset(dut); h = Host(dut)
    await h.load(SOURCE.read_text()); await h.start()
    data = [0xA5, 0x00, 0xFF]
    pulses = []

    async def watch():
        for _ in range(8 * len(data)):
            await RisingEdge(dut.line0); t0 = get_sim_time("ns")
            await FallingEdge(dut.line0)
            pulses.append((t0, get_sim_time("ns") - t0))

    watcher = cocotb.start_soon(watch())
    await h.send(*data)
    await with_timeout(watcher, 100, "us")

    bits = [1 if width > 600 else 0 for _, width in pulses]
    got = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    assert got == data, got
    for (_, width), bit in zip(pulses, bits):
        assert abs(width - (800 if bit else 400)) <= 150, (bit, width)
    for i in range(len(pulses) - 1):
        gap = pulses[i + 1][0] - pulses[i][0]
        limit = 1300 if i % 8 != 7 else 5000        # short pause allowed between bytes
        assert 1100 <= gap <= limit, (i, gap)
