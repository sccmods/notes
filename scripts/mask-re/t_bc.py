import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'smartai-re'))
from pe import *
import json
# every direct call to the AI broadcast 0x586161 / PostEvent 0x5121E3, with event-id-looking immediates before it
names={}
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','smartai-re','evnames.txt')):
    p=l.split()
    if len(p)>=2: names[int(p[0],16)]=p[1]
targets={0x586161:'BC',0x5121e3:'PE'}
t=bytes(img[T0-BASE:T1-BASE])
want=set(int(x,16) for x in sys.argv[1:]) if len(sys.argv)>1 else None
for i in range(len(t)-5):
    if t[i]!=0xE8: continue
    a=T0+i; d=struct.unpack_from('<i',t,i+1)[0]; tg=(a+5+d)&0xffffffff
    if tg not in targets: continue
    s=a-0x90
    ims=[]
    for j in md.disasm(bytes(img[s-BASE:a-BASE]),s):
        if j.mnemonic in('mov','push'):
            m=re.search(r', (0x[0-9a-f]+)$',j.op_str) if j.mnemonic=='mov' else re.match(r'(0x[0-9a-f]+)$',j.op_str)
            if m:
                v=int(m.group(1),16)
                if v in names: ims.append((j.address,v))
    hit=[v for _,v in ims]
    if want is not None and not (want & set(hit)): continue
    print(hex(a),targets[tg],' '.join(f'{hex(ad)}:{names[v]}' for ad,v in ims))
