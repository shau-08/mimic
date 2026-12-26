"""Two-pass assembler for the Mimic engine."""
OPS = dict(nop=0, set=1, out=2, in_=3, wait=4, tsync=5, tick=6, ldx=7, ldy=8, jmp=9,
           pull=10, push=11, ldo=12, ldp=13, mov=14, halt=15)
CONDS = {"x--": 1, "y--": 2, "1": 3, "0": 4, "txempty": 5}
MOVS = {("osr", "isr"): 0, ("x", "isr"): 1, ("osr", "x"): 2, ("y", "isr"): 3, ("isr", "osr"): 5}

# model unit sub-operations of "mov"
MODEL = dict(sym=6, check=7, look=8, start=9, nextword=10, reply=11, t0=12, latch=13,
             waitcd=14, measlo=15, meashi=16)

def num(t): return int(t, 0)

def assemble(src):
    lines, labels = [], {}
    for raw in src.splitlines():
        line = raw.split(";")[0].strip()
        while ":" in line:
            label, line = line.split(":", 1)
            labels[label.strip()] = len(lines)
            line = line.strip()
        if not line:
            continue
        if line.startswith("ldp "):            # 16-bit period = two instructions
            v = num(line.split()[1])
            lines += [("ldp", [v & 255], 0), ("ldp", [v >> 8], 1)]
            continue
        delay = 0
        if "[" in line:
            line, d = line.split("[")
            delay = num(d.rstrip("] "))
        parts = line.replace(",", " ").split()
        lines.append((parts[0], parts[1:], delay))
    words = []
    for op, a, delay in lines:
        arg, f = 0, delay
        if not 0 <= f <= 15: raise ValueError("delay is 0..15")
        if op == "set":                        # set pin, 0|1|z  [od]
            pin, val = num(str(a[0])), a[1]
            arg = pin | (0x20 if val == "z" else int(val) << 3) | (0x10 if "od" in a else 0)
        elif op in ("out", "in"):              # out pin [od] [lsb]
            arg = num(a[0]) | (8 if "od" in a else 0) | (16 if "lsb" in a else 0)
            op = "in_" if op == "in" else op
        elif op == "wait":  arg = num(a[0]) | num(a[1]) << 3
        elif op == "tsync": arg = 1 if "half" in a else 0
        elif op in ("ldx", "ldy", "ldo"): arg = num(a[0])
        elif op == "ldp":   arg = a[0]
        elif op == "jmp":
            arg, f = labels[a[-1]], CONDS[a[0]] if len(a) == 2 else 0
        elif op == "call":  op, arg, f = "jmp", labels[a[0]], 15
        elif op == "ret":   op, arg = "mov", 4
        elif op == "mov":   arg = MOVS[a[0], a[1]]
        elif op == "m":     op, arg = "mov", MODEL[a[0]]
        if not 0 <= arg <= 255: raise ValueError(f"{op}: argument out of range")
        words.append(OPS[op] << 12 | f << 8 | arg)
    if len(words) > 64: raise ValueError(f"program is {len(words)} words, memory holds 64")
    return words

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m tools.asm program.mim")
    words = assemble(open(sys.argv[1]).read())
    print("\n".join(f"{i:02d}: {w:04x}" for i, w in enumerate(words)))
    print("load frame: 01 00 " + " ".join(f"{w >> 8:02x} {w & 255:02x}" for w in words))
