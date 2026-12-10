"""Doorways walled off in some modes: access node linked to a door/frame unavailable in a DO mode, with a wall
available in that mode at the same spot. usage: python -I walled.py <out dir> (dump.py + nav.py output)"""
import sys, json, math
from pathlib import Path

out = Path(sys.argv[1])
MODES = 'PLHF'

def av(p):
    v = p.get('Availability')
    return ''.join(k[1] for k, x in v.items() if x) if isinstance(v, dict) else 'SPLHCF'

for f in sorted(out.glob('*.nav.json')):
    m = f.name.split('.')[0]
    nav = json.load(open(f, encoding='utf-8'))
    d = json.load(open(out / f'{m}.json', encoding='utf-8'))
    A = d['actors']; by = {a['name']: a for a in A}
    navby = {a['name']: a for a in nav}
    meshes = [a for a in A if a['cls'] == 'StaticMeshActor' and isinstance(a['props'].get('Location'), list)]
    print(f'######## {m}')
    for n in nav:
        if n['cls'] != 'EAccessNode': continue
        p = n['props']; la = p.get('m_pLinkedActor')
        loc = p.get('Location')
        if not la or not isinstance(loc, list): continue
        t = by.get(la[1:].split('.')[-1])
        if not t: continue
        tav = av(t['props'])
        gone = [c for c in MODES if c not in tav]
        if not gone: continue
        walls = []
        for s in meshes:
            sp = s['props']; sl = sp['Location']; sav = av(sp)
            if math.dist(sl[:2], loc[:2]) > 80 or abs(sl[2] - loc[2]) > 200: continue
            if 'C' in sav and 'S' in sav: continue          # also in story: not a mode-specific wall
            hit = [c for c in gone if c in sav]
            sm = str(sp.get('StaticMesh', '')).split('.')[-1]
            if hit and ('Wall' in sm or 'COL' in sm or 'Block' in sm):
                walls.append(f"{s['name']}({sav},{sm})")
        if walls:
            print(f"  {n['name']} bb={p.get('m_iOriginalBlackBoxID')} {[round(v) for v in loc]} door {t['name']} av={tav} walled: {', '.join(walls)}")
