import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'smartai-re'))
from pe import *
# vtables holding fn at slot; print slot +off of those vtables
fn=int(sys.argv[1],16); slot=int(sys.argv[2],16); off=int(sys.argv[3],16)
b=struct.pack('<I',fn)
for m in re.finditer(re.escape(b),img):
    va=BASE+m.start(); vt=va-slot
    print(hex(vt), hex(u32(vt+off)))
