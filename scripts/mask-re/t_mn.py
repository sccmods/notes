import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'smartai-re'))
from pe import *
names={}
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','smartai-re','evnames.txt')):
    p=l.split()
    if len(p)>=2: names[int(p[0],16)]=p[1]
# calls to [reg+0x314] (FF 9x 14 03 00 00) and direct calls to 0x7cfa22 / 0x593b45
t=bytes(img[T0-BASE:T1-BASE])
for m in re.finditer(rb'\xff[\x90-\x97]\x14\x03\x00\x00',t):
    a=T0+m.start()
    s=a-0x50
    ims=[]
    for j in md.disasm(bytes(img[s-BASE:a-BASE]),s):
        mm=re.match(r'(0x[0-9a-f]+)$',j.op_str) if j.mnemonic=='push' else None
        if mm and int(mm.group(1),16) in names: ims.append(names[int(mm.group(1),16)])
    print(hex(a),'vf314',ims)
for i in range(len(t)-5):
    if t[i]==0xE8:
        a=T0+i; d=struct.unpack_from('<i',t,i+1)[0]; tg=(a+5+d)&0xffffffff
        if tg in (0x7cfa22,0x593b45): print(hex(a),'call',hex(tg))
