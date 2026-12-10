"""Tolerant decode of the AI nav exports (EAccessNode / EAreaNode / EPositionNode / EAISearchPoint) -> <out>/<map>.nav.json.
banya_map stops on these (a stray byte follows some struct values). usage: python -I nav.py <game dir> <out dir> [classes] [maps]"""
import os, sys, struct, json
sys.path.insert(0, os.environ['SCC_TOOLS'])  # folder with banya_map.py / umd.py
from pathlib import Path
from banya_map import Package, recover_archive
from umd import Reader

game, outdir = Path(sys.argv[1]), Path(sys.argv[2])
MAPS = {'C01_MafiaClub': 'maps/_coop/c01_mafiaclub.unr', 'C02_Embassy': 'maps/_coop/c02_embassy.unr',
        'C03_Bunker': 'maps/_coop/c03_bunker.unr', 'C04_ResearchBase': 'maps/_coop/c04_researchbase.unr',
        'T05_Docks': 'maps/_coop/_dlc/t05_docks.unr', 'T06_Cemetery': 'maps/_coop/_dlc/t06_cemetery.unr',
        'T07_Jail': 'maps/_coop/_dlc/t07_jail.unr', 'T08_SecretLabs': 'maps/_coop/_dlc/t08_secretlabs.unr'}
CLASSES = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else {'EAccessNode', 'EAreaNode', 'EPositionNode', 'EAISearchPoint'}


def walk(pkg, raw, at):
    out = {}
    N = len(pkg.names)
    def valid(p):
        return p + 4 <= len(raw) and struct.unpack_from('<I', raw, p)[0] < N
    while at + 4 <= len(raw):
        if not valid(at):
            if valid(at + 1):
                at += 1; continue
            break
        name = pkg.names[struct.unpack_from('<I', raw, at)[0]]
        if name == 'None':
            break
        info = raw[at + 4]; kind = info & 15; code = info >> 4 & 7; p = at + 5
        st = None
        if kind == 10:
            st = pkg.name(struct.unpack_from('<I', raw, p)[0]); p += 4
        if code < 5:
            size = (1, 2, 4, 12, 16)[code]
        else:
            n = (1, 2, 4)[code - 5]; size = int.from_bytes(raw[p:p + n], 'little'); p += n
        ai = None
        if info & 128 and kind != 3:
            ai = raw[p]; p += 1
        if kind == 6 and size == 4 and not valid(p + 4) and valid(p):
            size = 0
        v = raw[p:p + size]
        key = name if ai is None else f'{name}[{ai}]'
        try:
            if kind == 3: val = bool(info & 128)
            elif kind == 2: val = struct.unpack('<i', v)[0]
            elif kind == 4: val = struct.unpack('<f', v)[0]
            elif kind == 1: val = v[0]
            elif kind == 5:
                i = Reader(v).index(); val = '@' + (pkg.reference(i) or 'None') if i else None
            elif kind == 6: val = pkg.name(int.from_bytes(v, 'little')) if size else None
            elif kind == 10 and st in ('Vector', 'Rotator') and size == 12:
                val = list(struct.unpack('<3f' if st == 'Vector' else '<3i', v))
            elif kind == 10:
                try:
                    nested, end = pkg.tags(v); val = {q['name']: q['value'] for q in nested}
                except Exception:
                    val = v.hex()
            else:
                val = v.hex()
        except Exception:
            val = v.hex()
        out[key] = val
        at = p + (0 if kind == 3 else size)
    return out


for m, mp in MAPS.items():
    if len(sys.argv) > 4 and m not in sys.argv[4:]: continue
    members, _ = recover_archive(game / 'src/system/UMDS' / f'{m}.umd')
    data, missing = members[mp]
    pkg = Package(data, missing)
    res = []
    for e in pkg.exports:
        if e['class_name'] not in CLASSES: continue
        raw = pkg.data[e['offset']:e['offset'] + e['size']]
        r = Reader(raw)
        if e['flags'] & 0x02000000:
            node = r.index(); r.index(); r.read(12)
            if node: r.index()
        res.append(dict(index=e['index'], name=e['name'], cls=e['class_name'], props=walk(pkg, raw, r.pos)))
    (outdir / f'{m}.nav.json').write_text(json.dumps(res, indent=0), encoding='utf-8')
    print(m, len(res))
