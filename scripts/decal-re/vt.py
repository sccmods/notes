"""Find vtables by RTTI class-name substring. usage: python vt.py <dll> <substr>..."""
import pefile,sys,struct,re
pe=pefile.PE(sys.argv[1]);base=pe.OPTIONAL_HEADER.ImageBase;img=pe.get_memory_mapped_image()
for s in sys.argv[2:]:
    for m in re.finditer(rb'\.\?AU[^\0]*'+re.escape(s.encode())+rb'[^\0]*\0',img):
        td=m.start()-8; name=m.group()[:-1].decode()
        tdva=base+td
        for c in re.finditer(re.escape(struct.pack('<I',tdva)),img):
            col=c.start()-12
            if struct.unpack_from('<I',img,col)[0]!=0: continue
            colva=base+col
            for v in re.finditer(re.escape(struct.pack('<I',colva)),img):
                vt=v.start()+4
                slots=[struct.unpack_from('<I',img,vt+4*i)[0]-base for i in range(12)]
                print(name,'vtable',hex(vt),'slots',[hex(x) for x in slots])
