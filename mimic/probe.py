"""What the on-chip query engine does: reset, send commands, sample replies and timing."""
HALF = 4   # chip clocks per SCK half period
NOP = 0x00 # read frame; reserved, never part of the alphabet

class Probe:
    def __init__(self, dev):
        self.dev, self.cycles, self.queries, self.cache = dev, 0, 0, {}

    def _tick(self, cs, sck, mosi):
        self.cycles += 1
        return self.dev.tick(cs, sck, mosi)

    def _frame(self, byte):
        got = 0
        self._tick(0, 0, 0)
        for i in range(7, -1, -1):
            bit = (byte >> i) & 1
            for _ in range(HALF):
                miso, _r = self._tick(0, 0, bit)
            got = (got << 1) | miso          # sample just before rising edge
            for _ in range(HALF):
                self._tick(0, 1, bit)
        self._tick(0, 0, 0)
        return got

    def command(self, byte, timeout=10_000):
        """Returns (reply, busy_cycles)."""
        self._frame(byte)
        busy = 0
        while not self._tick(1, 0, 0)[1]:
            busy += 1
            if busy > timeout:
                raise TimeoutError("device never became ready")
        reply = self._frame(NOP)
        self._tick(1, 0, 0)                  # release CS, or the next frame never starts
        return reply, busy

    def query(self, word):
        word = tuple(word)
        if word not in self.cache:
            self.queries += 1
            self.dev.reset()
            out = tuple(self.command(a) for a in word)
            for i in range(1, len(word) + 1):
                self.cache[word[:i]] = out[:i]
        return self.cache[word]
