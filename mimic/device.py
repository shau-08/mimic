"""Simulated SPI-mode-0 peripherals. The learner may only touch pins."""
import random

class Device:
    """Hidden Mealy machine behind an SPI target with a READY line.
    table[(state, byte)] = (next_state, reply_byte, busy_cycles)
    A command byte is one CS frame; the reply is read in the next frame."""
    def __init__(self, table, default=(None, 0xFF, 2)):
        self.table, self.default = table, default
        self.reset()

    def reset(self):
        self.state, self.cs, self.sck = 0, 1, 0
        self.rx = self.n = self.busy = 0
        self.tx = self.pending = 0x00

    def tick(self, cs, sck, mosi):
        """One chip clock. Returns (miso, ready)."""
        if self.cs and not cs:
            self.rx = self.n = 0
            self.tx = self.pending
        if not cs and sck and not self.sck:
            self.rx = ((self.rx << 1) | mosi) & 0xFF
            self.n += 1
        if not cs and not sck and self.sck:
            self.tx = (self.tx << 1) & 0xFF
        if cs and not self.cs and self.n == 8 and self.rx != 0x00:   # 0x00 = read/NOP
            nxt, reply, busy = self.table.get((self.state, self.rx), self.default)
            self.state = self.state if nxt is None else nxt
            self.pending, self.busy = reply, busy
        elif self.busy:
            self.busy -= 1
        self.cs, self.sck = cs, sck
        return (self.tx >> 7) & 1, int(self.busy == 0)

# Commands of the demo part: a flash-like device with unlock and erase.
ID, UNLOCK1, UNLOCK2, ERASE, STATUS, LOCK = 0x9F, 0xAA, 0x55, 0xC7, 0x05, 0x04
ALPHABET = [ID, UNLOCK1, UNLOCK2, ERASE, STATUS, LOCK]

def flash_like(erase_cycles=40, quirk=False, base=2):
    """quirk=True models a 'compatible' part: a status read cancels a half unlock."""
    t = {}
    for s in range(5):
        t[s, ID] = (s, 0xC2, base)
        t[s, STATUS] = (s, [0x00, 0x00, 0x02, 0x01, 0x80][s], base)
        t[s, LOCK] = (0, 0x00, base)
        t[s, UNLOCK1] = (1, 0x00, base)
        t[s, UNLOCK2] = (0, 0xFF, base)
        t[s, ERASE] = (s, 0xEE, base)
    t[1, UNLOCK2] = (2, 0x00, base)     # unlocked
    t[2, ERASE] = (3, 0x00, erase_cycles)
    t[3, STATUS] = (4, 0x01, base)      # one busy poll, then done
    t[3, ERASE] = (3, 0xEE, base)
    if quirk:
        t[1, STATUS] = (0, 0x00, base)
    return Device(t)

def random_device(n_states, alphabet, seed):
    r = random.Random(seed)
    return Device({(s, a): (r.randrange(n_states), r.choice([0, 1, 2, 3]), r.choice([2, 10, 30]))
                   for s in range(n_states) for a in alphabet})

def lock_device(secret):
    """Combination lock: opens only after the exact sequence. Hard to learn by testing."""
    t = {}
    for i, key in enumerate(secret):
        for a in set(secret) | {0x11}:
            t[i, a] = (0, 0, 2)
        t[i, key] = (i + 1, 0x77 if i == len(secret) - 1 else 0, 2)
    for a in set(secret) | {0x11}:
        t[len(secret), a] = (len(secret), 0x77, 2)
    return Device(t)
