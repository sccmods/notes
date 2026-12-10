"""addrmap.py: every retail 1.04 -> Ubisoft Connect 2015 exe address the mods use, checked against the Ubisoft exe.

Reads the mod sources (mods\\<Mod>\\src\\*, plus the hub's common\\scc.h) and collects each pair the code
gives for the two builds of Conviction_game.exe:

  scc::VA(retail, ubi) / VA(...)          anywhere (named by the variable it initialises)
  struct tables with a Ubisoft column     fields va/retail + ubi/ubiVa, X + ubiX, DWORD x[2], &SYMBOL + off,
                                          hex / ubiHex / hexUbi / ubi (string) columns, Pick(r, u) /
                                          "cond ? ubi : retail" byte strings
  Retail / Ubi twins                      kFooRetail / kFooUbi, kRetail / kUbi, Foo / FooUbi (tables, arrays,
                                          naked asm functions): zipped in order
  if (GameBuild() == BUILD_UBI2015) ...   CheckBytes(addr, hex) calls of the Ubisoft branch zipped with the
                                          retail branch that follows
  re-assigned defaults                    DWORD X = retail; ... X = ubi; (also kTable[0].field = ubi)
  vtable slot checks                      {vt, slot, expected} rows and VtHolds(VT, slot, FN)
  derived                                 operands that differ inside a row's retail / Ubisoft bytes (globals,
                                          vtables, strings, call targets), read from the Ubisoft exe
  DesyncFix                               the generated x87 / CRT site tables of both builds, zipped by index

Every Ubisoft value is then checked in the Ubisoft exe: section, the mod's bytes at the address (and how often
that pattern occurs in .text), RTTI class of vtables (nokill-re/vtmap.py), import name of IAT slots, string
contents, function-start evidence (padding / ret before it, call or pointer xrefs), call targets, complete
caller sets (CALLER_SETS), same-delta neighbours, DesyncFix's table bytes, and the hand checks in HAND. The
retail column is what the mods say; there is no retail exe to check it against. A literal in the exe range
that no rule pairs for that mod is listed (CONSTANTS = plain numbers).

Writes <out>\\ubi2015-addresses.tsv (all rows, DesyncFix included) and <out>\\ubi2015-addresses.md.

usage: py -I scripts\\port\\addrmap.py [--mods <dir>] [--hub <dir>] [--exe <Conviction_game.exe>] [--out <dir>]
  defaults: mods = <notes>\\..\\mods, hub = <notes>\\.., exe = %SCC_GAME_EXE% else the Ubisoft Connect install,
  out = <notes>. Needs pefile and capstone.
"""
import argparse, bisect, collections, os, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT_EXE = (r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Splinter Cell Conviction"
               r"\src\system\Conviction_game.exe")
RETAIL_HI = 0x400000 + 0x1121000
UBI_HI = 0x400000 + 0x1122000
# Files whose literals are not exe addresses (checked by hand).
NOT_ADDRESSES = {
    ("NonLethal", "segregate_table.h"): "animations\\movemgr.bin offsets (same file in both builds)",
}
# Checked by hand (Ubisoft address -> what was checked). Appended to the row's verified-how; a level given
# here replaces the automatic one.
HAND = {
    0x40C7B3: ("strong", "narrow FString(const char*): cmp byte [edi] / Realloc(len+1, 1)"),
    0x40CA79: ("strong", "wide FString(const wchar_t*): cmp word [edi] / Realloc(len+1, 2); the two ctors swapped "
                         "order (retail W 0x40C356 < A 0x40C571)"),
    # globals
    0x141F9BC: ("strong", "written by mov [0x141F9BC], esi (this) at 0x5517B4, in the match-manager code right after "
                          "verified 0x5515E4 / 0x55176D"),
    0x13C7728: ("strong", "only code ref: the formatter 0x4444D4 (into it, 0x1000 chars); its 11 callers in the object "
                          "loader pass the ConfigNotFound / PackageNotFound / ObjectNotFound / PackageResolveFailed "
                          "messages"),
    0x13A20A4: ("strong", "stored by the instruction after GConfig's store in both config inits (0x44333E -> 0x443378, "
                          "0x445E0C -> 0x445E36), same vf+0x4C / +0x5C calls on it"),
    0x1266F7C: ("strong", "pushed as CreateFileReader's FOutputDevice* argument (vf+0x10 at 0x41484A; in verified "
                          "kReopenSigs 0x43BD65+0x23)"),
    0x1395FF0: ("strong", "static init 0xEB6CCB stores 0x42C7C4() there: the static object 0x1396010 built by 0x417261, "
                          "which sets vtable 0xF3D60C (RTTI FFileManagerWindows)"),
    0x148D574: ("strong", "verified SEQSequence::Start 0xAD1F31 reads [0x148D574][id*4] at 0xAD20D5 (id = object +0x44)"),
    0x1283400: ("strong", "float -15.0; its only code ref (0x82522D) stores it as gravity z (x = y = 0) after the "
                          "hkpWorldCinfo ctor call in 0x82520A"),
    0x12670D8: ("strong", "verified UGameEngine::Tick 0x79F601 writes it: mov [..], 1 at 0x79FBA3, add [..], edi at "
                          "0x7A0238"),
    0x1431EE0: ("strong", "BYTE[2]: set 1 / 0 at 0x8F24C1 / 0x8F26B9, tested at 0x8F159D / 0x8F1AE8, in the pad code of "
                          "verified FN_AssignPad / FN_ReadInput; G_PadDevice - 0x10 as in retail"),
    0x1431EF0: ("strong", "indexed [i*4+0x1431EF0] in verified FN_AssignPad 0x8F0474 (+0x23, +0xE6, +0x105)"),
    0x1431EFC: ("strong", "indexed in verified FN_Rumble 0x8F0330+0x58 and FN_ReadInput 0x8F1097+0xDD; G_PadDevice + 0xC "
                          "as in retail"),
    0x142A288: ("strong", "first instruction of verified FN_IsMultiMon 0x787B67 (mov ecx, [0x142A288]), again at +0x20, "
                          "+0x42"),
    0x141EC00: ("strong", "memset(0x141EC00, 0, 0x38 = sizeof D3DPRESENT_PARAMETERS) at 0x46F155, before verified present "
                          "0x46F2BD; ppInterval 0x141EC28 = +0x28 as in retail"),
    0x11448C8: ("strong", "float 0.001; SIG_Wait's fld operand, and SIG_Wait matches exactly twice, at verified "
                          "SITE_WaitPeer / SITE_WaitStep - 10"),
    # code
    0xE87F71: ("strong", "call [0xF29AC0] = WS2_32!sendto; 0x94 after VA_Recv (call [0xF29ABC] = recvfrom) as in retail"),
    0x58ABFB: ("strong", "the pattern's other hit 0x58A990 is the same timer in the function before it (0x58A959, a "
                         "start after ret = retail 0x58A43F + 0x51A); this one is in 0x58AB0A; delta +0x51A like "
                         "verified FIG_INSULT timer 0x58A81B"),
    0xD835FB: ("strong", "the push of \"Ingame\\HUD_SplitScreen.swf\" also occurs at 0xD93852 (another loader); only "
                         "this one is 0x44 before the HUD_SplitScreen2 push, as in retail (0xD838D1 / 0xD83915)"),
    0xD8363F: ("strong", "the push of \"Ingame\\HUD_SplitScreen2.swf\" also occurs at 0xD938A1 (0x4F after the other "
                         "loader's first push); this one is 0x44 after HudPath1, as in retail"),
    # vtables
    0x115B2E8: ("strong", "slot +0xC holds verified FN_ApplyPanner 0xBA6890"),
}
# Complete caller sets: every instruction of one shape in .text, listed for both builds. The rows of these
# calls (call address, or return address = call + len) are strong when the Ubisoft exe has exactly as many such
# calls as the retail list and the two sorted lists zip to the rows' pairs. retail = None: the retail list is the
# rows' own (the mod lists every call).
CALLER_SETS = [
    {"what": "direct call to Broadcast 0x586684", "call": 0x586684, "len": 5, "retail": None},
    {"what": "call [reg+0x730] (pawn IsNonLethalTarget)", "re": rb"\xFF[\x90-\x93\x95-\x97]\x30\x07\x00\x00", "len": 6,
     # non-lethal.md: every caller of +0x730 in retail 1.04
     "retail": [0x4BF53A, 0x4BF56B, 0x53EAD0, 0x54282F, 0x703F3C, 0x704587, 0x73F2F1, 0x755AD1, 0x7566E1, 0x75BC09,
                0x7772D2]},
]
# Exe-range literals that are plain numbers, not addresses (whitelisted by value).
CONSTANTS = {
    16777619: "FNV-1a 32-bit prime 0x01000193",
    4977011: "size of animations\\movemgr.bin (same in both builds)",
    10000000: "100 ns FILETIME ticks per second",
}
DESYNC_TABLES = ("x87_sites.h", "x87_sites_ubi2015.h", "crt_sites.h", "crt_sites_ubi2015.h")

# ------------------------------------------------------------------------------------------------
# tokenizer

TOKRE = re.compile(r"""(?P<nl>\n)|(?P<ws>[ \t\r\f\v]+)|(?P<lc>//[^\n]*)|(?P<bc>/\*.*?\*/)
 |(?P<str>(?:u8|L|u|U)?"(?:\\.|[^"\\\n])*")|(?P<chr>'(?:\\.|[^'\\\n])*')
 |(?P<num>0[xX][0-9A-Fa-f]+[uUlL]*|\d[\d.]*(?:[eE][-+]?\d+)?[fFuUlL]*)|(?P<id>[A-Za-z_]\w*)
 |(?P<p>::|->|&&|\|\||<<=|>>=|[-+*/%&|^!=<>]=|<<|>>|\+\+|--|[^\s])""", re.S | re.X)


class Tok:
    __slots__ = ("k", "v", "line", "num")

    def __init__(self, k, v, line):
        self.k, self.v, self.line, self.num = k, v, line, None

    def __repr__(self):
        return f"{self.k}:{self.v}@{self.line}"


def tokenize(text):
    toks, comments = [], collections.defaultdict(list)
    line, bol, pos = 1, True, 0
    while pos < len(text):
        if bol:
            m = re.match(r"[ \t]*#(?:[^\n\\]|\\.)*", text[pos:], re.S)
            if m:
                line += m.group().count("\n")
                pos += m.end()
                continue
        m = TOKRE.match(text, pos)
        k = m.lastgroup
        v = m.group()
        pos = m.end()
        if k == "nl":
            line += 1
            bol = True
            continue
        if k == "ws":
            continue
        bol = False
        if k == "lc":
            comments[line].append(v[2:].strip())
            continue
        if k == "bc":
            line += v.count("\n")
            continue
        if k == "str":
            s = bytes(v[v.index('"') + 1:-1], "latin1", "replace").decode("unicode_escape", "replace")
            if toks and toks[-1].k == "str":
                toks[-1].v += s
                continue
            v = s
        t = Tok(k, v, line)
        if k == "num":
            ishex = v[:2] in ("0x", "0X")
            n = v.rstrip("uUlL") if ishex else v.rstrip("uUlLfF")
            try:
                t.num = int(n, 16) if ishex else (int(n) if n.isdigit() else None)
            except ValueError:
                t.num = None
        toks.append(t)
    return toks, comments


HEXPAT = re.compile(r"^\s*(?:[0-9A-Fa-f]{2}|\?\??)(?:\s+(?:[0-9A-Fa-f]{2}|\?\??))*\s*$")


def is_hex(s):
    return isinstance(s, str) and bool(HEXPAT.match(s))


def parse_pat(s):
    return [None if t.startswith("?") else int(t, 16) for t in s.split()]


# ------------------------------------------------------------------------------------------------
# source model


class Node:
    """Brace initializer: kind 'list' (items) or 'expr' (toks); i0/i1 token range."""

    def __init__(self, kind, i0, i1, items=None, toks=None):
        self.kind, self.i0, self.i1, self.items, self.toks = kind, i0, i1, items, toks


class Field:
    def __init__(self, name, typ, arr, note=""):
        self.name, self.typ, self.arr, self.note = name, typ, arr, note

    @property
    def is_str(self):
        return "char" in self.typ and "*" in self.typ

    @property
    def is_addr(self):
        return any(w in self.typ for w in ("DWORD", "uint32_t", "UINT32", "uintptr_t", "ULONG")) and "*" not in self.typ


class Src:
    def __init__(self, mod, path, text):
        self.mod, self.path, self.file = mod, path, os.path.basename(path)
        self.toks, self.comments = tokenize(text)
        self.lines = text.split("\n")
        self.consumed = set()  # token indices of numbers some rule used
        self._match()
        self._structs()
        self._vars()

    # brace / paren matching and brace kinds
    def _match(self):
        T = self.toks
        self.match, self.kind = {}, {}
        stack = []
        for i, t in enumerate(T):
            if t.k != "p":
                continue
            if t.v in "({[":
                stack.append(i)
            elif t.v in ")}]":
                if stack:
                    j = stack.pop()
                    self.match[j], self.match[i] = i, j
        self.infunc = [False] * len(T)
        self.ininit = [False] * len(T)
        kstack = []
        for i, t in enumerate(T):
            if t.k == "p" and t.v == "{":
                k = self._brace_kind(i, kstack)
                self.kind[i] = k
                kstack.append(k)
            elif t.k == "p" and t.v == "}":
                if kstack:
                    kstack.pop()
            self.infunc[i] = "func" in kstack
            self.ininit[i] = "init" in kstack

    def _brace_kind(self, i, kstack):
        T = self.toks
        p = T[i - 1] if i else None
        pp = T[i - 2] if i > 1 else None
        if kstack and kstack[-1] == "init":
            return "init"
        if p is None:
            return "ns"
        if p.v == "namespace" or (pp is not None and pp.v == "namespace"):
            return "ns"
        if p.k == "str" and pp is not None and pp.v == "extern":
            return "ns"
        j = i - 1
        while j >= 0 and T[j].k in ("id", "p") and T[j].v not in (";", "{", "}", ")", "="):
            j -= 1
        if j >= 0 and T[j].v in ("struct", "class", "union", "enum"):
            return "struct"
        for jj in range(max(0, i - 6), i):
            if T[jj].v in ("struct", "class", "union", "enum") and all(x.v != ";" for x in T[jj:i]):
                return "struct"
        if p.v in ("=", ",", "(", "return", "{") or (p.v == "]" and False):
            return "init"
        if p.v in (")", "const", "noexcept", "override", "else", "do", "try", "__try", "__asm", "__finally"):
            return "block" if "func" in kstack else "func"
        if p.v == "]":  # T x[] {..}
            return "init"
        if p.k == "id":  # T x{..} / lambda-less
            return "init" if "func" not in kstack else "block"
        return "block"

    def _structs(self):
        T = self.toks
        self.structs = {}
        for i, t in enumerate(T):
            if t.v == "struct" and i + 2 < len(T) and T[i + 1].k == "id" and T[i + 2].v in ("{", ":"):
                j = i + 2
                while T[j].v != "{":
                    j += 1
                end = self.match.get(j)
                if end is None:
                    continue
                self.structs[T[i + 1].v] = self._fields(j + 1, end)

    def _fields(self, a, b):
        T = self.toks
        fields, i = [], a
        while i < b:
            j = i
            depth = 0
            while j < b and not (T[j].v == ";" and depth == 0):
                if T[j].v in "({[":
                    depth += 1
                elif T[j].v in ")}]":
                    depth -= 1
                j += 1
            mem = T[i:j]
            i = j + 1
            if not mem or any(x.v == "(" for x in mem) or mem[0].v in ("struct", "enum", "using", "typedef", "static"):
                if mem and mem[0].v in ("struct", "enum"):
                    # skip nested definitions
                    pass
                continue
            # cut default initializers
            parts, cur, depth = [], [], 0
            for x in mem:
                if x.v in "{[(":
                    depth += 1
                elif x.v in "}])":
                    depth -= 1
                if x.v == "," and depth == 0:
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(x)
            parts.append(cur)
            base = None
            for n, part in enumerate(parts):
                if any(x.v == "=" for x in part):
                    part = part[:[x.v for x in part].index("=")]
                arr = None
                if part and part[-1].v == "]":
                    k = len(part) - 1
                    while part[k].v != "[":
                        k -= 1
                    arr = part[k + 1].num if k + 1 < len(part) - 1 else 0
                    part = part[:k]
                if not part or part[-1].k != "id":
                    continue
                name = part[-1].v
                if n == 0 or base is None:
                    base = " ".join(x.v for x in part[:-1] if x.v != "*")
                    typ = " ".join(x.v for x in part[:-1])
                else:
                    typ = base + (" *" if any(x.v == "*" for x in part) else "")
                fields.append(Field(name, typ, arr, self.comment(part[-1].line)))
        return fields

    def parse_list(self, i):
        """T[i] == '{' -> Node"""
        T = self.toks
        end = self.match[i]
        items, j = [], i + 1
        while j < end:
            k, depth = j, 0
            while k < end and not (T[k].v == "," and depth == 0):
                if T[k].v in "({[":
                    depth += 1
                elif T[k].v in ")}]":
                    depth -= 1
                k += 1
            if k > j:
                if T[j].v == "{" and self.match.get(j) == k - 1:
                    items.append(self.parse_list(j))
                else:
                    items.append(Node("expr", j, k, toks=T[j:k]))
            j = k + 1
        return Node("list", i, end, items=items)

    def _vars(self):
        """name -> (type, isarray, Node or expr Node, decl token index, in function)"""
        T = self.toks
        self.vars = {}
        self.assigns = {}
        self.funcs = {}
        for i, t in enumerate(T):
            if t.v == "=" and i > 0 and not self.ininit[i]:
                j = i - 1
                isarr = False
                if T[j].v == "]":
                    j = self.match.get(j, j) - 1
                    isarr = True
                if j < 0 or T[j].k != "id":
                    continue
                name = T[j].v
                typ = T[j - 1].v if j > 0 else ""
                k = j - 1
                while k >= 0 and T[k].v == "*":
                    k -= 1
                typ = T[k].v if k >= 0 else ""
                if T[k].v == ",":  # second declarator: find the statement's type
                    q = k
                    while q >= 0 and T[q].v not in (";", "{", "}"):
                        q -= 1
                    m = q + 1
                    while m < k and T[m].v in ("static", "const", "constexpr", "volatile", "inline"):
                        m += 1
                    typ = T[m].v
                if T[i + 1].v == "{":
                    node = self.parse_list(i + 1)
                else:
                    k2, depth = i + 1, 0
                    while k2 < len(T) and not (T[k2].v in (";", ",") and depth == 0) and not (T[k2].v == ")" and depth == 0):
                        if T[k2].v in "({[":
                            depth += 1
                        elif T[k2].v in ")}]":
                            depth -= 1
                        k2 += 1
                    node = Node("expr", i + 1, k2, toks=T[i + 1:k2])
                decl = k >= 0 and (T[k].k == "id" and T[k].v not in ("return",)) or (k >= 0 and T[k].v == ",")
                self.assigns.setdefault(name, []).append(node)
                if name not in self.vars or not self.vars[name]["decl"]:
                    self.vars.setdefault(name, {"type": typ, "arr": isarr, "node": node, "i": j,
                                                "func": self.infunc[i], "decl": decl})
            if t.v == "{" and self.kind.get(i) == "func":
                # name( ... ) [const] {
                j = i - 1
                while j >= 0 and T[j].v != ")":
                    j -= 1
                o = self.match.get(j)
                if o is not None and o > 0 and T[o - 1].k == "id":
                    self.funcs.setdefault(T[o - 1].v, (i, self.match.get(i, i)))

    def comment(self, l0, l1=None):
        out = []
        for ln in range(l0, (l1 or l0) + 1):
            out += self.comments.get(ln, [])
        return " ".join(out)

    def line_text(self, ln):
        return self.lines[ln - 1].strip() if 0 < ln <= len(self.lines) else ""


# ------------------------------------------------------------------------------------------------
# collection

Entry = collections.namedtuple("Entry", "r u name comment mod file line rule hr hu hint")


class Collector:
    def __init__(self):
        self.entries = []
        self.slot_checks = []  # (vt_r, vt_u, slot, fn_r, fn_u, mod, file, line)
        self.hexonly = []  # (hr, hu, name, mod, file, line)
        self.retail_pats = {}  # (mod, retail address) -> bytes the mod checks on both builds

    def add(self, src, r, u, name, line, rule, hr=None, hu=None, hint=None, comment=None):
        if r is None or u is None or not r:
            return
        if comment is None:
            comment = src.comment(line)
        self.entries.append(Entry(r, u, name or "", comment or "", src.mod, src.file, line, rule, hr, hu, hint))


def ev(src, toks):
    """Evaluate an expression token list to a tagged value."""
    vs = [t.v for t in toks]
    n = len(toks)
    # strip a leading scc::
    if n >= 2 and vs[0] == "scc" and vs[1] == "::":
        toks, vs, n = toks[2:], vs[2:], n - 2
    if n >= 6 and vs[0] == "VA" and vs[1] == "(" and toks[2].k == "num" and vs[3] == "," and toks[4].k == "num" and vs[5] == ")":
        off = 0
        if n == 8 and vs[6] in "+-" and toks[7].num is not None:
            off = toks[7].num * (1 if vs[6] == "+" else -1)
        elif n != 6:
            return ("expr", toks)
        return ("pair", toks[2].num + off, toks[4].num + off, (2, 4))
    if n == 1:
        t = toks[0]
        if t.k == "num":
            return ("num", t.num)
        if t.k == "str":
            return ("str", t.v)
        if t.v in ("nullptr", "NULL"):
            return ("null",)
        if t.k == "id":
            return ("id", t.v)
    if n == 2 and vs[0] == "&" and toks[1].k == "id":
        return ("id", toks[1].v)
    if n == 3 and toks[0].k == "id" and vs[1] in (".", "->") and toks[2].k == "id":
        return ("field", toks[0].v, toks[2].v)
    if n == 5 and toks[0].k == "id" and vs[1] in (".", "->") and toks[2].k == "id" and vs[3] in "+-" \
            and toks[4].num is not None:
        return ("fieldoff", toks[0].v, toks[2].v, toks[4].num * (1 if vs[3] == "+" else -1))
    if n == 3 and toks[0].k == "id" and vs[1] in "+-" and toks[2].num is not None:
        return ("idoff", toks[0].v, toks[2].num * (1 if vs[1] == "+" else -1))
    if n == 6 and vs[0] in ("Pick", "ByBuild") and vs[1] == "(" and toks[2].k == "str" and toks[4].k == "str":
        return ("hexpair", toks[2].v, toks[4].v)
    if "?" in vs:
        q = vs.index("?")
        if q + 3 < n + 1 and ":" in vs[q:]:
            c = vs.index(":", q)
            a, b = toks[q + 1:c], toks[c + 1:]
            cond = " ".join(vs[:q])
            if len(a) == 1 and len(b) == 1 and a[0].k == "str" and b[0].k == "str":
                if ("BUILD_RETAIL" in cond and "==" in cond) or re.fullmatch(r"kRetail|isRetail|retail", cond.strip()):
                    return ("hexpair", a[0].v, b[0].v)
                if re.search(r"\bubi\b|kUbi|BUILD_UBI2015", cond) and "!=" not in cond:
                    return ("hexpair", b[0].v, a[0].v)
    return ("expr", toks)


class Ctx:
    def __init__(self, src, col):
        self.src, self.col = src, col
        self.named = {}  # name -> (r, u)
        self.fieldpairs = {}  # field of a retail / Ubisoft twin struct -> (r, u)
        self.fieldhex = {}  # string field of a twin struct -> (retail hex, Ubisoft hex)
        for name, v in src.vars.items():
            p = self.pair_of_node(v["node"], v["type"])
            if p:
                self.named[name] = p
        for name, nodes in src.assigns.items():
            if name in self.named:
                continue
            ps = {p for p in (self.pair_of_node(n) for n in nodes if n.kind == "expr") if p}
            if len(ps) == 1:
                self.named[name] = ps.pop()

    def pair_of_node(self, node, typ=None):
        if node.kind == "expr":
            val = ev(self.src, node.toks)
            if val[0] == "pair":
                return val[1], val[2]
            return None
        st = self.src.structs.get(typ)
        if st and len(node.items) >= 2 and len(st) >= 2:
            a, b = st[0].name.lower(), st[1].name.lower()
            if a in ("retail", "va") and b in ("ubi", "ubiva"):
                x, y = [ev(self.src, it.toks) if it.kind == "expr" else ("x",) for it in node.items[:2]]
                if x[0] == "num" and y[0] == "num":
                    self.src.consumed.update((node.items[0].i0, node.items[1].i0))
                    return x[1], y[1]
        return None

    def resolve(self, val):
        if val[0] == "pair":
            return val[1], val[2]
        if val[0] == "id" and val[1] in self.named:
            return self.named[val[1]]
        if val[0] == "idoff" and val[1] in self.named:
            r, u = self.named[val[1]]
            return r + val[2], u + val[2]
        if val[0] == "field" and val[2] in self.fieldpairs:
            return self.fieldpairs[val[2]]
        if val[0] == "fieldoff" and val[2] in self.fieldpairs:
            r, u = self.fieldpairs[val[2]]
            return r + val[3], u + val[3]
        return None


def name_hint(name):
    n = name or ""
    if re.match(r"(IAT_|kIat|Iat)", n):
        return "import slot"
    if re.match(r"(VT_|kVt|vt[A-Z_]|VT[A-Z])|.*Vtbl$|.*Vts?$", n):
        return "vtable"
    if re.match(r".*Markers(Begin|End)$", n):
        return "constant"
    if re.match(r"(FN_|kFn|kVa.*Fn$|.*Fn$|kUpdateFn|VA_Get)", n):
        return "function"
    if re.match(r"(CALL_|kCall|.*Call$|.*Calls)", n):
        return "call site"
    if re.match(r"(SITE_|SIG_|kSite|.*Site$|g_pad|.*Anchor|.*Ret$|.*Cont$)", n):
        return "patch site"
    if re.match(r"(G_|VA_G|g_p[A-Z]|kUseSse2|VA_Lin|VA_Net)", n):
        return "global"
    if re.match(r"(STR_|.*Str$)", n):
        return "string"
    return None


def collect_src(src, col):
    T = src.toks
    cx = Ctx(src, col)

    # 1. VA(r, u) anywhere
    for i in range(len(T) - 5):
        if T[i].v == "VA" and T[i + 1].v == "(" and T[i + 2].k == "num" and T[i + 3].v == "," and T[i + 4].k == "num" \
                and T[i + 5].v == ")":
            r, u = T[i + 2].num, T[i + 4].num
            src.consumed.update((i + 2, i + 4))
            j = i - 1
            if j >= 1 and T[j].v == "::":
                j -= 2
            name = ""
            if j >= 1 and T[j].v == "=" and T[j - 1].k == "id":
                name = T[j - 1].v
            elif j >= 0 and T[j].v in ("(", ","):
                # argument of a call: name the call
                d, q = 0, j
                while q >= 0:
                    if T[q].v == ")":
                        d += 1
                    elif T[q].v == "(":
                        if d == 0:
                            break
                        d -= 1
                    q -= 1
                if q > 0 and T[q - 1].k == "id" and T[q - 1].v not in ("if", "while"):
                    name = T[q - 1].v + "()"
            col.add(src, r, u, name, T[i].line, "VA", hint=name_hint(name))

    # 2. initializers
    for vname, v in src.vars.items():
        node = v["node"]
        if node.kind != "list":
            continue
        st = src.structs.get(v["type"])
        rows = node.items if (v["arr"] or (not st and node.items and all(x.kind == "list" for x in node.items))) else [node]
        for row in rows:
            if row.kind != "list":
                continue
            if st:
                struct_row(cx, st, row, vname)
            else:
                generic_rows(cx, row, vname)

    # 3. twins, re-assigned defaults
    twins(cx)
    reassign(cx)
    # 4. if (BUILD_UBI2015) CheckBytes zip, CheckBytes(x, hexpair)
    branch_checks(cx)
    checkbytes_calls(cx)
    # 6. VtHolds(VT, slot, FN)
    for i in range(len(T) - 7):
        if T[i].k == "id" and re.search(r"Vt|Slot|Holds", T[i].v) and T[i + 1].v == "(" and T[i + 3].v == "," \
                and T[i + 4].k == "num" and T[i + 5].v == "," and T[i + 7].v == ")":
            vt = cx.resolve(ev(src, [T[i + 2]]))
            fn = cx.resolve(ev(src, [T[i + 6]]))
            if vt and fn:
                col.slot_checks.append((vt[0], vt[1], T[i + 4].num, fn[0], fn[1], src.mod, src.file, T[i].line))
                src.consumed.add(i + 4)
        # SlotIs(SLOT_ADDRESS, FN): the slot's own address
        elif T[i].k == "id" and re.search(r"Slot|Holds", T[i].v) and T[i + 1].v == "(" and T[i + 2].k == "id" \
                and T[i + 3].v == "," and T[i + 4].k == "id" and T[i + 5].v == ")":
            vt = cx.resolve(ev(src, [T[i + 2]]))
            fn = cx.resolve(ev(src, [T[i + 4]]))
            if vt and fn:
                col.slot_checks.append((vt[0], vt[1], 0, fn[0], fn[1], src.mod, src.file, T[i].line))
    # scanned patterns: short kFooBytes[] = {.., -1 = any} next to a Known kFooSite = {retail, ubi}
    for vname, v in src.vars.items():
        m = re.match(r"k(\w+)Bytes$", vname)
        if not m or v["type"] != "short" or v["node"].kind != "list":
            continue
        bs = [ev(src, it.toks) if it.kind == "expr" else ("x",) for it in v["node"].items]
        if not bs or any(b[0] != "num" and not (b[0] == "expr" and [t.v for t in b[1]] == ["-", "1"]) for b in bs):
            continue
        hexs = " ".join("??" if b[0] == "expr" else "%02X" % b[1] for b in bs)
        site = cx.named.get(f"k{m.group(1)}Site")
        if site:
            cx.col.retail_pats[(src.mod, site[0])] = hexs
            for it in v["node"].items:
                src.consumed.add(it.i0)
    # hex pairs not tied to an address (const char* X = cond ? "ubi" : "retail")
    for vname, v in src.vars.items():
        if v["node"].kind == "expr":
            val = ev(src, v["node"].toks)
            if val[0] == "hexpair" and is_hex(val[1]) and is_hex(val[2]):
                col.hexonly.append((val[1], val[2], vname, src.mod, src.file, T[v["i"]].line))


def hex_fields(st, fname):
    """(retail-or-common hex field, ubi hex field) names for address field fname."""
    names = {f.name.lower(): f.name for f in st if f.is_str or (f.arr is not None and "BYTE" in f.typ)}
    base = fname.lower()
    cands = [base + "hex", base + "sig"]
    if base.endswith("va"):
        cands.append(base[:-2])
    if base in ("va", "retail", "at", "call", "addr", "site", "fn", "rva"):
        cands += ["hex", "sig", "orig", "bytes", "anchor"]
    h = next((names[c] for c in cands if c in names), None)
    ucands = ["ubi" + base + "hex", "ubi" + base[:-2] if base.endswith("va") else "-", "ubihex", "hexubi", "ubi"]
    if base not in ("va", "retail", "at", "call", "addr", "site", "fn", "rva"):
        ucands = ["ubi" + base + "hex", "ubi" + (base[:-2] if base.endswith("va") else base)]
    uh = next((names[c] for c in ucands if c in names), None)
    return h, uh


def struct_row(cx, st, row, vname):
    src = cx.src
    T = src.toks
    vals = {}
    for f, it in zip(st, row.items):
        if it.kind == "list":
            vals[f.name] = ("list", it)
        else:
            vals[f.name] = ev(src, it.toks)
            vals[f.name] = vals[f.name] + (it,) if vals[f.name][0] in ("num",) else vals[f.name]
    if any(v[0] == "list" for v in vals.values()):
        # nested known structs
        for f, it in zip(st, row.items):
            sub = src.structs.get(f.typ.split()[-1]) if f.typ else None
            if it.kind == "list" and sub:
                struct_row(cx, sub, it, vname)
    l0, l1 = T[row.i0].line, T[row.i1].line
    what = None
    for f in st:
        v = vals.get(f.name)
        if v and v[0] == "str" and not is_hex(v[1]) and f.name.lower() in ("what", "name", "desc", "label"):
            what = v[1]
    if what is None:
        strs = [v[1] for v in vals.values() if v[0] == "str" and not is_hex(v[1])]
        what = strs[0] if strs else ""
    name = what or vname
    comment = src.comment(l0, l1)
    lower = {f.name.lower(): f for f in st}
    used = set()

    def strv(fname):
        if not fname:
            return None, None
        v = vals.get(fname)
        if not v:
            return None, None
        if v[0] == "str" and is_hex(v[1]):
            return v[1], None
        if v[0] == "hexpair":
            return v[1], v[2]
        if v[0] == "list" and v[1].items:
            bs = [ev(src, x.toks) if x.kind == "expr" else ("x",) for x in v[1].items]
            if all(b[0] == "num" and b[1] is not None and b[1] < 256 for b in bs):
                for x in v[1].items:
                    src.consumed.add(x.i0)
                return " ".join("%02X" % b[1] for b in bs), None
        return None, None

    for f in st:
        if f.name in used:
            continue
        v = vals.get(f.name)
        if v is None:
            continue
        pair = None
        partner = None
        fl = f.name.lower()
        # numeric retail field with a ubi twin field
        for cand in ("ubi" + fl, "ubi" + (fl[:-2] if fl.endswith("va") else fl) + "va",
                     "ubi" if fl in ("va", "retail") else "-", "ubiva" if fl in ("va", "retail") else "-"):
            g = lower.get(cand)
            if g is not None and g.is_addr and g.name != f.name:
                partner = g
                break
        if partner is not None and v[0] == "num":
            w = vals.get(partner.name)
            if w and w[0] == "num":
                pair = (v[1], w[1])
                src.consumed.update((v[2].i0, w[2].i0))
                used.add(partner.name)
            elif w and w[0] == "id" and w[1] == "kNoSite":
                src.consumed.add(v[2].i0)
                cx.col.add(src, v[1], 0, name, l0, "table", hint=None, comment=comment + " (no Ubisoft site)")
                continue
        elif f.arr == 2 and f.is_addr and v[0] == "list" and len(v[1].items) == 2 and re.search(r"(?i)ubi", f.note):
            a, b = [ev(src, x.toks) if x.kind == "expr" else ("x",) for x in v[1].items]
            if a[0] == "num" and b[0] == "num":
                pair = (a[1], b[1])
                src.consumed.update((v[1].items[0].i0, v[1].items[1].i0))
        elif v[0] in ("pair", "id", "idoff") and (f.is_addr or "DWORD*" in f.typ.replace(" ", "")):
            pair = cx.resolve(v)
            if pair and "off" in lower and f is st[0]:
                o = vals.get(lower["off"].name)
                if o and o[0] == "num":
                    pair = (pair[0] + o[1], pair[1] + o[1])
        if not pair:
            # retail-only address with bytes (the Ubisoft address comes from elsewhere: twin table, re-assignment)
            h, _ = hex_fields(st, f.name)
            if v[0] == "num" and h:
                hr0, _ = strv(h)
                if hr0:
                    cx.col.retail_pats[(src.mod, v[1])] = hr0
            elif v[0] == "list" and f.arr and f.is_addr:
                hf = lower.get(fl[:-2]) if fl.endswith("va") else None
                hv = vals.get(hf.name) if hf is not None and hf.arr else None
                if hv and hv[0] == "list":
                    for x, y in zip(v[1].items, hv[1].items):
                        xa, ya = ev(src, x.toks), ev(src, y.toks)
                        if xa[0] == "num" and ya[0] == "str" and is_hex(ya[1]):
                            cx.col.retail_pats[(src.mod, xa[1])] = ya[1]
            continue
        h, uh = hex_fields(st, f.name)
        hr, hu = strv(h)
        hu2, _ = strv(uh)
        if hu is None:
            hu = hu2 or hr
        else:
            pass
        if fl in ("vt", "vtable"):
            hint = "vtable"
        elif fl in ("expected", "fn", "target", "begin", "end", "ret", "back") or fl.startswith("fn"):
            hint = "function" if fl not in ("ret", "back") else "patch site"
        elif fl in ("call",):
            hint = "call site"
        else:
            hint = None
        back = vals.get(lower["back"].name) if "back" in lower and f is st[0] else None
        if back and back[0] == "num" and back[1] and (hr or hu):
            # the bytes start `back` bytes before the address
            src.consumed.add(back[2].i0)
            cx.col.add(src, pair[0] - back[1], pair[1] - back[1], f"{name} (bytes from -0x{back[1]:X})", l0, "table",
                       hr, hu, None, comment)
            hr = hu = None
        cx.col.add(src, pair[0], pair[1], name if f is st[0] or f.name in ("va", "retail") else f"{name} ({f.name})",
                   l0, "table", hr, hu, hint, comment)
        # an anchor whose own address field is 0 ("anchor starts at va") checks the bytes at va too
        if f is st[0] and "anchor" in lower and h != lower["anchor"].name:
            av = vals.get(lower["anchorva"].name) if "anchorva" in lower else ("num", 0)
            ua = vals.get(lower["ubianchorva"].name) if "ubianchorva" in lower else av
            if av and av[0] == "num" and av[1] == 0 and ua and ua[0] == "num" and ua[1] == 0:
                ah, _ = strv(lower["anchor"].name)
                if ah:
                    cx.col.add(src, pair[0], pair[1], name, l0, "table", ah, ah, hint, comment)
    # {slot address, fn}: the slot holds fn
    if "slot" in lower and "fn" in lower and not ("vt" in lower or "vtable" in lower):
        sv = cx.resolve(vals.get(lower["slot"].name, ("x",)))
        fv = cx.resolve(vals.get(lower["fn"].name, ("x",)))
        if sv and fv:
            cx.col.slot_checks.append((sv[0], sv[1], 0, fv[0], fv[1], src.mod, src.file, l0))
    # vtable slot rows {vt, slot, expected}
    if "slot" in lower and ("vt" in lower or "vtable" in lower):
        vt = cx.resolve(vals.get((lower.get("vt") or lower.get("vtable")).name, ("x",)))
        sl = vals.get(lower["slot"].name, ("x",))
        fnf = lower.get("expected") or lower.get("fn")
        fn = cx.resolve(vals.get(fnf.name, ("x",))) if fnf else None
        if vt and sl[0] == "num":
            cx.col.slot_checks.append((vt[0], vt[1], sl[1], fn[0] if fn else None, fn[1] if fn else None,
                                       src.mod, src.file, l0))
            src.consumed.add(sl[2].i0)


def generic_rows(cx, node, vname):
    """Rows of an unknown struct: {..., VA(r,u) or SYMBOL, "hex", "what", "ubihex"}; recurse into nested lists."""
    src = cx.src
    vals = [ev(src, it.toks) if it.kind == "expr" else ("list", it) for it in node.items]
    for v in vals:
        if v[0] == "list":
            generic_rows(cx, v[1], vname)
    addr = next((cx.resolve(v) for v in vals if v[0] == "pair"), None)
    if addr is None:
        return
    hexes = [v[1] for v in vals if v[0] == "str" and is_hex(v[1])]
    pairs = [v for v in vals if v[0] == "hexpair"]
    what = next((v[1] for v in vals if v[0] == "str" and not is_hex(v[1])), "") or vname
    hr = hu = None
    if pairs:
        hr, hu = pairs[0][1], pairs[0][2]
    elif hexes:
        hr = hexes[0]
        hu = hexes[1] if len(hexes) > 1 else hexes[0]
    T = src.toks
    cx.col.add(src, addr[0], addr[1], what, T[node.i0].line, "table", hr, hu, None,
               src.comment(T[node.i0].line, T[node.i1].line))


def leaves(src, node):
    out = []
    if node.kind == "list":
        for it in node.items:
            out += leaves(src, it)
    else:
        out.append((ev(src, node.toks), node))
    return out


def twins(cx):
    src = cx.src
    T = src.toks
    seen = set()
    for vname, v in src.vars.items():
        m = re.match(r"(.*?)(Ubi|_ubi2015|Ubi2015)$", vname)
        if not m:
            continue
        base = m.group(1)
        partner = next((p for p in (base + "Retail", base + "_retail", base + "Ret", base)
                        if p in src.vars and p != vname and src.vars[p]["node"].kind == v["node"].kind), None)
        if partner is None or (partner, vname) in seen:
            continue
        seen.add((partner, vname))
        pv = src.vars[partner]
        st = src.structs.get(v["type"])
        ln = T[v["i"]].line
        if st and pv["type"] == v["type"] and v["node"].kind == "list" and pv["node"].kind == "list" and not v["arr"]:
            # per field; hex fields: <field>Hex / <field>Sig
            rv = {f.name: it for f, it in zip(st, pv["node"].items)}
            uv = {f.name: it for f, it in zip(st, v["node"].items)}
            for f in st:
                a, b = rv.get(f.name), uv.get(f.name)
                if f.is_str and a is not None and b is not None and a.kind == b.kind == "expr":
                    s1, s2 = ev(src, a.toks), ev(src, b.toks)
                    if s1[0] == "str" and s2[0] == "str" and is_hex(s1[1]) and is_hex(s2[1]):
                        cx.fieldhex[f.name] = (s1[1], s2[1])
                elif f.is_addr and a is not None and b is not None and a.kind == b.kind == "expr":
                    x, y = ev(src, a.toks), ev(src, b.toks)
                    if x[0] == "num" and y[0] == "num":
                        cx.fieldpairs[f.name] = (x[1], y[1])
            for f in st:
                a, b = rv.get(f.name), uv.get(f.name)
                if a is None or b is None or a.kind != "expr" or b.kind != "expr" or not f.is_addr:
                    continue
                x, y = ev(src, a.toks), ev(src, b.toks)
                if x[0] != "num" or y[0] != "num":
                    continue
                src.consumed.update((a.i0, b.i0))
                h = next((g.name for g in st if g.is_str and g.name.lower() in (f.name.lower() + "hex", f.name.lower() + "sig")), None)
                hr = hu = None
                if h:
                    s1, s2 = ev(src, rv[h].toks), ev(src, uv[h].toks)
                    if s1[0] == "str" and s2[0] == "str":
                        hr, hu = s1[1], s2[1]
                cx.col.add(src, x[1], y[1], f"{partner}/{vname}.{f.name}", T[a.i0].line, "twin", hr, hu,
                           name_hint(f.name) or None)
            continue
        # arrays
        lr = [(x, n) for x, n in leaves(src, pv["node"])] if pv["node"].kind == "list" else []
        lu = [(x, n) for x, n in leaves(src, v["node"])] if v["node"].kind == "list" else []
        if pv["node"].kind == "list" and st is None and src.structs.get(pv["type"]):
            # struct array vs flat ubi array: first address field of each row
            pst = src.structs[pv["type"]]
            lr = []
            for row in pv["node"].items:
                if row.kind == "list" and row.items and row.items[0].kind == "expr":
                    lr.append((ev(src, row.items[0].toks), row.items[0]))
        nr = [(x[1], n) for x, n in lr if x[0] == "num" and 0x401000 <= x[1] < RETAIL_HI]
        nu = [(x[1], n) for x, n in lu if x[0] == "num" and 0x401000 <= x[1] < UBI_HI]
        sr = [x[1] for x, n in lr if x[0] == "str" and is_hex(x[1])]
        su = [x[1] for x, n in lu if x[0] == "str" and is_hex(x[1])]
        if nr and len(nr) == len(nu):
            for k, ((r, a), (u, b)) in enumerate(zip(nr, nu)):
                src.consumed.update((a.i0, b.i0))
                cx.col.add(src, r, u, f"{partner}[{k}]", T[a.i0].line, "twin", hint=name_hint(partner),
                           comment=src.comment(T[a.i0].line))
        if sr and len(sr) == len(su):
            for a, b in zip(sr, su):
                cx.col.hexonly.append((a, b, f"{partner}/{vname}", src.mod, src.file, ln))
    # functions X / XUbi (naked asm copies)
    for fname, (b0, b1) in src.funcs.items():
        m = re.match(r"(.*?)(Ubi|_ubi2015|Ubi2015)$", fname)
        if not m or m.group(1) not in src.funcs:
            continue
        a0, a1 = src.funcs[m.group(1)]
        nr = [i for i in range(a0, a1) if T[i].k == "num" and T[i].num and 0x401000 <= T[i].num < RETAIL_HI and T[i].num & 0xFFF]
        nu = [i for i in range(b0, b1) if T[i].k == "num" and T[i].num and 0x401000 <= T[i].num < UBI_HI and T[i].num & 0xFFF]
        if len(nr) == len(nu):
            for a, b in zip(nr, nu):
                src.consumed.update((a, b))
                cx.col.add(src, T[a].num, T[b].num, f"{m.group(1)}/{fname} operand", T[a].line, "twin",
                           hint="global" if T[a].num >= 0xF29000 else None)


def segment(src, i):
    """Statement or block starting at token i -> (start, end exclusive)."""
    T = src.toks
    if T[i].v == "{":
        return i, src.match[i] + 1
    j, depth = i, 0
    while j < len(T) and not (T[j].v == ";" and depth == 0):
        if T[j].v in "({[":
            depth += 1
        elif T[j].v in ")}]":
            depth -= 1
        j += 1
    return i, j + 1


def calls_in(src, a, b, fname):
    T = src.toks
    out = []
    for i in range(a, b):
        if T[i].v == fname and i + 1 < b and T[i + 1].v == "(":
            e = src.match[i + 1]
            d, k, args = 0, i + 2, []
            cur = k
            while k < e:
                if T[k].v in "({[":
                    d += 1
                elif T[k].v in ")}]":
                    d -= 1
                elif T[k].v == "," and d == 0:
                    args.append(T[cur:k])
                    cur = k + 1
                k += 1
            args.append(T[cur:e])
            out.append((i, args))
    return out


def branch_checks(cx):
    src = cx.src
    T = src.toks
    for i in range(len(T) - 2):
        if T[i].v != "if" or T[i + 1].v != "(":
            continue
        e = src.match.get(i + 1)
        cond = " ".join(t.v for t in T[i + 2:e])
        if "BUILD_UBI2015" not in cond or "==" not in cond:
            continue
        a0, a1 = segment(src, e + 1)
        if a1 < len(T) and T[a1].v == "else":
            b0, b1 = segment(src, a1 + 1)
        else:
            b0, b1 = segment(src, a1)
        cu = calls_in(src, a0, a1, "CheckBytes")
        cr = calls_in(src, b0, b1, "CheckBytes")
        if not cu or len(cu) != len(cr):
            continue
        for (iu, au), (ir, ar) in zip(cu, cr):
            if len(au) != 2 or len(ar) != 2:
                continue
            xu, xr = ev(src, au[0]), ev(src, ar[0])
            hu, hr = ev(src, au[1]), ev(src, ar[1])
            hu = hu[1] if hu[0] == "str" else None
            hr = hr[1] if hr[0] == "str" else None
            if xu[0] == "num" and xr[0] == "num":
                src.consumed.update((T.index(au[0][0]) if False else 0,))
                for t in (au[0][0], ar[0][0]):
                    src.consumed.add(id(t))
                cx.col.add(src, xr[1], xu[1], src.comment(T[iu].line) or "CheckBytes", T[ir].line, "branch", hr, hu)
            else:
                p = cx.resolve(xu) if cx.resolve(xu) == cx.resolve(xr) else None
                if p:
                    cx.col.add(src, p[0], p[1], " ".join(t.v for t in au[0]), T[ir].line, "branch", hr, hu)


def checkbytes_calls(cx):
    src = cx.src
    for i, args in calls_in(src, 0, len(src.toks), "CheckBytes"):
        if len(args) != 2:
            continue
        a = ev(src, args[0])
        h = ev(src, args[1])
        p = cx.resolve(a)
        if not p:
            continue
        if h[0] == "id" and h[1] in src.assigns:
            hs = [ev(src, n.toks) for n in src.assigns[h[1]] if n.kind == "expr"]
            hs = [x for x in hs if x[0] in ("str", "hexpair")]
            if len(hs) == 1:
                h = hs[0]
            elif len(hs) == 2 and all(x[0] == "str" for x in hs):
                h = ("hexpair", hs[0][1], hs[1][1])  # default, then the Ubisoft re-assignment
        elif h[0] == "field" and h[2] in cx.fieldhex:
            h = ("hexpair",) + cx.fieldhex[h[2]]
        if h[0] == "hexpair":
            cx.col.add(src, p[0], p[1], " ".join(t.v for t in args[0]), src.toks[i].line, "check", h[1], h[2])
        elif h[0] == "str" and is_hex(h[1]):
            cx.col.add(src, p[0], p[1], " ".join(t.v for t in args[0]), src.toks[i].line, "check", h[1], h[1])


def reassign(cx):
    """DWORD X = retail (file scope) ... X = ubi (in a function)."""
    src = cx.src
    T = src.toks
    for i in range(1, len(T) - 1):
        if T[i].v != "=" or not src.infunc[i] or T[i + 1].k != "num" or src.ininit[i]:
            continue
        if i + 2 < len(T) and T[i + 2].v not in (";", ","):
            continue
        # lvalue chain
        j = i - 1
        chain = []
        while j >= 0 and (T[j].k in ("id", "num") or T[j].v in (".", "[", "]", "->")):
            chain.insert(0, T[j])
            j -= 1
        if not chain or chain[0].k != "id":
            continue
        u = T[i + 1].num
        base = chain[0].v
        var = src.vars.get(base)
        if var is None or var["func"] or not var["decl"]:
            continue
        rnode, rtok = resolve_path(src, var, chain[1:])
        if rnode is None:
            continue
        rv = ev(src, rnode.toks) if rnode.kind == "expr" else ("x",)
        if rv[0] != "num":
            continue
        r = rv[1]
        if r is None or u is None or not (0x401000 <= r < RETAIL_HI and 0x401000 <= u < UBI_HI):
            continue
        src.consumed.update((rnode.i0, i + 1))
        lv = "".join(t.v for t in chain)
        cx.named.setdefault(lv, (r, u))
        cx.col.add(src, r, u, lv, T[rnode.i0].line, "reassign", hint=name_hint(base),
                   comment=src.comment(T[rnode.i0].line) or src.comment(T[i].line))


def resolve_path(src, var, path):
    node = var["node"]
    typ = var["type"]
    isarr = var["arr"]
    k = 0
    while k < len(path):
        t = path[k]
        if t.v == "[" and k + 2 < len(path) and path[k + 1].num is not None and path[k + 2].v == "]":
            if node.kind != "list" or path[k + 1].num >= len(node.items):
                return None, None
            node = node.items[path[k + 1].num]
            if isarr:
                isarr = False
            k += 3
        elif t.v in (".", "->") and k + 1 < len(path):
            st = src.structs.get(typ)
            if not st or node.kind != "list":
                return None, None
            names = [f.name for f in st]
            if path[k + 1].v not in names:
                return None, None
            idx = names.index(path[k + 1].v)
            if idx >= len(node.items):
                return None, None
            f = st[idx]
            node = node.items[idx]
            typ = f.typ.split()[-1] if f.typ else ""
            isarr = bool(f.arr)
            k += 2
        else:
            return None, None
    return node, None


# ------------------------------------------------------------------------------------------------
# DesyncFix tables

X87ROW = re.compile(r"\{0x([0-9A-F]+), (\d+), (\d+), \{.*?\}, \{([^}]*)\}, 0x([0-9A-F]+)\}, // (\S+) in ([0-9A-F]+)")
CRTROW = re.compile(r"\{0x([0-9A-F]+), 0x([0-9A-F]+), (\d+), \{([^}]*)\}\}")
BJROW = re.compile(r"\{0x([0-9A-F]+), 0x([0-9A-F]+), (\d+)\},\s*// (\w+)")


def tblbytes(s):
    return bytes(int(x, 16) for x in s.split(",") if x.strip())


def desync(srcdir, col):
    def rd(n):
        return open(os.path.join(srcdir, n), encoding="utf-8").read()

    out = {"x87": [], "crt": [], "back": [], "sse2": None, "funcs": [], "mismatch": [], "counts": {}}
    xr = X87ROW.findall(rd("x87_sites.h"))
    xu = X87ROW.findall(rd("x87_sites_ubi2015.h"))
    out["counts"]["x87"] = (len(xr), len(xu))
    for k, (a, b) in enumerate(zip(xr, xu)):
        ok = a[1] == b[1] and a[5] == b[5] and a[3].split(",")[:2] == b[3].split(",")[:2]
        if not ok:
            out["mismatch"].append((k, a, b))
        out["x87"].append((int(a[0], 16), int(b[0], 16), a[5], int(b[1]), ok, int(a[6], 16), int(b[6], 16),
                           int(a[4], 16), int(b[4], 16), tblbytes(b[3])))
    cr = CRTROW.findall(rd("crt_sites.h"))
    cu = CRTROW.findall(rd("crt_sites_ubi2015.h"))
    out["counts"]["crt"] = (len(cr), len(cu))
    for a, b in zip(cr, cu):
        out["crt"].append((int(a[0], 16), int(b[0], 16), int(a[1], 16), int(b[1], 16), a[2] == b[2] and
                           a[3].split(",")[:1] == b[3].split(",")[:1], tblbytes(b[3])))
    br = BJROW.findall(rd("crt_sites.h"))
    bu = BJROW.findall(rd("crt_sites_ubi2015.h"))
    out["counts"]["back"] = (len(br), len(bu))
    for a, b in zip(br, bu):
        out["back"].append((int(a[0], 16), int(b[0], 16), int(a[1], 16), int(b[1], 16), a[3], a[3] == b[3]))
    m1 = re.search(r"kUseSse2MathFcns = 0x([0-9A-F]+)", rd("crt_sites.h"))
    m2 = re.search(r"kUseSse2MathFcns_ubi2015 = 0x([0-9A-F]+)", rd("crt_sites_ubi2015.h"))
    out["sse2"] = (int(m1.group(1), 16), int(m2.group(1), 16))
    t1 = re.search(r"kX87TrigTotal = (\d+)", rd("x87_sites.h"))
    t2 = re.search(r"kX87TrigTotal_ubi2015 = (\d+)", rd("x87_sites_ubi2015.h"))
    out["counts"]["trig"] = (int(t1.group(1)), int(t2.group(1)))
    return out


# ------------------------------------------------------------------------------------------------
# the Ubisoft exe


class Exe:
    def __init__(self, path):
        import pefile, capstone
        self.pe = pefile.PE(path, fast_load=True)
        self.pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.img = self.pe.get_memory_mapped_image()
        self.ts = self.pe.FILE_HEADER.TimeDateStamp
        self.size = self.pe.OPTIONAL_HEADER.SizeOfImage
        self.secs = [(s.Name.rstrip(b"\0").decode(), self.base + s.VirtualAddress,
                      self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData)) for s in self.pe.sections]
        t = next(s for s in self.secs if s[0] == ".text")
        self.T0, self.T1 = t[1], t[2]
        self.text = self.img[self.T0 - self.base:self.T1 - self.base]
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        self.md.detail = True
        self.imports = {}
        for d in getattr(self.pe, "DIRECTORY_ENTRY_IMPORT", []):
            for imp in d.imports:
                nm = imp.name.decode() if imp.name else f"#{imp.ordinal}"
                self.imports[imp.address] = f"{d.dll.decode()}!{nm}"
        self.iat_lo = min(self.imports) if self.imports else 0
        self.iat_hi = max(self.imports) + 4 if self.imports else 0
        self.calls = collections.Counter()
        self.jmps = collections.Counter()
        for m in re.finditer(b"[\xe8\xe9]", self.text):
            i = m.start()
            if i + 5 > len(self.text):
                break
            tgt = (self.T0 + i + 5 + struct.unpack_from("<i", self.text, i + 1)[0]) & 0xFFFFFFFF
            if self.T0 <= tgt < self.T1:
                (self.calls if self.text[i] == 0xE8 else self.jmps)[tgt] += 1
        self._pat = {}
        self._vt = None

    def sec(self, va):
        for n, a, b in self.secs:
            if a <= va < b:
                return n
        return "outside" if not (self.base <= va < self.base + self.size) else "headers"

    def bytes(self, va, n):
        o = va - self.base
        return self.img[o:o + n]

    def u32(self, va):
        return struct.unpack_from("<I", self.img, va - self.base)[0]

    def match_at(self, va, pat):
        b = self.bytes(va, len(pat))
        return len(b) == len(pat) and all(p is None or p == x for p, x in zip(pat, b))

    def hits(self, pat, limit=20):
        key = tuple(pat)
        if key not in self._pat:
            rx = re.compile(b"".join(b"." if p is None else re.escape(bytes([p])) for p in pat), re.S)
            out = []
            for m in rx.finditer(self.text):
                out.append(self.T0 + m.start())
                if len(out) >= limit:
                    break
            self._pat[key] = out
        return self._pat[key]

    def vtables(self):
        if self._vt is None:
            os.environ["SCC_GAME_EXE"] = self.path
            sys.path.insert(0, os.path.join(HERE, "..", "nokill-re"))
            import vtmap  # noqa: E402  (pe.py reads SCC_GAME_EXE on import)
            vts = vtmap.build()
            self._vt = {vt: (name, n, off) for vt, n, name, off in vts}
            self._vtsorted = sorted(self._vt)
        return self._vt

    def vt_containing(self, va):
        vt = self.vtables()
        k = bisect.bisect_right(self._vtsorted, va) - 1
        if k >= 0:
            s = self._vtsorted[k]
            name, n, off = vt[s]
            if s <= va < s + 4 * n:
                return s, name, va - s
        return None

    def string(self, va):
        b = self.bytes(va, 80)
        e = b.find(b"\0")
        s = b[:e if e >= 0 else 80]
        if len(s) >= 3 and all(32 <= c < 127 for c in s):
            return s.decode("latin1")
        # UTF-16
        w = []
        for k in range(0, 78, 2):
            c = b[k] | (b[k + 1] << 8)
            if c == 0:
                break
            if not 32 <= c < 127:
                return None
            w.append(chr(c))
        return "L" + "".join(w) if len(w) >= 3 else None

    def refs(self, va, code_only):
        needle = struct.pack("<I", va)
        hay = self.text if code_only else self.img
        n, i = 0, hay.find(needle)
        while i >= 0:
            n += 1
            i = hay.find(needle, i + 1)
        return n

    def boundary(self, va):
        o = va - self.base
        b1 = self.img[o - 1]
        return b1 in (0xCC, 0x90, 0xC3) or (self.img[o - 3] == 0xC2 and b1 == 0x00) or \
            (self.img[o - 5] == 0xE9) or (self.img[o - 2] == 0xEB)

    def insn(self, va):
        for ins in self.md.disasm(self.bytes(va, 16), va):
            return ins
        return None

    def absvals(self, ins, hi):
        out = []
        import capstone.x86 as X
        grp = ins.groups
        is_br = any(g in grp for g in (1, 2, 7))  # JUMP, CALL, BRANCH_RELATIVE
        for op in ins.operands:
            if op.type == X.X86_OP_IMM:
                v = op.imm & 0xFFFFFFFF
                if is_br:
                    out.append(("target", v))
                elif 0x401000 <= v < hi:
                    out.append(("imm", v))
            elif op.type == X.X86_OP_MEM and op.mem.base == 0 and op.mem.index == 0:
                v = op.mem.disp & 0xFFFFFFFF
                if 0x401000 <= v < hi:
                    out.append(("mem", v))
        return out


# ------------------------------------------------------------------------------------------------
# merge, verify, report


def h(v):
    return f"0x{v:X}" if v is not None else ""


def fmt_delta(r, u):
    if not u:
        return ""
    d = u - r
    return f"+0x{d:X}" if d >= 0 else f"-0x{-d:X}"


class Row:
    def __init__(self, r, u):
        self.r, self.u = r, u
        self.names, self.comments, self.mods, self.srcs, self.rules = [], [], set(), set(), set()
        self.pats = []  # (hr, hu, mod)
        self.hints = collections.Counter()
        self.origin = "source"
        self.kind = ""
        self.level = ""
        self.how = ""
        self.flags = []
        self.dschk = []  # DesyncFix: (what was checked, ok)
        self.src_rows = []  # derived rows: the rows whose bytes they were read from
        self.uniq = None  # hits in .text of the row's matching bytes
        self.also = []  # source rows: the operand / target the pair was also read from
        self.hand = False  # checked by hand (HAND)

    def add(self, e):
        if e.name and e.name not in self.names:
            self.names.append(e.name)
        if e.comment and e.comment not in self.comments:
            self.comments.append(e.comment)
        self.mods.add(e.mod)
        self.srcs.add(f"{e.mod}/{e.file}:{e.line}")
        self.rules.add(e.rule)
        if e.hr or e.hu:
            self.pats.append((e.hr, e.hu, e.mod))
        if e.hint:
            self.hints[e.hint] += 1

    @property
    def name(self):
        good = [n for n in self.names if re.match(r"^[A-Za-z_][\w:]*$", n) and not n.endswith("()")]
        rest = [n for n in self.names if n not in good]
        return ", ".join(sorted(set(good))[:4] + sorted(set(rest))[:2])


def git(args, cwd):
    try:
        return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mods", default=os.path.normpath(os.path.join(NOTES, "..", "mods")))
    ap.add_argument("--hub", default=os.path.normpath(os.path.join(NOTES, "..")))
    ap.add_argument("--exe", default=os.environ.get("SCC_GAME_EXE") or DEFAULT_EXE)
    ap.add_argument("--out", default=NOTES)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    col = Collector()
    srcs = []
    mods = sorted(d for d in os.listdir(a.mods) if os.path.isdir(os.path.join(a.mods, d, "src")))
    state = {}
    for m in mods:
        md = os.path.join(a.mods, m)
        has = bool(git(["rev-parse", "--verify", "-q", "origin/ubi2015"], md))
        dirty = bool(git(["status", "--porcelain", "--", "src"], md))
        state[m] = (has, dirty)
        for f in sorted(os.listdir(os.path.join(md, "src"))):
            if not f.endswith((".cpp", ".h")):
                continue
            if m == "DesyncFix" and f in DESYNC_TABLES:
                continue
            p = os.path.join(md, "src", f)
            srcs.append(Src(m, p, open(p, encoding="utf-8", errors="replace").read()))
    scch = os.path.join(a.hub, "common", "scc.h")
    if os.path.exists(scch):
        srcs.append(Src("scc.h", scch, open(scch, encoding="utf-8", errors="replace").read()))
    for s in srcs:
        if (s.mod, s.file) in NOT_ADDRESSES:
            continue
        collect_src(s, col)
    ds = desync(os.path.join(a.mods, "DesyncFix", "src"), col) if "DesyncFix" in mods else None

    exe = Exe(a.exe)
    exe.path = a.exe

    rows = {}

    def row(r, u):
        if (r, u) not in rows:
            rows[(r, u)] = Row(r, u)
        return rows[(r, u)]

    for e in col.entries:
        row(e.r, e.u).add(e)
    for rw in rows.values():
        if not rw.pats:
            for m in sorted(rw.mods):
                hx = col.retail_pats.get((m, rw.r))
                if hx:
                    rw.pats.append((hx, hx, m))

    # vtable slots: derived rows + slot content check
    slotinfo = {}
    for vr, vu, sl, fr, fu, mod, f, ln in col.slot_checks:
        rr = row(vr + sl, vu + sl)
        rr.add(Entry(vr + sl, vu + sl, f"vtable 0x{vu:X} +0x{sl:X}", "", mod, f, ln, "slot", None, None, "vtable slot"))
        rr.origin = "slot" if rr.origin == "source" and not rr.rules - {"slot"} else rr.origin
        if fu is not None:
            slotinfo.setdefault((vr + sl, vu + sl), set()).add((fr, fu))

    # derived operands from each row's retail / Ubisoft bytes
    derived = []
    for (r, u), rw in list(rows.items()):
        if not u:
            continue
        for hr, hu, mod in rw.pats:
            pr, pu = parse_pat(hr or hu), parse_pat(hu or hr)
            if not exe.match_at(u, pu):
                continue
            L = min(len(pr), len(pu))
            for ins in exe.md.disasm(exe.bytes(u, L), u):
                o = ins.address - u
                if o + ins.size > L:
                    break
                rb = pr[o:o + ins.size]
                if None in rb:
                    continue
                ri = next(exe.md.disasm(bytes(rb), r + o), None)
                if ri is None or ri.size != ins.size or ri.mnemonic != ins.mnemonic:
                    continue
                va, vb = exe.absvals(ri, RETAIL_HI), exe.absvals(ins, UBI_HI)
                if len(va) != len(vb):
                    continue
                for (k1, x), (k2, y) in zip(va, vb):
                    if k1 != k2:
                        continue
                    if k1 == "target" and (not (exe.T0 <= y < exe.T1) or ins.mnemonic not in ("call", "jmp")
                                           or ins.size != 5):
                        continue  # branches inside the function only repeat the function's delta
                    derived.append((x, y, f"{ins.mnemonic} {('target' if k1 == 'target' else 'operand')} at 0x{ins.address:X}"
                                    f" ({rw.name or h(u)})", mod, ins.mnemonic if k1 == "target" else k1, rw))
    for x, y, nm, mod, k, srw in derived:
        if (x, y) in rows and rows[(x, y)].origin == "source":
            rr = rows[(x, y)]
            rr.rules.add("derived")
            if srw not in rr.src_rows and srw is not rr:
                rr.src_rows.append(srw)
                rr.also.append(nm)
            continue
        rr = row(x, y)
        rr.origin = "derived"
        if srw not in rr.src_rows:
            rr.src_rows.append(srw)
        rr.add(Entry(x, y, nm, "", mod, "", 0, "derived", None, None, "function" if k == "call" else ("patch site" if k == "jmp" else None)))
        rr.srcs.discard(f"{mod}/:0")
    # hex pairs without an address (raw dword diff)
    for hr, hu, nm, mod, f, ln in col.hexonly:
        pr, pu = parse_pat(hr), parse_pat(hu)
        if len(pr) != len(pu):
            continue
        k = 0
        while k + 4 <= len(pr):
            a4, b4 = pr[k:k + 4], pu[k:k + 4]
            if None not in a4 and None not in b4:
                x = struct.unpack("<I", bytes(a4))[0]
                y = struct.unpack("<I", bytes(b4))[0]
                if 0x401000 <= x < RETAIL_HI and 0x401000 <= y < UBI_HI and x != y:
                    rr = row(x, y)
                    if rr.origin == "source" and not rr.rules:
                        rr.origin = "derived"
                    rr.add(Entry(x, y, f"operand in {nm}", "", mod, f, ln, "derived", None, None, None))
                    hits = exe.hits(pu, 3)
                    if len(hits) == 1 and rr.origin == "derived":
                        rr.src_rows.append(type("HexSrc", (), {"u": hits[0], "uniq": 1})())
                    k += 4
                    continue
            k += 1

    # DesyncFix
    # Each row is checked against the Ubisoft exe: the table's bytes are at the site, the dispatcher tests
    # __use_sse2_mathfcns, the exit jmp goes to its target (rr.dschk: (what, ok)).
    if ds:
        sse2u = ds["sse2"][1]
        for (r, u, op, ln_, ok, fr, fu, cr_, cu_, tb) in ds["x87"]:
            rr = row(r, u)
            rr.origin = "desyncfix"
            rr.add(Entry(r, u, f"x87 {op} site", "" if ok else "op/length differ", "DesyncFix", "x87_sites*.h", 0,
                         "desyncfix", None, None, "patch site"))
            rr.srcs = {"DesyncFix/x87_sites.h, x87_sites_ubi2015.h"}
            mn = {i.mnemonic for i in exe.md.disasm(exe.bytes(u, len(tb)), u)}
            rr.dschk.append((f"table bytes ({len(tb)}) at the site", exe.bytes(u, len(tb)) == tb))
            rr.dschk.append((f"window holds {op}", all(o in mn for o in op.split("+"))))
        for (dr, du, jr, ju, ok, tb) in ds["crt"]:
            for (x, y, nm, hint) in ((dr, du, "CRT dispatcher", "function"), (jr, ju, "CRT dispatcher jne", "patch site")):
                rr = row(x, y)
                rr.origin = "desyncfix"
                rr.add(Entry(x, y, nm, "", "DesyncFix", "crt_sites*.h", 0, "desyncfix", None, None, hint))
                rr.srcs = {"DesyncFix/crt_sites.h, crt_sites_ubi2015.h"}
                if x == dr:
                    ins = exe.insn(y)
                    rr.dschk.append((f"starts with cmp [0x{sse2u:X}], 0", bool(ins) and ins.mnemonic == "cmp" and
                                     f"[0x{sse2u:x}]" in ins.op_str))
                else:
                    ins = exe.insn(y)
                    rr.dschk.append((f"table bytes ({len(tb)}) at the site", exe.bytes(y, len(tb)) == tb))
                    rr.dschk.append(("jne", bool(ins) and ins.mnemonic == "jne"))
        for (vr, vu, tr, tu, op, ok) in ds["back"]:
            ins = exe.insn(vu)
            jok = bool(ins) and ins.mnemonic == "jmp" and ins.operands[0].imm & 0xFFFFFFFF == tu
            for (x, y, nm, hint) in ((vr, vu, f"SSE2 {op} large-argument exit (jmp)", "patch site"),
                                     (tr, tu, f"x87 {op} (exit target)", "patch site")):
                rr = row(x, y)
                rr.origin = "desyncfix"
                rr.add(Entry(x, y, nm, "", "DesyncFix", "crt_sites*.h", 0, "desyncfix", None, None, hint))
                rr.srcs = {"DesyncFix/crt_sites.h, crt_sites_ubi2015.h"}
                rr.dschk.append((f"jmp 0x{vu:X} -> 0x{tu:X}", jok))
        x, y = ds["sse2"]
        rr = row(x, y)
        rr.origin = "desyncfix"
        rr.add(Entry(x, y, "__use_sse2_mathfcns", "", "DesyncFix", "crt_sites*.h", 0, "desyncfix", None, None, "global"))
        rr.srcs = {"DesyncFix/crt_sites.h, crt_sites_ubi2015.h"}
        n = sum(1 for (_, du, *_r) in ds["crt"] if (exe.insn(du) and f"[0x{y:x}]" in exe.insn(du).op_str))
        rr.dschk.append((f"operand of {n}/{len(ds['crt'])} dispatchers' first cmp", n == len(ds["crt"]) and n > 0))

    # ---- verify
    known_u = {}
    for (r, u), rw in rows.items():
        known_u.setdefault(u, []).append(rw)
    embedded = {}  # ubi dword inside a matched Ubisoft pattern -> row name
    for (r, u), rw in rows.items():
        for hr, hu, mod in rw.pats:
            pu = parse_pat(hu or hr)
            if u and exe.match_at(u, pu):
                for k in range(len(pu) - 3):
                    if None not in pu[k:k + 4]:
                        embedded.setdefault(struct.unpack("<I", bytes(pu[k:k + 4]))[0], rw.name or h(u))
    exe.vtables()
    for rw in rows.values():  # how often the row's matching bytes occur in .text (fewest over its patterns)
        hs = [len(exe.hits(parse_pat(hu or hr))) for hr, hu, mod in rw.pats
              if rw.u and exe.sec(rw.u) == ".text" and exe.match_at(rw.u, parse_pat(hu or hr))]
        rw.uniq = min(hs) if hs else None
    for (r, u), rw in sorted(rows.items()):
        verify(exe, rw, known_u, embedded, slotinfo)
    caller_sets(exe, rows)
    for rw in rows.values():
        if rw.u in HAND:
            lvl, note = HAND[rw.u]
            rw.level = rw.level if rw.level == "FAIL" else (lvl or rw.level)
            rw.how = (rw.how + "; " if rw.how else "") + "hand: " + note
            rw.hand = True
    # A function start proves "a function", not "the function". Without unique bytes, a value read from unique
    # bytes, RTTI, a caller set or a hand check it is weak here; it becomes strong at the end only through a
    # call / jmp site or vtable slot of the same mod that was verified without it (mod_confirms below), so a
    # call site and its target never vouch only for each other.
    solid = re.compile(r"bytes, unique|read from the unique|also .*\(unique bytes\)|RTTI|call \d+ of")
    fstart = []
    for f in rows.values():
        if f.kind == "function" and f.level == "strong" and f.origin != "desyncfix" and not f.hand and \
                not solid.search(f.how):
            f.level = "weak"
            fstart.append(f)

    def callee_upgrade():
        # call sites whose call goes to a verified function the same mod uses (the mod names that callee)
        for rw in rows.values():
            if rw.u and rw.kind == "call site" and rw.level == "weak" and "(verified function" not in rw.how:
                ins = exe.insn(rw.u)
                if ins and ins.mnemonic == "call" and ins.size == 5:
                    t = ins.operands[0].imm & 0xFFFFFFFF
                    if any(x.level == "strong" and x.kind == "function" and x.mods & rw.mods
                           for x in known_u.get(t, [])):
                        rw.level = "strong"
                        rw.how += " (verified function of the same mod)"
    callee_upgrade()
    # bytes that occur more than once, but every hit is a row with those bytes, in the same order in both builds
    bypat = collections.defaultdict(set)
    for rw in rows.values():
        if rw.u and exe.sec(rw.u) == ".text":
            for hr, hu, mod in rw.pats:
                if exe.match_at(rw.u, parse_pat(hu or hr)):
                    bypat[tuple(parse_pat(hu or hr))].add(rw)
    for pat, rs in bypat.items():
        if len(rs) < 2:
            continue
        hits = exe.hits(list(pat))
        rs = sorted(rs, key=lambda x: x.r)
        if sorted(hits) == sorted(x.u for x in rs) and [x.u for x in rs] == sorted(x.u for x in rs):
            for x in rs:
                if x.level == "weak" and x.how.startswith("bytes ("):
                    x.how += f"; the {len(hits)} hits are exactly the rows with these bytes, same order as retail"
                    x.level = "strong"
    # code rows with something at the address that is right but not unique (non-unique bytes, a call, a function
    # start): strong with a verified neighbour at the same delta (the code around it moved as one block)
    def delta_pass():
        strong = sorted((rw.r, rw.u - rw.r, rw) for rw in rows.values() if rw.u and rw.level == "strong" and
                        exe.sec(rw.u) == ".text" and rw.origin != "desyncfix")
        sr = [x[0] for x in strong]
        n = 0
        for rw in rows.values():
            if not (rw.u and rw.level == "weak" and exe.sec(rw.u) == ".text"):
                continue
            if not (rw.how.startswith("bytes (") or rw in fset or
                    (rw.kind == "call site" and rw.how.startswith("call 0x"))):
                continue
            d = rw.u - rw.r
            k = bisect.bisect_left(sr, rw.r - 0x300)
            same = [x for x in strong[k:] if x[0] <= rw.r + 0x300 and x[2] is not rw and x[1] == d]
            if same:
                nb = min(same, key=lambda x: abs(x[0] - rw.r))
                rw.how += f"; same delta as verified 0x{nb[2].u:X} ({nb[2].name[:40]})"
                rw.level = "strong"
                n += 1
                continue
            # or between two verified sites (within 0x2000 each way) that both have this delta
            k = bisect.bisect_left(sr, rw.r)
            lo = next((x for x in reversed(strong[max(0, k - 50):k]) if x[2] is not rw), None)
            hi = next((x for x in strong[k:k + 50] if x[2] is not rw and x[0] > rw.r), None)
            if lo and hi and lo[1] == d == hi[1] and rw.r - lo[0] <= 0x2000 and hi[0] - rw.r <= 0x2000:
                rw.how += (f"; between verified 0x{lo[2].u:X} and 0x{hi[2].u:X}, both at the same delta")
                rw.level = "strong"
                n += 1
        return n
    fset = set(fstart)
    delta_pass()
    # sites inside (or right after) another verified row's matched bytes, at the same offset in both builds
    spans = []
    for rw in rows.values():
        if not rw.u or rw.level != "strong" or exe.sec(rw.u) != ".text":
            continue
        for hr, hu, mod in rw.pats:
            pu = parse_pat(hu or hr)
            if exe.match_at(rw.u, pu):
                n = sum(i.size for i in exe.md.disasm(exe.bytes(rw.u, len(pu)), rw.u))
                spans.append((rw.u, rw.u + len(pu), rw.u + len(pu) if n == len(pu) else None, rw.u - rw.r, rw))
    for rw in rows.values():
        if not rw.u or rw.level not in ("weak", "none") or exe.sec(rw.u) != ".text" or rw.kind == "constant":
            continue
        for u0, u1, end, d, srw in spans:
            if srw is not rw and rw.u - rw.r == d and (u0 < rw.u < u1 or rw.u == end):
                where = "inside" if rw.u < u1 else "right after"
                rw.how = (rw.how + "; " if rw.how else "") + \
                    f"{where} the matched bytes of verified 0x{u0:X} ({srw.name[:40]}), same offset as retail"
                rw.level = "strong"
                break
    # function-start-only functions: confirmed by a same-mod call / jmp site or RTTI vtable slot that is strong
    # on its own (it was verified while the function was still weak), repeated until nothing changes
    changed = True
    while changed:
        changed = False
        for f in fstart:
            if f.level == "strong":
                continue
            for x in rows.values():
                if x is f or not x.u or x.level != "strong" or not (x.mods & f.mods) or x.origin == "desyncfix":
                    continue
                why = None
                if exe.sec(x.u) == ".text" and x.kind in ("call site", "patch site"):
                    ins = exe.insn(x.u)
                    if ins and ins.mnemonic in ("call", "jmp") and ins.size == 5 and \
                            ins.operands[0].imm & 0xFFFFFFFF == f.u:
                        why = f"the mod's verified {ins.mnemonic} site 0x{x.u:X} goes to it"
                elif x.kind == "vtable slot" and exe.u32(x.u) == f.u and exe.vt_containing(x.u):
                    why = f"the mod's vtable slot 0x{x.u:X} (RTTI class, retail slot offset) holds it"
                if why:
                    f.how += "; " + why
                    f.level = "strong"
                    changed = True
                    break
        callee_upgrade()
        if delta_pass():
            changed = True
    for f in fstart:
        if f.level == "weak":
            f.how += "; only a function start: nothing independent confirms it is this function"
    for rw in rows.values():
        if rw.u and rw.kind == "call site" and rw.level == "weak" and not rw.how.startswith("bytes") and \
                re.match(r"call 0x", rw.how):
            rw.how += " (the callee is not verified either)"
    for rw in rows.values():
        if not rw.u or rw.level != "none" or exe.sec(rw.u) != ".text":
            continue
        if rw.kind == "constant":
            rw.how = "bound of a code range (no instruction there)"
            continue
        ins = exe.insn(rw.u)
        d = rw.u - rw.r
        # a return address: the instruction before it is a call
        prev = None
        for back in (5, 6, 2, 3, 7):
            pi = exe.insn(rw.u - back)
            if pi and pi.size == back and pi.mnemonic == "call":
                prev = pi
                break
        if prev is not None and (re.search(r"(?i)ret|after|return", rw.name + " ".join(rw.comments)) or
                                 any(x in rw.srcs.__str__() for x in ("NonLethal",))):
            tgt = prev.op_str
            if prev.size == 5:
                t = prev.operands[0].imm & 0xFFFFFFFF
                nm = [x.name for x in known_u.get(t, []) if x.name]
                tgt = f"0x{t:X}" + (f" ({nm[0][:40]})" if nm else "")
            rw.how = f"return address: follows `call {tgt}`"
            rw.level = "weak"
            continue
        k = bisect.bisect_left(sr, rw.r - 0x300)
        near = [x for x in strong[k:] if x[0] <= rw.r + 0x300 and x[2] is not rw]
        same = [x for x in near if x[1] == d]
        txt = f"`{ins.mnemonic} {ins.op_str}`" if ins else "no instruction"
        if same:
            nb = min(same, key=lambda x: abs(x[0] - rw.r))
            rw.how = (rw.how + "; " if rw.how else "") + f"decodes as {txt}; same delta as verified 0x{nb[2].u:X} ({nb[2].name[:40]})"
            rw.level = "weak"
        else:
            rw.how = (rw.how + "; " if rw.how else "") + f"decodes as {txt}" + \
                     (f"; nearest verified site has delta {fmt_delta(0, near[0][1])}" if near else "; no verified site nearby")

    # code range bounds (FooBegin / FooEnd): every verified row inside the retail range has the bounds' delta
    # and lands inside the Ubisoft range, and no verified row from outside lands inside it
    bounds = {}
    for rw in rows.values():
        m = re.search(r"(\w+?)(Begin|End)\b", rw.name or "")
        if rw.kind == "constant" and m and rw.u:
            bounds.setdefault((tuple(sorted(rw.mods)), m.group(1)), {})[m.group(2)] = rw
    for (_, nm), be in bounds.items():
        if set(be) != {"Begin", "End"}:
            continue
        b, e = be["Begin"], be["End"]
        d = b.u - b.r
        ver = [x for x in rows.values() if x.level == "strong" and x.u and exe.sec(x.u) == ".text" and
               x.origin != "desyncfix" and (b.r <= x.r < e.r or b.u <= x.u < e.u)]
        bad = [x for x in ver if x.u - x.r != d or not (b.r <= x.r < e.r and b.u <= x.u < e.u)]
        for x in (b, e):
            if e.u - e.r != d:
                x.flags.append(f"{nm}Begin / {nm}End deltas differ")
                x.level = "FAIL"
            elif ver and not bad:
                # the bound itself is no instruction; strong only with enough verified code inside the range
                x.how = (f"bound of the code range {nm}Begin..{nm}End (delta {fmt_delta(0, d)}): all {len(ver)} "
                         f"verified rows inside it have that delta, none from outside lands in it")
                x.level = "strong" if len(ver) >= 3 else "weak"
            elif bad:
                x.flags.append(f"{len(bad)} verified rows in or near the range {nm} have another delta: " +
                               ", ".join(f"0x{y.u:X}" for y in bad[:4]))
                x.level = "weak"
    # ---- conflicts
    by_r, by_u = collections.defaultdict(set), collections.defaultdict(set)
    for (r, u), rw in rows.items():
        if u:
            by_r[r].add(u)
            by_u[u].add(r)
    conflicts_r = {r: sorted(us) for r, us in by_r.items() if len(us) > 1}
    conflicts_u = {u: sorted(rs) for u, rs in by_u.items() if len(rs) > 1}

    # ---- coverage: exe-range literals no rule used
    # A literal counts as known only if a row of the same mod has that value (retail or Ubisoft). A retail value
    # that only another mod maps is listed (the mod may use the retail address on both builds); a Ubisoft value
    # of another mod's row (Ubisoft-only code, e.g. a copy of a shared scc.h hook) counts as a use of that row.
    known_vals = set()
    by_uval, rvals = {}, set()
    for (r, u), rw in rows.items():
        rvals.add(r)
        if u and rw.origin != "desyncfix":
            by_uval.setdefault(u, rw)
        for m in rw.mods:
            known_vals.add((m, r))
            if u:
                known_vals.add((m, u))
    unclassified = []
    for s in srcs:
        if (s.mod, s.file) in NOT_ADDRESSES:
            continue
        for i, t in enumerate(s.toks):
            # hex and decimal literals in the exe range (decimal ones are usually constants: CONSTANTS)
            if t.k != "num" or t.num is None or not (0x401000 <= t.num < UBI_HI) or not (t.num & 0xFFF):
                continue
            if i in s.consumed or id(t) in s.consumed or (s.mod, t.num) in known_vals:
                continue
            if t.num in CONSTANTS:
                continue
            if t.num in by_uval and t.num not in rvals:
                kr = by_uval[t.num]
                kr.mods.add(s.mod)
                kr.srcs.add(f"{s.mod}/{s.file}:{t.line}")
                known_vals.add((s.mod, t.num))
                continue
            unclassified.append((s.mod, s.file, t.line, t.num, s.line_text(t.line)))

    write_out(a, exe, rows, conflicts_r, conflicts_u, unclassified, ds, state, mods)


def caller_sets(exe, rows):
    for cs in CALLER_SETS:
        if "call" in cs:
            hits = sorted(exe.T0 + i for i in range(len(exe.text) - 5) if exe.text[i] == 0xE8 and
                          (exe.T0 + i + 5 + struct.unpack_from("<i", exe.text, i + 1)[0]) & 0xFFFFFFFF == cs["call"])
        else:
            hits = sorted(exe.T0 + m.start() for m in re.finditer(cs["re"], exe.text))
        hs = set(hits)
        n = cs["len"]
        # the rows of these calls: (row, offset from the call)
        mine = [(rw, off) for rw in rows.values() if rw.u and rw.origin != "desyncfix"
                for off in (0, n) if rw.u - off in hs]
        if not mine:
            continue
        retail = sorted(cs["retail"]) if cs["retail"] else sorted({rw.r - off for rw, off in mine})
        ok = len(retail) == len(hits)
        pairs = dict(zip(retail, hits)) if ok else {}
        for rw, off in mine:
            if ok and pairs.get(rw.r - off) == rw.u - off:
                k = retail.index(rw.r - off)
                rw.how = (rw.how + "; " if rw.how else "") + (
                    f"{'return of ' if off else ''}call {k + 1} of {len(hits)} ({cs['what']}): the "
                    f"{'retail list' if cs['retail'] else 'mod lists every one'}, same order in both builds")
                rw.level = "strong" if rw.level != "FAIL" else rw.level
            else:
                rw.flags.append(f"{cs['what']}: {len(retail)} retail / {len(hits)} Ubisoft, 0x{rw.u - off:X} not "
                                f"at the retail list's position")


def verify(exe, rw, known_u, embedded, slotinfo):
    u = rw.u
    if not u:
        rw.kind = rw.hints.most_common(1)[0][0] if rw.hints else "patch site"
        rw.level, rw.how = "n/a", "no Ubisoft site (feature off on Ubisoft)"
        return
    sec = exe.sec(u)
    if rw.r == RETAIL_HI and u == exe.base + exe.size:
        rw.kind, rw.level, rw.how = "constant", "strong", "image end (0x400000 + SizeOfImage)"
        return
    ev_ = []
    level = "none"
    hint = rw.hints.most_common(1)[0][0] if rw.hints else None

    def up(l):
        nonlocal level
        order = ["none", "weak", "strong"]
        if level != "FAIL" and order.index(l) > order.index(level):
            level = l

    # patterns
    pat_ok = pat_bad = 0
    uniq = None
    for hr, hu, mod in rw.pats:
        pu = parse_pat(hu or hr)
        if exe.match_at(u, pu):
            pat_ok += 1
            hs = exe.hits(pu) if sec == ".text" else [u]
            if uniq is None or len(hs) < uniq:
                uniq = len(hs)
        else:
            pat_bad += 1
            rw.flags.append(f"{mod} bytes do not match at 0x{u:X}: {hu or hr}")
    if pat_ok:
        if uniq == 1:
            ev_.append("bytes, unique")
            up("strong")
        else:
            ev_.append(f"bytes ({uniq}{'+' if uniq >= 20 else ''} hits in .text)")
            up("weak")
    if pat_bad and not pat_ok:
        level = "FAIL"
    # kind
    kind = None
    if sec == "outside" or sec == "headers":
        rw.flags.append(f"0x{u:X} is outside the image sections")
        level = "FAIL"
        kind = hint or "other"
    elif u in exe.imports:
        kind = "import slot"
        ev_.append(f"IAT {exe.imports[u]}")
        up("strong")
    elif u in exe.vtables():
        kind = "vtable"
        name, n, off = exe._vt[u]
        ev_.append(f"RTTI {name[4:-2] if name.startswith('.?AV') else name}" + (f" (offset {off:#x})" if off else ""))
        up("strong")
    elif sec != ".text" and exe.vt_containing(u):
        s, name, off = exe.vt_containing(u)
        kind = "vtable slot"
        cls = name[4:-2] if name.startswith(".?AV") else name
        ev_.append(f"{cls} vtable 0x{s:X} +0x{off:X}")
        up("weak")
        slot_fn = exe.u32(u)
        exp = slotinfo.get((rw.r, u))
        if exp:
            fus = {fu for fr, fu in exp}
            if slot_fn in fus:
                ev_.append(f"holds 0x{slot_fn:X} as the mod expects")
                up("strong")
            else:
                rw.flags.append(f"slot holds 0x{slot_fn:X}, mod expects {', '.join(h(x) for x in sorted(fus))}")
                level = "FAIL"
        else:
            ev_.append(f"holds 0x{slot_fn:X}")
    elif sec == ".text" and hint == "constant":
        kind = "constant"
    elif sec == ".text":
        b0 = exe.bytes(u, 1)[0]
        pro = re.search(r"after the (\d+)-byte prologue", " ".join(rw.comments))
        fs = u - int(pro.group(1)) if pro else u
        if pro:
            ev_.append(f"start 0x{fs:X} + {pro.group(1)}-byte prologue")
        calls, jmps = exe.calls.get(fs, 0), exe.jmps.get(fs, 0)
        ptrs = exe.refs(fs, code_only=False) if (calls + jmps) == 0 or hint == "function" else 0
        bnd = exe.boundary(fs)
        fn_strong = bnd and (calls + jmps + ptrs) > 0
        if hint == "function" or (hint is None and fn_strong and b0 != 0xE8):
            kind = "function"
            parts = []
            if calls:
                parts.append(f"{calls} calls")
            if jmps:
                parts.append(f"{jmps} jmps")
            if ptrs:
                parts.append(f"{ptrs} pointers")
            if fn_strong:
                ev_.append("function start (" + ", ".join(parts) + ")")
                up("strong")
            elif parts or bnd:
                ev_.append("function start? (" + (", ".join(parts) or "no xrefs") + (", after padding/ret" if bnd else
                                                                                       ", no padding/ret before") + ")")
                up("weak")
            else:
                rw.flags.append(f"0x{u:X}: no xrefs and no padding/ret before it")
        elif b0 == 0xE8 and hint in (None, "call site", "patch site"):
            kind = "call site" if hint != "patch site" else "patch site"
            ins = exe.insn(u)
            tgt = ins.operands[0].imm & 0xFFFFFFFF if ins and ins.mnemonic == "call" else None
            if tgt is not None:
                names = [x.name for x in known_u.get(tgt, []) if x.name]
                if names:
                    ev_.append(f"call 0x{tgt:X} ({names[0]})")
                    up("strong" if pat_ok else "weak")
                else:
                    ev_.append(f"call 0x{tgt:X}")
                    up("weak")
            kind = "call site"
        else:
            kind = hint if hint in ("call site", "patch site") else "patch site"
            if kind == "call site":
                ins = exe.insn(u)
                if ins and ins.mnemonic in ("call", "jmp"):
                    ev_.append(f"{ins.mnemonic} {ins.op_str}")
                    up("weak")
    elif sec in (".data", ".tls"):
        kind = "global"
    elif sec == ".rdata" and hint == "vtable" and all(exe.T0 <= exe.u32(u + 4 * k) < exe.T1 for k in range(3)):
        kind = "vtable"
        n = 0
        while exe.T0 <= exe.u32(u + 4 * n) < exe.T1:
            n += 1
        ev_.append(f"no RTTI; {n} code pointers from it")
        up("weak")
        if u in embedded:
            ev_.append(f"operand in matched bytes of {embedded[u]}")
            up("strong")
    elif sec == ".rdata":
        s = exe.string(u)
        if s and (hint in (None, "string") or "str" in (rw.name or "").lower()):
            kind = "string"
            ev_.append('string "' + s[:40].replace("|", "/") + '"')
            up("strong")
        else:
            kind = hint if hint in ("global", "string") else "constant"
    else:
        kind = hint or "other"
    if kind in ("global", "constant", "string") or (sec in (".data", ".rdata") and kind not in ("vtable", "import slot",
                                                                                                  "vtable slot")):
        if u in embedded:
            ev_.append(f"operand in matched bytes of {embedded[u]}")
            up("strong")
        n = exe.refs(u, code_only=True)
        if n:
            ev_.append(f"{n} code refs")
            up("weak")
        elif kind == "global":
            ev_.append("no code refs")
    if rw.origin == "derived" and level != "FAIL":
        # strong only if the bytes it was read from occur once in .text
        uq = [s for s in rw.src_rows if s.uniq == 1]
        if uq:
            ev_.insert(0, f"read from the unique Ubisoft bytes of 0x{uq[0].u:X}")
            up("strong")
        else:
            ev_.insert(0, "read from Ubisoft bytes that occur more than once in .text (" +
                       ", ".join(f"0x{s.u:X}" for s in rw.src_rows[:3]) + ")")
            up("weak")
    if rw.origin == "source" and rw.src_rows and level != "FAIL":
        # the pair is also an operand / branch target inside another row's bytes (retail bytes vs Ubisoft bytes)
        uq = [s for s in rw.src_rows if s.uniq == 1]
        if uq:
            ev_.append(f"also {rw.also[rw.src_rows.index(uq[0])]} (unique bytes)")
            up("strong")
        else:
            ev_.append(f"also {rw.also[0]} (bytes not unique)")
            up("weak")
    if rw.origin == "desyncfix" and level != "FAIL":
        bad = [w for w, ok in rw.dschk if not ok]
        if not rw.dschk:
            ev_.insert(0, "generated from the Ubisoft exe (nothing checked)")
        elif bad:
            level = "FAIL"
            rw.flags.append("DesyncFix table check failed: " + ", ".join(bad))
        else:
            ev_.insert(0, "; ".join(w for w, ok in rw.dschk))
            up("strong")
    if hint and kind and hint != kind and not (hint == "patch site" and kind == "call site") and \
            not (hint in ("function",) and kind in ("vtable slot",)):
        ev_.append(f"named as {hint}")
    rw.kind, rw.level, rw.how = kind, level, "; ".join(ev_)


# ------------------------------------------------------------------------------------------------
# output

KINDS = ["function", "call site", "patch site", "global", "vtable", "vtable slot", "import slot", "string", "constant",
         "other"]


def write_out(a, exe, rows, conflicts_r, conflicts_u, unclassified, ds, state, mods):
    allrows = sorted(rows.values(), key=lambda x: (x.r, x.u))
    tsv = os.path.join(a.out, "ubi2015-addresses.tsv")
    with open(tsv, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\t".join(["retail", "ubisoft", "delta", "kind", "name", "comment", "used_by", "origin", "verified", "how",
                           "flags", "sources"]) + "\n")
        for rw in allrows:
            f.write("\t".join([h(rw.r), h(rw.u) if rw.u else "0", fmt_delta(rw.r, rw.u), rw.kind, clean(rw.name),
                               clean(" / ".join(rw.comments))[:300], ",".join(sorted(rw.mods)), rw.origin, rw.level,
                               clean(rw.how), clean(" | ".join(rw.flags)), clean(" ".join(sorted(rw.srcs))[:400])]) + "\n")

    main_rows = [rw for rw in allrows if rw.origin != "desyncfix"]
    dsrows = [rw for rw in allrows if rw.origin == "desyncfix"]
    L = []
    w = L.append
    w("# Ubisoft Connect 2015: the addresses the mods use")
    w("")
    w("Every retail 1.04 → Ubisoft Connect 2015 `Conviction_game.exe` address in the mod sources, with the Ubisoft")
    w("value checked against the Ubisoft exe. Generated by [scripts/port/addrmap.py](scripts/port/addrmap.py);")
    w("all rows (DesyncFix's generated tables too) are in [ubi2015-addresses.tsv](ubi2015-addresses.tsv).")
    w("Builds, layout and how to port: [game-builds.md](game-builds.md).")
    w("")
    w("```")
    w("py -I scripts\\port\\addrmap.py            (mods = ..\\mods, hub = .., exe = %SCC_GAME_EXE% or the Ubisoft install)")
    w("```")
    w("")
    w(f"Exe checked: TimeDateStamp 0x{exe.ts:08X}, SizeOfImage 0x{exe.size:X}. The retail column is what the mods")
    w("say (there is no retail exe to check it against); only the Ubisoft column is verified. LeadD3DRender /")
    w("Lead3DEngine RVAs are not listed: every renderer / engine site the mods check matches at its retail")
    w("RVA in the Ubisoft DLLs (game-builds.md).")
    w("")
    w("**verified** (`strong` needs one of these; checks run in this order):")
    w("")
    w("- the mod's bytes match at the Ubisoft address and occur once in .text; RTTI class name of a vtable;")
    w("  import name of an IAT slot; string contents; a vtable slot that holds the function the mod expects;")
    w("- a value read out of the Ubisoft bytes of another row (operand, call / jmp target) whose bytes occur")
    w("  once in .text (`derived`); a global seen inside matched bytes;")
    w("- a complete caller set: the Ubisoft exe has exactly as many calls of that shape as the retail list and")
    w("  the two sorted lists pair up as the mod's rows (Broadcast's 68 callers, the 11 callers of +0x730);")
    w("- a call site whose call goes to a verified function the same mod uses;")
    w("- a function start (padding / ret before it, call or pointer xrefs) only together with something")
    w("  independent: a same-mod call / jmp site or RTTI vtable slot that was verified without it (a call site")
    w("  and its target never vouch only for each other), or a verified neighbour at the same delta;")
    w("- non-unique bytes, a call instruction or a function start at the same delta as a verified site")
    w("  within 0x300, or between two verified sites (within 0x2000 each way) that both have that delta; or")
    w("  bytes whose every hit is a row with those bytes, in retail order;")
    w("- an address inside or right after a verified row's matched bytes, at the same offset as in retail;")
    w("- DesyncFix: each table row's bytes are at the Ubisoft site and hold the named x87 op, each dispatcher")
    w("  starts with `cmp [__use_sse2_mathfcns], 0`, each exit `jmp` goes to its target;")
    w("- `hand:` checked by hand against the Ubisoft exe (the evidence is in the row; script table `HAND`).")
    w("")
    w("`weak` = only part of that: \"a function starts here\" and nothing independent; a call site whose")
    w("callee is such a function; bytes that match but are not unique; a global with code refs only; a")
    w("return address that follows a call; a code-range bound with too little verified code inside. The")
    w("value is still what the porting agent found and the mod checks at run time; it is just not proven")
    w("here. `none` = nothing to check it against. `FAIL` = a check failed. `n/a` = no Ubisoft site (that")
    w("feature is off on Ubisoft).")
    w("")
    cnt = collections.Counter(rw.kind for rw in allrows)
    lv = collections.Counter(rw.level for rw in allrows)
    lvm = collections.Counter(rw.level for rw in main_rows)
    w("## Summary")
    w("")
    w(f"{len(allrows)} rows ({len(main_rows)} from the mods' own tables and code incl. derived operands, "
      f"{len(dsrows)} from DesyncFix's generated tables).")
    w("")
    w("| kind | rows | of them DesyncFix |")
    w("|---|---|---|")
    for k in KINDS:
        if cnt.get(k):
            w(f"| {k} | {cnt[k]} | {sum(1 for x in dsrows if x.kind == k)} |")
    w("")
    w("| verified | all rows | without DesyncFix |")
    w("|---|---|---|")
    for k in ("strong", "weak", "none", "n/a", "FAIL"):
        if lv.get(k):
            w(f"| {k} | {lv[k]} | {lvm.get(k, 0)} |")
    w("")
    oc = collections.Counter(rw.origin for rw in allrows)
    w("Origin: " + ", ".join(f"{k} {v}" for k, v in sorted(oc.items())) +
      " (source = the mod states the pair; derived = an operand / call target that differs inside a row's")
    w("retail and Ubisoft bytes; slot = vtable + slot offset the mod checks).")
    w("")
    pend = [m for m in mods if not state[m][0] or state[m][1]]
    if pend:
        w("**Pending mods** (no `origin/ubi2015` yet, or uncommitted source changes when this was generated; their")
        w("working tree was read): " + ", ".join(f"{m}" + (" (no ubi2015 on origin)" if not state[m][0] else " (uncommitted)")
                                                for m in pend) + ".")
        w("")
    # problems first
    w("## Conflicts")
    w("")
    if not conflicts_r and not conflicts_u:
        w("None: every retail address maps to one Ubisoft address and the other way round.")
    else:
        w("Same retail address → different Ubisoft values, or one Ubisoft value for several retail addresses.")
        w("Resolution notes: see the section after the tables.")
        w("")
        w("| retail | Ubisoft | name | used by | verified |")
        w("|---|---|---|---|---|")
        for r, us in sorted(conflicts_r.items()):
            for u in us:
                rw = rows[(r, u)]
                w(f"| {h(r)} | {h(u)} | {md(rw.name)} | {', '.join(sorted(rw.mods))} | {rw.level}: {md(rw.how)} |")
        for u, rs in sorted(conflicts_u.items()):
            for r in rs:
                rw = rows[(r, u)]
                w(f"| {h(r)} | **{h(u)}** | {md(rw.name)} | {', '.join(sorted(rw.mods))} | {rw.level}: {md(rw.how)} |")
    w("")
    na = [rw for rw in main_rows if not rw.u]
    if na:
        w("## Not mapped (feature off on Ubisoft)")
        w("")
        w("| retail | kind | name | used by | comment |")
        w("|---|---|---|---|---|")
        for rw in na:
            w(f"| {h(rw.r)} | {rw.kind} | {md(rw.name)} | {', '.join(sorted(rw.mods))} | {md(' / '.join(rw.comments))[:120]} |")
        w("")
    w("## Weak, unverified and failed rows")
    w("")
    bad = [rw for rw in allrows if rw.u and (rw.level in ("FAIL", "none", "weak") or rw.flags)]
    if not bad:
        w("None.")
    else:
        w("| retail | Ubisoft | delta | kind | name | used by | verified-how |")
        w("|---|---|---|---|---|---|---|")
        for rw in bad:
            w(f"| {h(rw.r)} | {h(rw.u)} | {fmt_delta(rw.r, rw.u)} | {rw.kind} | {md(rw.name)} | "
              f"{', '.join(sorted(rw.mods))} | {rw.level}: {md('; '.join(rw.flags + [rw.how]))} |")
    w("")
    w("## Per mod")
    w("")
    w("| mod | rows | strong | weak | none / FAIL | n/a |")
    w("|---|---|---|---|---|---|")
    for m in sorted({x for rw in allrows for x in rw.mods}):
        rs = [rw for rw in allrows if m in rw.mods]
        c = collections.Counter(rw.level for rw in rs)
        w(f"| {m} | {len(rs)} | {c['strong']} | {c['weak']} | {c['none'] + c['FAIL']} | {c['n/a']} |")
    w("")
    w("Literals in the exe range that are plain numbers (not counted as addresses): " +
      ", ".join(f"{v} ({d})" for v, d in sorted(CONSTANTS.items())) + "; NonLethal's segregate_table.h (" +
      "; ".join(NOT_ADDRESSES.values()) + ").")
    w("")
    if unclassified:
        w("## Literals no rule paired")
        w("")
        w("Exe-range numbers in the mod code that are neither a retail nor a Ubisoft value of any row above")
        w("(checked by hand; see the notes after the tables).")
        w("")
        w("| mod | file:line | value | line |")
        w("|---|---|---|---|")
        for m, f, ln, v, txt in unclassified:
            w(f"| {m} | {f}:{ln} | {h(v)} | `{txt[:110].replace('|', '/').replace('`', '')}` |")
        w("")
    # tables by kind
    for k in KINDS:
        rs = [rw for rw in main_rows if rw.kind == k]
        if not rs:
            continue
        w(f"## {k[0].upper() + k[1:]}s ({len(rs)})" if not k.endswith("s") else f"## {k} ({len(rs)})")
        w("")
        w("| retail | Ubisoft | delta | name | used by | verified-how |")
        w("|---|---|---|---|---|---|")
        for rw in rs:
            nm = rw.name
            if rw.comments and rw.origin == "source":
                c = rw.comments[0]
                nm = (nm + " — " if nm else "") + c[:90]
            w(f"| {h(rw.r)} | {h(rw.u) if rw.u else '0'} | {fmt_delta(rw.r, rw.u)} | {md(nm)} | "
              f"{', '.join(sorted(rw.mods))} | {rw.level}: {md(rw.how)} |")
        w("")
    # DesyncFix
    if ds:
        w("## DesyncFix (generated tables)")
        w("")
        c = ds["counts"]
        w(f"`mods\\DesyncFix\\src\\x87_sites.h` / `x87_sites_ubi2015.h`: {c['x87'][0]} / {c['x87'][1]} x87 trig windows")
        w(f"(trig instructions counted: {c['trig'][0]} / {c['trig'][1]}); `crt_sites.h` / `crt_sites_ubi2015.h`: "
          f"{c['crt'][0]} / {c['crt'][1]} CRT dispatcher sites, {c['back'][0]} / {c['back'][1]} large-argument exits,")
        w(f"`__use_sse2_mathfcns` {h(ds['sse2'][0])} → {h(ds['sse2'][1])}. Zipped by index; "
          f"{len(ds['mismatch'])} windows differ in op or length between the builds.")
        dl = collections.Counter(rw.level for rw in dsrows)
        w(f"Verified: " + ", ".join(f"{k} {v}" for k, v in sorted(dl.items())) + " (each row's table bytes, op, "
          "dispatcher test and exit jmp checked in the Ubisoft exe).")
        deltas = sorted(set(rw.u - rw.r for rw in dsrows if rw.u))
        w(f"Deltas range from {fmt_delta(0, deltas[0])} to {fmt_delta(0, deltas[-1])}. All rows: the TSV, origin `desyncfix`.")
        w("")
        w("| retail | Ubisoft | delta | what |")
        w("|---|---|---|---|")
        for rw in dsrows:
            if rw.kind != "patch site" or "exit" in rw.name or "target" in rw.name:
                w(f"| {h(rw.r)} | {h(rw.u)} | {fmt_delta(rw.r, rw.u)} | {md(rw.name)} |")
        w("")
    with open(os.path.join(a.out, "ubi2015-addresses.md"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(L) + "\n")
    print(f"{len(allrows)} rows -> {tsv}")
    print("kinds:", dict(cnt))
    print("verified:", dict(lv))
    print("conflicts:", len(conflicts_r), "retail,", len(conflicts_u), "ubisoft; unclassified literals:", len(unclassified))


def clean(s):
    return (s or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")


def md(s):
    return clean(s).replace("|", "/")


if __name__ == "__main__":
    main()
