"""remap.py: find retail 1.04 code in another build of Conviction_game.exe (or LeadD3DRender.dll ...).

Each input is a retail address plus the retail bytes there (hex, ?? = any byte). The pattern is
searched in the whole image of the target file; for each input it prints

  unique     one hit: new address, delta (new - retail), and the first instructions at the hit
  ambiguous  several hits (up to 8 shown, nearest-delta first): extend the pattern
  none       no hit

A pattern may start before the address it is for: put a '|' where the address is
("55 8B EC | 8B 45 08" = the address is the 4th byte). When the exact pattern has no hit, it is
retried "relaxed": rel32 of E8/E9/0F 8x and dwords that look like addresses in the retail image
(0x400000..0x1521000) are wildcarded, since those differ between builds. A relaxed hit says so.

usage:
  remap.py [--exe <file>] [--base <hex>] [-n <insns>] 0x7A186A="E8 ?? ?? ?? ?? 8B 4D 08" ...
  remap.py [--exe <file>] -f <list.txt>        lines "0xVA hex..." or "0xVA=hex...", # comments
  remap.py [--exe <file>] --src <mod.cpp> ...  every {0xVA, "hex", ...} and CheckBytes(0xVA, "hex")
  --exe defaults to %SCC_GAME_EXE%, else the Ubisoft Connect install.
  --base: address the image is shown at (default its ImageBase; e.g. 0 for DLL RVAs).
  --csv: one line per input (retail,status,new,delta,hits,relaxed), no disassembly.
Needs pefile and capstone.
"""
import os, re, sys, struct
import pefile, capstone

DEFAULT_EXE = (r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Splinter Cell Conviction"
               r"\src\system\Conviction_game.exe")
RETAIL_LO, RETAIL_HI = 0x400000, 0x400000 + 0x1121000  # retail exe image range


def parse_pattern(text):
    """'55 8B ?? | 45' -> (list of int or None, index of the address)."""
    toks, at = [], 0
    s = text.replace(",", " ")
    i = 0
    while i < len(s):
        c = s[i]
        if c in " \t":
            i += 1
        elif c == "|":
            at = len(toks)
            i += 1
        elif c == "?":
            toks.append(None)
            i += 2 if i + 1 < len(s) and s[i + 1] == "?" else 1
        else:
            toks.append(int(s[i:i + 2], 16))
            i += 2
    return toks, at


def relax(toks):
    """Wildcards rel32 operands of call/jmp/jcc and dwords that look like retail image addresses."""
    t = list(toks)
    n = len(t)
    for i in range(n):
        b = t[i]
        if b in (0xE8, 0xE9) and i + 4 < n:
            for k in range(1, 5):
                t[i + k] = None
        elif b == 0x0F and i + 5 < n and t[i + 1] is not None and 0x80 <= t[i + 1] <= 0x8F:
            for k in range(2, 6):
                t[i + k] = None
    for i in range(n - 3):
        if None in toks[i:i + 4]:
            continue
        v = struct.unpack("<I", bytes(toks[i:i + 4]))[0]
        if RETAIL_LO <= v < RETAIL_HI:
            for k in range(4):
                t[i + k] = None
    return t


def regex(toks):
    return re.compile(b"(?=" + b"".join(b"." if b is None else re.escape(bytes([b])) for b in toks) + b")", re.S)


def hexstr(toks):
    return " ".join("??" if b is None else "%02X" % b for b in toks)


def load_inputs(args):
    items = []  # (retailVA, pattern text, label)
    for a in args.items:
        m = re.match(r"\s*(0x[0-9A-Fa-f]+|[0-9A-Fa-f]+)\s*[=:]\s*(.+)$", a)
        if not m:
            sys.exit("bad input %r (want 0xVA=\"hex\")" % a)
        items.append((int(m.group(1), 16), m.group(2).strip().strip('"'), ""))
    for f in args.files:
        for line in open(f, encoding="utf-8", errors="replace"):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            m = re.match(r"(0x[0-9A-Fa-f]+|[0-9A-Fa-f]+)\s*[=:\s]\s*(.+)$", line)
            if m:
                items.append((int(m.group(1), 16), m.group(2).strip().strip('"'), ""))
    for f in args.srcs:
        src = open(f, encoding="utf-8", errors="replace").read()
        consts = dict((k, int(v, 16)) for k, v in re.findall(r"(?:constexpr|const)\s+(?:DWORD|uint32_t|uintptr_t)\s+(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", src))
        for va, hx, what in re.findall(r'\{\s*(0x[0-9A-Fa-f]+|\w+)\s*,\s*"([0-9A-Fa-f? ]+)"\s*(?:,\s*"([^"]*)")?', src):
            v = consts.get(va) if not va.startswith("0x") else int(va, 16)
            if v is not None and hx.strip():
                items.append((v, hx, what))
        for va, hx in re.findall(r'CheckBytes\(\s*(0x[0-9A-Fa-f]+|\w+)\s*,\s*"([0-9A-Fa-f? ]+)"', src):
            v = consts.get(va) if not va.startswith("0x") else int(va, 16)
            if v is not None:
                items.append((v, hx, "CheckBytes"))
    return items


def main():
    import argparse
    ap = argparse.ArgumentParser(description="find retail code in another build", add_help=True)
    ap.add_argument("--exe", default=os.environ.get("SCC_GAME_EXE", DEFAULT_EXE))
    ap.add_argument("--base", type=lambda s: int(s, 16), default=None)
    ap.add_argument("-n", type=int, default=6, help="instructions to disassemble at a hit")
    ap.add_argument("-f", dest="files", action="append", default=[])
    ap.add_argument("--src", dest="srcs", action="append", default=[])
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("items", nargs="*")
    args = ap.parse_args()
    items = load_inputs(args)
    if not items:
        ap.print_help()
        return 2

    pe = pefile.PE(args.exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase if args.base is None else args.base
    img = pe.get_memory_mapped_image()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    if not args.csv:
        print("target %s  TimeDateStamp %08X  SizeOfImage %X  shown at base %X" % (
            args.exe, pe.FILE_HEADER.TimeDateStamp, pe.OPTIONAL_HEADER.SizeOfImage, base))

    deltas = []
    results = []
    for va, text, what in items:
        toks, at = parse_pattern(text)
        hits, relaxed = [m.start() + base + at for m in regex(toks).finditer(img)], False
        if not hits:
            r = relax(toks)
            if r != toks:
                hits, relaxed = [m.start() + base + at for m in regex(r).finditer(img)], True
        results.append((va, text, what, toks, hits, relaxed))
        if len(hits) == 1:
            deltas.append(hits[0] - va)
    deltas.sort()
    median = deltas[len(deltas) // 2] if deltas else 0

    counts = {"unique": 0, "ambiguous": 0, "none": 0}
    for va, text, what, toks, hits, relaxed in results:
        status = "unique" if len(hits) == 1 else "none" if not hits else "ambiguous"
        counts[status] += 1
        if args.csv:
            new = hits[0] if len(hits) == 1 else 0
            print("0x%X,%s,0x%X,%s,%d,%d" % (va, status, new, ("%+#x" % (new - va)) if new else "", len(hits), relaxed))
            continue
        label = (" (%s)" % what) if what else ""
        print("\n0x%08X%s  %s" % (va, label, hexstr(toks)))
        if not hits:
            print("  none")
            continue
        tag = " RELAXED (rel32 / addresses wildcarded: check them)" if relaxed else ""
        if len(hits) > 1:
            hs = sorted(hits, key=lambda h: abs(h - va - median))
            print("  ambiguous: %d hits%s; nearest the median delta %+#x first:" % (len(hits), tag, median))
            for h in hs[:8]:
                print("    0x%08X  delta %+#x" % (h, h - va))
            continue
        h = hits[0]
        print("  unique 0x%08X  delta %+#x%s" % (h, h - va, tag))
        code = img[h - base:h - base + 16 * args.n]
        for k, ins in enumerate(md.disasm(code, h)):
            if k >= args.n:
                break
            print("    %08X  %-24s %s %s" % (ins.address, ins.bytes.hex(" ").upper(), ins.mnemonic, ins.op_str))
    if not args.csv:
        print("\n%d unique, %d ambiguous, %d none; median delta of unique hits %+#x" % (
            counts["unique"], counts["ambiguous"], counts["none"], median))
    return 0 if counts["ambiguous"] == 0 and counts["none"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
