"""L* for Mealy machines, with W-method conformance testing as the equivalence oracle."""
from itertools import product

class Machine:
    def __init__(self, alphabet, trans, access):
        self.alphabet, self.trans, self.access = alphabet, trans, access  # trans[s][a]=(next,out)
    def __len__(self): return len(self.trans)
    def run(self, word):
        s, out = 0, []
        for a in word:
            s, o = self.trans[s][a]
            out.append(o)
        return tuple(out)

class Learner:
    def __init__(self, probe, alphabet, extra_states=2, max_states=64):
        self.p, self.A, self.k, self.max_states = probe, list(alphabet), extra_states, max_states
        self.S, self.E = [()], [(a,) for a in self.A]
        self.rounds = 0

    def row(self, s):
        return tuple(self.p.query(s + e)[len(s):] for e in self.E)

    def hypothesis(self):
        rows = {self.row(()): 0}
        access, trans, i = [()], [], 0
        while i < len(access):               # close the observation table
            s, edges = access[i], {}
            for a in self.A:
                r = self.row(s + (a,))
                if r not in rows:
                    if len(access) >= self.max_states:
                        raise RuntimeError("more states than the clone table holds")
                    rows[r] = len(access)
                    access.append(s + (a,))
                edges[a] = (rows[r], self.p.query(s + (a,))[-1])
            trans.append(edges)
            i += 1
        return Machine(self.A, trans, access)

    def counterexample(self, h):
        """W-method: finds any difference if the device has <= len(h)+k states."""
        for depth in range(self.k + 2):
            for u in h.access:
                for mid in product(self.A, repeat=depth):
                    for e in self.E:
                        w = u + mid + e
                        if self.p.query(w) != h.run(w):
                            return w
        return None

    def learn(self):
        while True:
            h = self.hypothesis()
            w = self.counterexample(h)
            if w is None:
                return h
            self.rounds += 1
            for i in range(len(w)):          # add every suffix of the counterexample
                if w[i:] not in self.E:
                    self.E.append(w[i:])

def difference(a, b):
    """Shortest command sequence on which two learned machines disagree."""
    seen, queue = {(0, 0)}, [(0, 0, ())]
    for x, y, word in queue:
        for c in a.alphabet:
            nx, ox = a.trans[x][c]
            ny, oy = b.trans[y][c]
            if ox != oy:
                return word + (c,), ox, oy
            if (nx, ny) not in seen:
                seen.add((nx, ny))
                queue.append((nx, ny, word + (c,)))
    return None
