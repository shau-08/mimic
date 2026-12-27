"""Simulated SPI NOR flash, non-destructive commands only. A simplified model of common
datasheet behaviour (W25Q style), not checked against a real part."""

RDID, RDSR, WREN, WRDI, SLEEP, WAKE = 0x9F, 0x05, 0x06, 0x04, 0xB9, 0xAB
ALPHABET = [RDID, RDSR, WREN, WRDI, SLEEP, WAKE]

class Flash:
    def __init__(self, quirk=False):
        self.quirk = quirk          # variant: going to sleep also clears write enable
        self.wel = self.asleep = False
        self.cs, self.sck, self.rx, self.n, self.tx = 1, 0, 0, 0, None

    def tick(self, cs, sck, mosi):
        """One clock. Returns MISO (1 when not driving, as with a pull-up)."""
        if self.cs and not cs:
            self.rx, self.n, self.tx = 0, 0, None
        if not cs and sck and not self.sck:
            if self.n < 8:
                self.rx = (self.rx << 1 | mosi) & 0xFF
            self.n += 1
        if not cs and not sck and self.sck:
            if self.n == 8 and not self.asleep:
                self.tx = {RDID: 0xEF, RDSR: 2 if self.wel else 0}.get(self.rx)
            elif self.tx is not None:
                self.tx = self.tx << 1 & 0xFF
        if cs and not self.cs:
            self._finish()
        self.cs, self.sck = cs, sck
        return 1 if cs or self.tx is None else self.tx >> 7 & 1

    def _finish(self):
        if self.rx == WAKE and self.n >= 8:
            self.asleep = False
        elif self.n == 8 and not self.asleep:       # these need CS to rise after 8 bits
            if self.rx == WREN:
                self.wel = True
            elif self.rx == WRDI:
                self.wel = False
            elif self.rx == SLEEP:
                self.asleep = True
                if self.quirk:
                    self.wel = False
