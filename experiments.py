import random, time
from mimic.device import *
from mimic.probe import Probe
from mimic.learn import Learner, difference
from mimic.clone import compile_image, Clone

CLK = 50e6

def learn(dev, alphabet, k=2):
    p = Probe(dev)
    return Learner(p, alphabet, k).learn(), p

def compare(dev, clone, alphabet, trials, length, seed=1):
    r, a, b = random.Random(seed), Probe(dev), Probe(clone)
    bad = 0
    for _ in range(trials):
        w = [r.choice(alphabet) for _ in range(length)]
        dev.reset(); clone.reset()
        bad += any(a.command(c) != b.command(c) for c in w)
    return bad

print("== 1. Flash-like part: learn, clone, compare over pins")
m, p = learn(flash_like(), ALPHABET)
img = compile_image(m)
print(f"states={len(m)} queries={p.queries} wire_time={p.cycles/CLK*1e3:.1f} ms @50MHz  table={len(img[1])} words")
print("mismatching sessions:", compare(flash_like(), Clone(img), ALPHABET, 2000, 40), "of 2000")

print("\n== 2. 'Compatible' second part: where does it differ?")
m2, _ = learn(flash_like(quirk=True), ALPHABET)
word, x, y = difference(m, m2)
names = {ID:"ID",UNLOCK1:"UNLOCK1",UNLOCK2:"UNLOCK2",ERASE:"ERASE",STATUS:"STATUS",LOCK:"LOCK"}
print(" -> ".join(names[c] for c in word), f"| original (reply,busy)={x}  other={y}")
for name, dev_q in (("original", False), ("other", True)):
    pr = Probe(flash_like(quirk=dev_q)); pr.dev.reset()
    print(f"   replayed on {name}: {pr.query(word)[-1]}")

print("\n== 3. Random devices, 6 commands, tester allows k=2 extra states")
for n in (4, 8, 16, 32):
    ok = 0; q = []; t = []; sizes = []
    for seed in range(20):
        al = ALPHABET
        d = random_device(n, al, 1000*n+seed)
        m, p = learn(d, al)
        ok += compare(random_device(n, al, 1000*n+seed), Clone(compile_image(m)), al, 200, 50) == 0
        q.append(p.queries); t.append(p.cycles/CLK); sizes.append(len(m))
    print(f"hidden states<={n:2d}: exact clones {ok}/20  learned<={max(sizes):2d} states  median queries={sorted(q)[10]:6d}  worst wire time={max(t):.2f} s")

print("\n== 4. Known failure: a combination lock (hidden depth)")
for length in (2, 3, 4, 6):
    secret = [0x21, 0x43, 0x65, 0x87, 0xA9, 0xCB][:length]
    al = sorted(secret)
    m, p = learn(lock_device(secret), al)
    print(f"secret length {length}: learned {len(m)} states, truth {length+1} -> {'found' if len(m)==length+1 else 'MISSED'}")
