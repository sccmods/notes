import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'smartai-re'))
from pe import *
v=int(sys.argv[1],16); b=struct.pack('<I',v)
t=bytes(img[T0-BASE:T1-BASE])
for m in re.finditer(re.escape(b),t): print(hex(T0+m.start()))
