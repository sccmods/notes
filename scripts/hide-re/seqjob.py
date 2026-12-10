"""Find a USEQJob class's vtable and disassemble the slot that matches a known execute function.
usage: python seqjob.py <exe> <JobClass>..."""
import pefile,sys,struct,re,capstone
pe=pefile.PE(sys.argv[1],fast_load=True); img=pe.get_memory_mapped_image(); base=0x400000
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
def vt(name):
    i=img.find(('.?AV'+name+'@@').encode()+b'\0'); td=base+i-8
    for m in re.finditer(re.escape(struct.pack('<I',td)),img):
        col=m.start()-12
        if struct.unpack_from('<I',img,col)[0]: continue
        for v in re.finditer(re.escape(struct.pack('<I',base+col)),img): return base+v.start()+4
ref=vt('USEQJobSetLocation')
slots=[struct.unpack_from('<I',img,ref-base+4*i)[0] for i in range(80)]
k=slots.index(0x8AC004); print('SetLocation vt',hex(ref),'execute slot',hex(k*4))
for name in sys.argv[2:]:
    v=vt(name); fn=struct.unpack_from('<I',img,v-base+k*4)[0]
    print('==',name,'vt',hex(v),'execute',hex(fn))
    for i in md.disasm(img[fn-base:fn-base+0x140],fn):
        print(f'  {i.address:#x} {i.bytes.hex():<18} {i.mnemonic} {i.op_str}')
        if i.mnemonic=='ret': break
