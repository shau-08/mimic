"""Playback engine: serves a learned machine from a flat memory image.
Written separately from device.py so that clone == device is a real check.
Word = next_state[31:24] | reply[23:16] | busy_cycles[15:0]; address = state*|A| + symbol."""

def compile_image(m):
    words = []
    for s in range(len(m)):
        for a in m.alphabet:
            nxt, (reply, busy) = m.trans[s][a]
            assert nxt < 256 and reply < 256 and busy < 65536
            words.append(nxt << 24 | reply << 16 | busy)
    return list(m.alphabet), words

class Clone:
    def __init__(self, image):
        self.alpha, self.mem = image
        self.reset()

    def reset(self):
        self.state = self.inbits = self.count = self.hold = 0
        self.out = self.next_out = 0
        self.prev = (1, 0)

    def tick(self, cs, sck, mosi):
        pcs, psck = self.prev
        self.prev = (cs, sck)
        ended = False
        if pcs and not cs:
            self.inbits, self.count, self.out = 0, 0, self.next_out
        elif not cs:
            if sck and not psck:
                self.inbits = (self.inbits * 2 + mosi) % 256
                self.count += 1
            elif psck and not sck:
                self.out = (self.out * 2) % 256
        elif not pcs and self.count == 8 and self.inbits:
            ended = True
            if self.inbits in self.alpha:
                w = self.mem[self.state * len(self.alpha) + self.alpha.index(self.inbits)]
                self.state, self.next_out, self.hold = w >> 24, (w >> 16) & 255, w & 0xFFFF
            else:                      # outside the learned alphabet: say so, don't guess
                self.next_out, self.hold = 0xFF, 2
        if not ended and self.hold:
            self.hold -= 1
        return self.out >> 7, 1 if self.hold == 0 else 0
